"""Помощники охранных тестов U47/U59 (kind_a): порция ждёт, говорящий говорит поверх; та же порция ждёт.
Перенесены дословно из verify_all tests/test_one_m1_kind.py - тестового модуля, которого нет в claude/one."""
import logging

from test_stable_partial_ack import PORTION, Speaker, dictation


def said_over_the_portion(tmp_path, caplog, text):
    """The portion waits (dictation); the speaker says ``text`` over it. Returns the judge lines, the dictation and the speaker."""
    caplog.set_level(logging.INFO)
    d = dictation(tmp_path / 'm1')
    s = Speaker(d).start().words(text)
    s.wait(0.8)
    caplog.clear()
    s.final()
    s.wait(1.0)
    return [r.getMessage() for r in caplog.records if r.getMessage().startswith('echo-sync judge ')], d, s


def held(d, s, caplog):
    """The same portion still waits and nothing was retired as a new question."""
    state = d.controller.state()
    return state['chunk_index'] == 1 and state['chunks'][1] == PORTION and 'new_question' not in caplog.text and not {'route', 'cancel'} & {a['type'] for a in s.actions}
