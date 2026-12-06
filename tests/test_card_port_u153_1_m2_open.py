# Перенос U153: тесты из tests/test_m2_open.py (коммит 0e79ec66 старой линии factory/night-20261119, 21.11); старые тесты файла не дублируются.
"""M2 (family question, owner ``cm-open`` = ``ControlledMedia._open_question``): the packet's tests, all through the real controller (the H4 rig / the S6 world), never a fake of it.

* the follow-up CLASS: a short turn with no topic of its own continues the last question, whatever the particle and the form (particles x forms, no phrase list in the code);
* one question is one slot: it opens by one act and closes by one act (U39, U94.4);
* a stale ticket (question id, version) is never voiced (U62);
* one final, one answer across a reconnect (U91);
* two witnesses, two numbers (U36, U43)."""

import itertools

import logging

import sys

from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

import helpers_s6_state as S                                            # noqa: E402

from echo_sync.followup import complete, is_followup                   # noqa: E402

from test_context_followup import ask, bank, rig_with_bank              # noqa: E402,F401

from test_h3_tempo import call                                          # noqa: E402,F401 - call is the fixture

BASE = 'Что такое пассивный счёт?'

PARTICLES = ['', 'а', 'и', 'ну', 'так', 'а вот', 'ну вот', 'так, ну', 'и вот', 'э', 'слушай']

FORMS = ['пример', 'пример?', 'примеры']

CASES = [(p, f) for p, f in itertools.product(PARTICLES, FORMS) if not (p == '' and not f.endswith('?'))]      # a bare «пример» with no mark is a word read aloud (test_h3_tempo)

QUESTION_U91 = 'Сколько будет сорок на два'

def _voiced(world):
    return [cue.text for cue in world.cues if not cue.diagnostic]

def _scene(rig, ear_text, cloud_text, tid):
    """One utterance on the real chain: the ear's onset, the cloud's turn announced, the speech's end, the ear's text, the cloud's final."""
    from test_h3_tempo import TICK
    ear = rig.onset()
    rig.pump(0.3)
    rig.w.feed(S.turn_created(tid, 'user', 'что'))
    rig.pump(1.5)
    rig.offset()
    rig.pump(0.15)
    rig.worker.heard(ear, ear_text)
    rig.pump(TICK)
    rig.pump(0.6)
    rig.w.feed(S.turn_done(tid, 'user', cloud_text))
    rig.pump(TICK)

@pytest.fixture
def orders():
    from echo_sync import instant
    from tools.replay import quantity as Q
    rows = Q.BANK + [(f'Что такое приказ {n} Министерства финансов?', f'Приказ {n} Министерства финансов — про тему {n}.', [f'приказ {n} министерства финансов']) for n in (122, 322, 422)]
    rig = Q.rig_of()
    rig.c.instant = instant.Instant([instant.clean_entry({'q': q, 'alt': alt, 'answer': a, 'source': 'scene', 'subject': 'scene'}) for q, a, alt in rows],
                                    adapters=(), rank=True, rank2=True).for_call()
    yield rig
    rig.close()
    rig._mp.undo()

def _controller(tmp_path, **keywords):
    from echo_sync.controlled_media import ControlledMedia
    return ControlledMedia(tmp_path / 's.db', session_id='s', settings={'words_per_portion': 3}, **keywords)

def _said(c, tid, text):
    return c.provider({'type': 'turn.done', 'turn': {'id': tid, 'role': 'user', 'transcript': text}})

LEADS = ['а', 'и', 'ну', 'так', 'вот', 'э', 'а вот', 'ну а']

CHATTER = ['у нас завтра экскурсия', 'потом', 'сегодня', 'что', 'в общем', 'в целом', 'С. Пушкин', 'мы вчера обсуждали другую тему', 'ладно', 'понятно']

BASES = ['Что такое пассивный счёт?', 'Что учитывает активный счёт?', 'Какая ставка НДС?']

def test_chatter_after_any_lead_is_never_completed_with_the_question_before_it():
    changed = [(lead, body, base) for lead in LEADS for body in CHATTER for base in BASES if complete(f'{lead} {body}', [base]) is not None]
    assert changed == [], changed

def test_every_lead_before_a_topic_core_completes_it_and_only_those_change():
    cores = ['почему', 'зачем', 'подробнее', 'если нет', 'пример']
    corpus = [f'{lead} {core}' for lead in LEADS for core in cores] + [f'{lead} {body}' for lead in LEADS for body in CHATTER]
    done = [line for line in corpus if complete(line, [BASES[0]]) is not None]
    assert len(done) == len(LEADS) * len(cores), (len(done), len(corpus))
    assert all(complete(line, [BASES[0]]).kind == 'topic' and 'К вопросу' in complete(line, [BASES[0]]).question for line in done)

def test_the_known_limits_stay_the_usual_way():
    """Measured limits (g31): a noun swap with no preposition and adjectives of another kind are not done: the turn goes as a question of its own."""
    assert complete('а сбор', ['Что такое налог?']) is None
    assert complete('а налоговый', ['Что такое учёт в бухгалтерском смысле?']) is None
    assert complete('а пассивный', ['Что учитывает активный счёт?']).kind == 'swap'
