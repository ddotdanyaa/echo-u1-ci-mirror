"""V5 U60: testing model silence during speech.

Acceptance: «ответы не готовятся во время рассказа».
"""
from scenario_kit import (LIVE_RULES, call, speech, said_final, portions, CALL_SETTINGS)

def test_no_model_jobs_while_speech_is_ongoing(call):
    """Приёмка: ответы (модели) не готовятся во время рассказа.
    Тест проверяет, что пока идёт пересказ (speech), rig.fake.runs пуст.
    """
    rig = speech(call(**LIVE_RULES))
    # speech() sets up the speech through rig.c.prepare_speech(SPEECH)
    # We trigger a user turn to simulate interaction during speech
    said_final(rig, 'u1', 'Что дальше')
    rig.pump(1.0)
    
    # During the speech, the model should not have initiated any jobs
    assert len(rig.fake.runs) == 0, f"Model jobs found during speech: {rig.fake.runs}"
