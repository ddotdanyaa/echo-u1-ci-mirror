"""Bounded donor cache for consecutive stable definitions, never current facts."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as S
import threading

class AnswerCacheTests(unittest.TestCase):
    def test_stable_answer_roundtrips_after_reopen_and_expires(self):
        from echo_sync.answer_cache import AnswerCache
        with tempfile.TemporaryDirectory() as td:
            now=[1000.0];c=AnswerCache(Path(td),clock=lambda:now[0])
            self.assertIsNone(c.get('a'*64))
            self.assertTrue(c.put('a'*64,'Готовое определение.'))
            self.assertEqual(AnswerCache(Path(td),clock=lambda:now[0]).get('a'*64),'Готовое определение.')
            now[0]+=301
            self.assertIsNone(c.get('a'*64))

    def test_keys_include_model_material_reasoning_and_prior_context(self):
        from echo_sync.answer_cache import answer_key
        def key(**kw):
            args={'question':'Что такое фотосинтез?','history':[],'context':'document1',
                  'model':'configured-model','request':{},'verification_required':False}
            args.update(kw);return answer_key(**args)
        base=key();self.assertRegex(base,r'^[0-9a-f]{64}$')
        for patch in ({'context':'document2'},{'model':'other-model'},
                      {'request':{'reasoning':{'effort':'high'}}},
                      {'history':[{'question':'Объясняй проще','answer':'Хорошо.'}]}):
            with self.subTest(patch=patch):self.assertNotEqual(key(**patch),base)
        history=[{'question':'Что такое фотосинтез?','answer':'Старый ответ.'}]
        self.assertEqual(key(history=history),base)

    def test_current_explicit_verify_followups_and_incomplete_context_are_not_cached(self):
        from echo_sync.answer_cache import answer_key
        for q,verify,h in [('Проверь актуальную ставку',True,[]),('Что такое статья 15?',True,[]),
                           ('Почему?',False,[]),('Что это такое?',False,[]),
                           ('Что такое это понятие?',False,[]),
                           ('Что такое фотосинтез?',False,[{'question':'q','incomplete':True}])]:
            with self.subTest(q=q):self.assertIsNone(answer_key(q,h,'','m',{},verification_required=verify))

    def test_corrupt_or_nontext_cache_entry_is_a_miss(self):
        from echo_sync.answer_cache import AnswerCache
        from diskcache import Cache
        with tempfile.TemporaryDirectory() as td:
            c=AnswerCache(Path(td));key='a'*64
            for value in ('not json','{"schema":1}',123):
                with Cache(td) as raw:raw.set(key,value)
                self.assertIsNone(c.get(key))

    def test_generation_cache_uses_no_second_client_and_honors_cancellation(self):
        from echo_sync.generator import PrivateCodexGenerator
        with tempfile.TemporaryDirectory() as td:
            calls=[]
            class Client:
                def __init__(self,**kw):self.responses=self
                def create(self,**kw):
                    calls.append(kw)
                    return iter([S(type='response.completed',response=S(status='completed',output=[
                        S(type='message',content=[S(type='output_text',text='Готовое определение.')])]))])
                def close(self):pass
            path=Path(td)/'trace.jsonl'
            gen=PrivateCodexGenerator(resolve=lambda:{'api_key':'a.b.c'},headers=lambda *a,**kw:{},
                                      client_factory=Client,trace_path=path)
            q='Что такое фотосинтез?'
            answer=gen(q,[],'',{},'offline')
            again=gen(q,[{'question':q,'answer':answer}],'',{},'offline')
            self.assertEqual(answer,again);self.assertEqual(len(calls),1)
            self.assertIn('cache_hit_ms',path.read_text())
            restarted=PrivateCodexGenerator(resolve=lambda:self.fail('cache hit must not contact credentials/provider'),trace_path=path)
            self.assertEqual(restarted(q,[],'',{},'offline'),answer)
            cancel=threading.Event();cancel.set()
            with self.assertRaisesRegex(RuntimeError,'superseded'):
                gen.generate_cancellable(q,[],'',{},'offline',cancellation_event=cancel,is_current=lambda:True)
            self.assertEqual(len(calls),1)

    def test_cache_failure_cannot_replace_a_successful_answer(self):
        from echo_sync.answer_cache import AnswerCache
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'blocked';path.write_text('file not directory')
            cache=AnswerCache(path)
            self.assertIsNone(cache.get('a'*64))
            self.assertFalse(cache.put('a'*64,'Ответ.'))

    def test_pickled_payload_is_never_deserialized(self):
        from echo_sync.answer_cache import AnswerCache
        from diskcache import Cache
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td:
            key='a'*64
            with Cache(td) as raw:raw.set(key,{'unexpected':'pickled object'})
            with patch('pickle.load') as load:
                self.assertIsNone(AnswerCache(Path(td)).get(key));load.assert_not_called()

    def test_generation_survives_optional_cache_writer_exception(self):
        from echo_sync.generator import PrivateCodexGenerator
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td:
            gen=PrivateCodexGenerator(trace_path=Path(td)/'trace.jsonl')
            with patch.object(gen,'_generate_inner',return_value='Готовый ответ.'), \
                 patch('echo_sync.answer_cache.AnswerCache.put',side_effect=RuntimeError('disk failure')):
                self.assertEqual(gen('Что такое фотосинтез?',[],'',{},'offline'),'Готовый ответ.')

    def test_cache_initialization_does_not_wait_for_locked_database(self):
        import sqlite3,time
        from echo_sync.answer_cache import AnswerCache
        with tempfile.TemporaryDirectory() as td:
            cache=AnswerCache(Path(td));key='a'*64
            self.assertTrue(cache.put(key,'Определение.'))
            for operation in (lambda:cache.get(key),lambda:cache.put(key,'Другой ответ.')):
                entered=threading.Event();release=threading.Event()
                def writer():
                    con=sqlite3.connect(str(Path(td)/'cache.db'))
                    try:
                        con.execute('BEGIN IMMEDIATE');entered.set();release.wait(0.6)
                    finally:con.rollback();con.close()
                worker=threading.Thread(target=writer);worker.start()
                self.assertTrue(entered.wait(1))
                try:
                    started=time.monotonic();operation();elapsed=time.monotonic()-started
                    self.assertLess(elapsed,0.25,'optional cache must not block the voice turn')
                finally:release.set();worker.join(1)

