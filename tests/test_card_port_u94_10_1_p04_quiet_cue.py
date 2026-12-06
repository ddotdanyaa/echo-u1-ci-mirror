# Перенос U94.10: тесты из tests/test_p04_quiet_cue.py (коммит 4e56ebfc старой линии factory/night-20261119, 21.11); старые тесты файла не дублируются.
"""P04 (harvest g5-when-cue, integ-c17): the quiet side and the cue side of the reading of one utterance, by class.

Quiet: «что» after a verb of saying / knowing / thinking (or a thanks) is the conjunction, not a question word: «Она сказала, что приедет вечером, когда закончит работу»
(the long_quiet corpus line) is a report, no question. Cue: the ear's phonetic spellings («што такое налог», «пачему растёт инфляция») are the question words they sound like,
and «помоги понять / вспомнить / разобраться …» asks like «объясни …». Every case goes through the real ``ControlledMedia`` (Wire): the judge's line says what the call decided."""

import itertools

import logging

import pytest

from echo_sync.classifier import QUESTION, analyze, heard_spelling

from echo_sync.cm_probes import UNKNOWN, probe

from echo_sync.settings import CALL_SETTINGS

from helpers_w1f import Wire

SUBJECTS_GOVERNORS = ['я знаю', 'я думаю', 'она сказала', 'он говорил', 'мы надеемся', 'я понимаю', 'я помню', 'они слышали', 'он ответил', 'я видел', 'спасибо', 'жаль', 'она написала']

TAILS = ['налог растёт', 'это так', 'они приедут вечером', 'вы пришли', 'завтра будет дождь', 'приедет вечером, когда закончит работу']

def judged(tmp_path, caplog, text, end=2.0):
    caplog.set_level(logging.INFO, logger='echo-sync')
    w = Wire(tmp_path)
    w.user('u1', text, 0.0, end)
    w.until(end + 4.0)
    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith('echo-sync judge tid=u1')]
    assert lines, text
    return lines[-1].split()[3].split('=')[1], w

@pytest.mark.parametrize('form', ['NFC', 'NFD'])
@pytest.mark.parametrize('said', ['это какой либо важно', 'какой налог сейчас', 'почему растёт инфляция', 'какое сегодня число', 'зачем ей это нужно', 'чей это договор'])
def test_a_decomposed_letter_is_not_a_misspelling(form, said):
    """The ear's text may come decomposed («й» = «и» + a mark): a word of the question vocabulary in any form is left as it was."""
    import unicodedata
    text = unicodedata.normalize(form, said)
    assert heard_spelling(text) == text
