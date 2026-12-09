"""V5 U94 (backlog 1735, epic): one owner per decision. The classifier must treat a new thematic utterance
(no question word) as a new turn (question) when a portion waits, so the engine opens a new job for it.

Drives the real ControlledMedia through the rig ``call`` (the ear, the job's stream and the cloud's events
are scripted; the controller and the wire are the product's). Red on the current code: the new utterance
does not open a new job (``rig.fake.runs`` stays at 1)."""
from answer_kit import LIVE, call, texts

# The question has a content stem ("работ") the portion does not carry.
QUESTION = 'Как работает квантовый компьютер?'
# The waiting portion is short and does not include "работает".
PORTION = 'Квантовый компьютер использует кубиты.'
# The new thematic utterance is long (no question word), carries "работ" (the question's own topic),
# is not an attempt at the portion (much longer than it), and has verbs.
NEW_TALK = 'Работа квантового компьютера основана на кубитах которые решают задачи быстрее'

def test_v_U94_thematic_utterance_while_waiting_opens_new_job(call):
    """After a portion waits (the job said it but is not finished), a new utterance on the same theme
    (no question word) must reach the model: a new job opens."""
    rig = call(**LIVE)

    # Step 1: Ask the first question
    rig.says(QUESTION, speech=1.0)
    rig.pump(2.0)

    assert rig.fake.runs, 'precondition: the first question opened a job'
    before = len(rig.fake.runs)

    # Step 2: The job says a portion but does NOT finish - the portion waits
    last = len(rig.fake.runs) - 1
    rig.fake.run(last).say(PORTION)
    rig.pump(3.0)

    said = texts(rig)
    assert any(PORTION in t for t in said), f'precondition: the first portion was not spoken: {said}'

    # Step 3: a new utterance on the same theme, no question word
    rig.says(NEW_TALK, speech=1.0)
    rig.pump(2.0)

    after = len(rig.fake.runs)
    assert before < after, f'U94: the new thematic utterance did not open a new job ({before} -> {after})'
