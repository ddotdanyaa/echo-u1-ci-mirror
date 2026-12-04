"""Reuse existing durable session answers without optional runtime libraries."""
import tempfile
import unittest
from pathlib import Path
from echo_sync.engine import EchoEngine
from engine_say import engine_reply

class AnswerReuseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.now = [1000.0]
        self.calls = []
        self.context = ['material-v1']
        def generate(*args):
            self.calls.append(args)
            return 'Первый второй третий четвёртый пятый шестой.'
        self.engine = EchoEngine(Path(self.tmp.name)/'state.db', generate,
                                 context=lambda:self.context[0], clock=lambda:self.now[0])
        self.turn_id = 0

    def turn(self, text='Что такое инерция?', **kwargs):
        self.turn_id += 1
        return engine_reply(self.engine, session_id='s', turn_id=str(self.turn_id), text=text,
                                 request=kwargs.get('request',{}), model=kwargs.get('model','m'))

    def test_consecutive_definition_restarts_at_first_chunk_without_generation(self):
        first = self.turn()
        self.turn('Первый второй третий')
        self.assertEqual(self.turn(), first)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.engine.state('s')['chunk_index'], 0)
        self.assertEqual(self.engine.state('s')['revision'], 2)

    def test_repeated_reuse_does_not_extend_original_ttl(self):
        self.turn();self.now[0]+=299;self.turn()
        self.assertEqual(len(self.calls),1)
        self.now[0]+=2;self.turn()
        self.assertEqual(len(self.calls),2)

    def test_scope_changes_and_stop_invalidate_reuse(self):
        for change in ('material','model','reasoning','stop','contextual'):
            with self.subTest(change=change):
                self.setUp()
                self.turn()
                kwargs={}
                if change=='material':self.context[0]='material-v2'
                elif change=='model':kwargs={'model':'other'}
                elif change=='reasoning':kwargs={'request':{'reasoning':{'effort':'high'}}}
                elif change=='stop':self.turn('стоп')
                else:self.turn('А пример?')
                before=len(self.calls);self.turn(**kwargs)
                self.assertEqual(len(self.calls),before+1)

    def test_explicit_verification_and_deictic_questions_are_never_reused(self):
        for q in ('Что такое статья 15?', 'Что такое это понятие?','Проверь что такое инерция?'):
            with self.subTest(q=q):
                before=len(self.calls);self.turn(q);self.turn(q)
                self.assertEqual(len(self.calls),before+2)

    def test_reopen_preserves_reuse_but_clock_reversal_does_not(self):
        self.turn()
        self.engine=EchoEngine(self.engine.path,self.engine.generate,context=lambda:self.context[0],clock=lambda:self.now[0])
        self.turn();self.assertEqual(len(self.calls),1)
        self.now[0]=999;self.turn();self.assertEqual(len(self.calls),2)

    def test_rejected_answer_stays_invalid_after_repeat_clears_repair_flag(self):
        self.turn()
        self.turn('Это неверно')
        self.turn('повтори')
        self.turn()
        self.assertEqual(len(self.calls),2)
