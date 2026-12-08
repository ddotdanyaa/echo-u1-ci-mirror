"""V5 U60: testing speech pointer and model silence during speech.

Acceptance: «пересказ по опорным словам, ответы не готовятся во время рассказа, конец выступления».
"""
from scenario_kit import (LIVE_RULES, call, portions, said_final, speech, SPEECH, CALL_SETTINGS)

def _open(rig):
    said_final(rig, 'u1', 'Начинаем')
    rig.pump(1.0)
    return portions(SPEECH, CALL_SETTINGS)

def test_retelling_by_keywords_advances_pointer(call):
    rig = speech(call(**LIVE_RULES))
    cut = _open(rig)
    # Simulate a retelling of the first portions using keywords rather than the exact text
    said_final(rig, 'u2', 'точка безубыточности объём продаж прибыль нулевая')
    # The pointer should have advanced past the first portion if keyword matching works
    state = rig.c.state()
    assert state is not None, "controller state is None"
    assert state.get('chunk_index', 0) > 0, (
        f"Retelling by keywords failed to advance the pointer, chunk_index={state.get('chunk_index')}"
    )

def test_no_model_jobs_while_speech_is_ongoing(call):
    rig = speech(call(**LIVE_RULES))
    cut = _open(rig)
    for n, portion in enumerate(cut[:-1]):
        said_final(rig, f'r{n}', portion)
        rig.pump(0.7)
    # During the speech, the model should not be preparing answers
    assert len(rig.fake.runs) == 0, f"Model jobs found during speech: {rig.fake.runs}"
