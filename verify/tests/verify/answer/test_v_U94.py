"""V5 U94 (backlog 1735, epic): one owner per decision. The classifier must treat a new thematic utterance
(no question word) as a new turn (question) when a portion waits, so the engine opens a new job for it.

Drives the real ControlledMedia through the rig ``call`` (the ear, the job's stream and the cloud's events
are scripted; the controller and the wire are the product's). Red on the current code: the new utterance
does not open a new job (``rig.fake.runs`` stays at 1)."""
from answer_kit import LIVE, call, texts

QUESTION = 'Что такое солнечное затмение?'
PORTION = 'Солнечное затмение — это когда Луна закрывает Солнце от наблюдателя на Земле.'
NEW_TALK = 'Солнечное затмение длится несколько минут или дольше'


def test_v_U94_new_utterance_opens_its_own_job(call):
    """After a portion waits (nobody repeated it), a new utterance on the same theme
    (no question word) must reach the model: a new job opens. The waiting portion must not sound over it."""
    rig = call(**LIVE)
    rig.says(QUESTION, speech=1.0)
    rig.pump(2.0)
    assert rig.fake.runs, 'precondition: the first question opened a job'
    before = len(rig.fake.runs)

    # the job says the portion and finishes
    last = len(rig.fake.runs) - 1
    rig.fake.run(last).say(PORTION)
    rig.fake.run(last).finish()
    rig.pump(3.0)
    said = texts(rig)
    assert said, f'precondition: the first portion was not said: {said}'

    # a new utterance on the same theme, no question word
    rig.says(NEW_TALK, speech=1.0)
    rig.pump(2.0)
    after = len(rig.fake.runs)
    assert before < after, f'U94: the new utterance never reached the model ({before} -> {after})'
