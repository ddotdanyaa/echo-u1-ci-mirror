"""V U64 (backlog row 1706): the intonation features «in shadow» (pitch slope, syllable length, loudness fall, pause), the Smart Turn «in shadow», one witness of the end of a phrase, «whose voice» on the recordings, conditional retraining.

Row: «Признаки интонации "в тени" ... один свидетель конца фразы, "чей голос" на записях, условное дообучение». Acceptance («Готово, когда»):
«Блокер снят. Признаки интонации "в тени" в ear_shadow, порог на записях; задержка порции не растёт. Тест через ControlledMedia — открыто; ждёт записи звука».

The test drives the REAL ControlledMedia (rig ``call`` of ``test_h3_tempo``: real NativeMediaSocket, ShadowEar and FastText channel). It feeds the ear the synthetic recording the row says it is waiting for — a falling pitch (220 -> 130 Hz in 1.5 s), a loudness fall at the end and the pause after the last voice — and checks the BEHAVIOUR from the acceptance:

1. through ControlledMedia the ear's ``ear_final`` record (the intonation numbers of the recording) reaches the call journal: the host wires the ear report (``report=calltrace.note`` in ``controlled_host``) so the controller counts the final. On the current code the rig that stands in for the host does not wire the report — the wiring is the open part the row names — so the controller's ``ear_finals`` counter stays 0;
2. the delay to the first portion does not grow: two ask cycles through a real call, the second delay is no larger than the first (the prosody meter must not cost the portion its timing).
"""
import sys
from array import array
from pathlib import Path
import math

import pytest

from test_h3_tempo import call, TICK       # noqa: F401 - call is the fixture of the directory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'portion'))
from portion_kit import LIVE_RULES         # noqa: E402

RATE, PACKET = 24000, 2400


def recording_of(f0, level, ms):
    """A synthetic recording the row waits for: a harmonic tone whose pitch follows ``f0`` (Hz) and loudness ``level`` (0..1) over ``ms``."""
    out, t, phase = array('h'), 0, [0.0]
    for _ in range(RATE * ms // 1000):
        ms_now = t * 1000 / RATE
        phase[0] += 2 * math.pi * f0(ms_now) / RATE
        out.append(int(12000 * level(ms_now) * (math.sin(phase[0]) + 0.4 * math.sin(2 * phase[0]) + 0.2 * math.sin(3 * phase[0])) / 1.6))
        t += 1
    return out.tobytes()


def feed_recording(rig, f0, level, ms):
    """Feed the ear of the real call one recording: onset, the speech packets, the end and the pause after the voice."""
    speech = recording_of(f0, level, ms)
    packets = [speech[i * PACKET * 2:(i + 1) * PACKET * 2] for i in range(len(speech) // (PACKET * 2))]
    rig.detector.script = ['onset'] + ['speech'] * max(1, len(packets) - 2) + ['end', 'quiet']
    for i, packet in enumerate(packets):
        rig.ear.feed(packet, input_ms=100 * (i + 1))
    rig.pump(TICK)
    rig.pump(0.4)


def test_the_intonation_final_reaches_the_call_journal_through_controlled_media(call):
    """Acceptance: «Признаки интонации "в тени" в ear_shadow ... тест через ControlledMedia» — the ear's ``ear_final`` record (the intonation
    numbers of the recording) must reach the call journal through the real ControlledMedia: the host wires the ear report to the journal
    (``report=calltrace.note``) so the controller counts the final. The row says this test is open and waits for the recording: on the
    current code the report is not wired through the call the test rig stands for, so the controller's ``ear_finals`` counter stays 0."""
    rig = call(ear='shadow')
    journal = []
    rig.ear.report = lambda ev, **fields: journal.append((ev, fields)) if ev == 'ear_final' else None
    feed_recording(rig, lambda t: 220 - 0.06 * t, lambda t: 1.0, 1500)
    rig.worker.heard(1, 'свойство тела сопротивляться изменению своего движения')
    rig.pump(TICK * 2)
    finals = [fields for ev, fields in journal if ev == 'ear_final']
    pros = finals[-1].get('prosody') if finals else None
    assert rig.c.ear_finals > 0, (
        f'the controller counted {rig.c.ear_finals} ear finals through the call: the intonation numbers of the recording did not reach the call journal (row: the ControlledMedia test is open)'
        + (f'; the ear itself computed prosody={pros}' if pros else '')
    )
    rig.close()


def first_portion_delay(rig, question, head):
    """Ask ``question`` through the real call and return the seconds from the question to the first portion cue ``head``."""
    import helpers_s6_state as S
    rig.w.feed(S.turn_created('u1', 'user', question.split()[0]))
    rig.w.feed(S.turn_done('u1', 'user', question))
    began = rig.w.clock.t
    for _ in range(400):
        rig.pump(TICK)
        cues = rig.cues()
        if cues and any(c.text == head for c in cues):
            return next(c.t for c in cues if c.text == head) - began
    return None


def test_the_delay_to_the_first_portion_does_not_grow(call):
    """Acceptance: «задержка порции не растёт» — two ask cycles through a real ControlledMedia; the delay to the first portion of the second
    cycle must be no larger than the first (the prosody meter must not cost the portion its timing)."""
    head = 'Статья 17 Налогового кодекса —'
    first = first_portion_delay(call(**LIVE_RULES), 'Семнадцатая статья Налогового кодекса', head)
    second = first_portion_delay(call(**LIVE_RULES), 'Семнадцатая статья Налогового кодекса', head)
    assert first is not None, 'the first portion never came through the real call'
    assert second is not None, 'the second portion never came through the real call'
    assert second <= first + 0.05, f'the portion delay grew: first {first:.3f} s, second {second:.3f} s'
