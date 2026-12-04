"""materials/echo_settings.json: defaults in code, forgiving loader, validated values."""
import json
import tempfile
import unittest
from pathlib import Path

try:
    from echo_sync import settings as cfg
    from echo_sync.textutil import normalize
except ImportError:
    cfg = normalize = None


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(cfg, 'Settings module has not been implemented')
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'echo_settings.json'

    def test_defaults_are_simple_and_backward_compatible(self):
        d = cfg.resolve(None)
        self.assertEqual(d['portion_mode'], 'words')
        self.assertEqual(d['words_per_portion'], 3)
        self.assertEqual((d['target_syllables'], d['max_syllables'], d['max_words'], d['min_words'], d['long_word_syllables']), (8, 12, 5, 1, 6))
        self.assertEqual(d['abbreviations'], {})
        self.assertEqual(d['ack_match'], 'stem')
        self.assertEqual(d['on_mismatch'], 'replay_if_attempt')
        self.assertIs(d['echo_guard'], False)
        self.assertIs(d['inline_repeat'], False)
        self.assertIn('так', d['fillers'])
        self.assertEqual(d['cancel_min_words'], 3)
        self.assertEqual((d['question_window'], d['bank_min_words'], d['repeat_cover'], d['attempt_extra_words']), (3, 4, 0.8, 3))
        self.assertEqual((d['echo_guard'], d['sec_per_syllable'], d['inline_repeat']), (False, 0.2, False))

    def test_default_clarifications_replay_the_portion_and_exclude_phone_commands(self):
        clarifications = cfg.resolve(None)['clarifications']
        for phrase in ('еще', 'ещё', 'а', 'что', 'не понял', 'не расслышал', 'не слышу', 'еще раз', 'ещё раз'):
            self.assertIn(normalize(phrase), clarifications, phrase)
        # The phone handles these WHOLE utterances itself, they never reach the server.
        for phrase in ('стоп', 'хватит', 'замолчи', 'тише', 'пока', 'до свидания', 'закончить разговор', 'это всё'):
            self.assertNotIn(normalize(phrase), clarifications, phrase)

    def test_every_key_is_documented_in_settings_md(self):
        document = (Path(__file__).resolve().parents[1] / 'SETTINGS.md').read_text(encoding='utf-8')
        for key in cfg.DEFAULTS:
            self.assertIn(f'`{key}`', document, f'{key} is missing from SETTINGS.md')

    def test_u07_keys_are_off_by_default_and_clamped(self):
        d = cfg.resolve(None)
        self.assertEqual((d['pcm_record'], d['pcm_record_calls'], d['pcm_record_mb'], d['adopt_missing_words']), ('off', 20, 2048, 0))
        r = cfg.resolve({'pcm_record': 'on', 'pcm_record_calls': 50, 'adopt_missing_words': 1})
        self.assertEqual((r['pcm_record'], r['pcm_record_calls'], r['adopt_missing_words']), ('on', 50, 1))
        self.assertEqual(cfg.resolve({'pcm_record': 'maybe'})['pcm_record'], 'off')
        self.assertEqual(cfg.resolve({'adopt_missing_words': 7})['adopt_missing_words'], 0)      # out of range: the default

    def test_adopt_missing_words_is_zero_with_prepare_wide(self):
        on = {'fast_text': 'on', 'local_ear': 'act', 'adopt_missing_words': 2}
        self.assertEqual(cfg.resolve(on)['adopt_missing_words'], 2)
        self.assertEqual(cfg.resolve({**on, 'prepare_wide': 'on'})['adopt_missing_words'], 0)

    def test_missing_file_gives_defaults(self):
        self.assertEqual(cfg.load(self.path), cfg.resolve(None))
        self.assertEqual(cfg.load(None), cfg.resolve(None))

    def test_partial_file_overrides_only_the_given_keys(self):
        self.path.write_text(json.dumps({'portion_mode': 'syllables', 'target_syllables': 6}), encoding='utf-8')
        loaded = cfg.load(self.path)
        self.assertEqual(loaded['portion_mode'], 'syllables')
        self.assertEqual(loaded['target_syllables'], 6)
        self.assertEqual(loaded['max_syllables'], 12)

    def test_file_is_re_read_on_every_call(self):
        self.path.write_text('{"words_per_portion": 2}', encoding='utf-8')
        self.assertEqual(cfg.load(self.path)['words_per_portion'], 2)
        self.path.write_text('{"words_per_portion": 5}', encoding='utf-8')
        self.assertEqual(cfg.load(self.path)['words_per_portion'], 5)

    def test_bom_and_unicode_are_accepted(self):
        self.path.write_text(json.dumps({'abbreviations': {'ВВП': 'валовой внутренний продукт'}}, ensure_ascii=False), encoding='utf-8-sig')
        self.assertEqual(cfg.load(self.path)['abbreviations'], {'ВВП': 'валовой внутренний продукт'})

    def test_broken_json_or_wrong_shape_falls_back_to_defaults(self):
        for text in ('{not json', '[1, 2]', '"text"', '', 'null'):
            self.path.write_text(text, encoding='utf-8')
            self.assertEqual(cfg.load(self.path), cfg.resolve(None), text)

    def test_invalid_values_fall_back_per_key(self):
        loaded = cfg.resolve({'portion_mode': 'poetry', 'words_per_portion': 'три', 'ack_match': 5, 'on_mismatch': 'loud',
                              'echo_guard': 'yes', 'inline_repeat': 1, 'target_syllables': -4, 'max_words': 0,
                              'sec_per_syllable': -1, 'max_syllables': 10})
        defaults = cfg.resolve(None)
        for key in ('portion_mode', 'words_per_portion', 'ack_match', 'on_mismatch', 'echo_guard', 'inline_repeat',
                    'target_syllables', 'max_words', 'sec_per_syllable'):
            self.assertEqual(loaded[key], defaults[key], key)
        self.assertEqual(loaded['max_syllables'], 10)

    def test_unknown_keys_are_ignored(self):
        self.assertEqual(cfg.resolve({'shout': True}), cfg.resolve(None))

    def test_numbers_are_accepted_as_json_numbers_only(self):
        self.assertEqual(cfg.resolve({'words_per_portion': 4})['words_per_portion'], 4)
        self.assertEqual(cfg.resolve({'words_per_portion': 4.0})['words_per_portion'], 4)
        self.assertEqual(cfg.resolve({'words_per_portion': 4.5})['words_per_portion'], 3)
        self.assertEqual(cfg.resolve({'words_per_portion': True})['words_per_portion'], 3)
        self.assertEqual(cfg.resolve({'sec_per_syllable': 1})['sec_per_syllable'], 1.0)
        self.assertEqual(cfg.resolve({'repeat_cover': 0})['repeat_cover'], 0.0)

    def test_limits_are_kept_consistent(self):
        loaded = cfg.resolve({'target_syllables': 20, 'max_syllables': 10, 'min_words': 7, 'max_words': 3})
        self.assertLessEqual(loaded['target_syllables'], loaded['max_syllables'])
        self.assertLessEqual(loaded['min_words'], loaded['max_words'])

    def test_lists_and_dictionaries_are_cleaned(self):
        loaded = cfg.resolve({'fillers': ['Так', ' ну ', 5, '', 'Ещё'], 'clarifications': 'не список',
                              'abbreviations': {'ВВП': 'продукт', 'x': 5, 3: 'y', 'пусто': ''}})
        self.assertEqual(loaded['fillers'], ['так', 'ну', 'еще'])
        self.assertEqual(loaded['clarifications'], cfg.resolve(None)['clarifications'])
        self.assertEqual(loaded['abbreviations'], {'ВВП': 'продукт'})

    def test_u14_ledger_flags_default_off_and_need_the_ledger(self):
        d = cfg.resolve(None)
        self.assertEqual(d['conversation_ledger'], 'off')
        self.assertNotIn('resume_next_day', cfg.DEFAULTS)            # always on (the memory owner), no switch
        for key in ('recall_words', 'ledger_carry', 'topic_recap'):
            self.assertEqual(d[key], 'off')
            self.assertEqual(cfg.resolve({key: 'on'})[key], 'off')                       # no ledger: forced off
            self.assertEqual(cfg.resolve({'conversation_ledger': 'memory', key: 'on'})[key],
                             'off' if key == 'ledger_carry' else 'on')   # the carry-over flag needs the disk
            self.assertEqual(cfg.resolve({'conversation_ledger': 'disk', key: 'on'})[key], 'on')
        self.assertEqual(cfg.resolve({'conversation_ledger': 'bogus'})['conversation_ledger'], 'off')
        self.assertEqual(cfg.resolve({'conversation_ledger': 'memory'})['conversation_ledger'], 'memory')
        self.assertEqual(cfg.resolve({'recall_words': 'on'})['recall_words'], 'off')

    def test_u19_language_flags_matrix(self):
        d = cfg.resolve(None)
        self.assertNotIn('answer_lang', d)       # one-input U19: the answer line and the voice follow the turn, no key
        self.assertNotIn('tts_lang', d)
        self.assertEqual((d['lang_turn'], d['cross_script'], d['ear_en']), ('off', 'off', 'off'))
        full = {'cross_script': 'on', 'ear_en': 'on'}
        for lt, want in (('off', ('off', 'off')), ('shadow', ('shadow', 'off')), ('on', ('on', 'on')), ('bogus', ('off', 'off'))):
            r = cfg.resolve(dict(full, lang_turn=lt))
            self.assertEqual((r['cross_script'], r['ear_en']), want, lt)
        self.assertEqual(cfg.resolve({'cross_script': 'shadow'})['cross_script'], 'off')
        self.assertEqual(cfg.resolve({'lang_turn': 'shadow', 'cross_script': 'shadow'})['cross_script'], 'shadow')
        once = cfg.resolve(dict(full, lang_turn='on'))
        self.assertEqual(cfg.resolve(once), once)

    def test_resolve_is_idempotent(self):
        once = cfg.resolve({'portion_mode': 'syllables', 'echo_guard': True})
        self.assertEqual(cfg.resolve(once), once)

    def test_defaults_cannot_be_modified_through_a_resolved_copy(self):
        value = cfg.resolve(None)
        value['fillers'].append('нечто')
        value['abbreviations']['x'] = 'y'
        again = cfg.resolve(None)
        self.assertNotIn('нечто', again['fillers'])
        self.assertEqual(again['abbreviations'], {})


if __name__ == '__main__':
    unittest.main()
