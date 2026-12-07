"""V5 E880: through scenes with transitions. One call goes through a presentation, a question, a quiz on time, a sheet of paper with dictation and back to the presentation; every rule of the behaviour holds on every transition, and no
scene asks for a word that switches a mode.

Backlog (E880, open, 06.12; owner 26.11 ~09:30: «можно резко один квиз задать, а потом снова вопрос… квиз, вопрос, а потом презентацию… потом снова к презентации вернуться»): «набор сцен через настоящий ControlledMedia, каждая сцена —
цепочка из 3–6 ситуаций; ни одна не требует слова-переключателя режима».
Real ControlledMedia over the job of the rig ``call`` with the speech of the call. The chain is told by what the speaker says: the first words of his text, a question, a quiz with options, a question off a sheet, his own repeating
of what he hears. Rules on every transition: the new question gets ITS answer (its own job); the old answer never comes back over the new one; the speech goes on where it stopped; no job for the speech. Not run on the laptop.
"""
from scenario_kit import (CALL_SETTINGS, LIVE_RULES, MARGIN, PAPER_A, PAPER_Q, PRICE, QUIZ_HINT, QUIZ_Q, SPEECH, TICK, answered, call, job_input, portions, repeats_current, said_final, speech, started, chunks,
                          user_turn, waiting_portion)      # noqa: F401 - call is the fixture


def read_back(rig, uid, count):
    """The speaker says back, one by one, the portions of the answer he was given: the answer is over."""
    for n in range(count):
        rig.pump(0.8)
        repeats_current(rig, f'{uid}{n}')
    rig.pump(TICK * 2)


def test_a_call_runs_through_presentation_question_quiz_paper_and_back_to_the_presentation(call):
    rig = speech(call(**LIVE_RULES))
    rig.c.max_auto_repeats = 0
    said_final(rig, 's1', 'Добрый день, уважаемые')
    assert rig.c.state()['chunks'] and rig.fake.runs == [], 'scene 1: the speech did not open from its own first words'
    rig.pump(1.0)
    waiting = rig.said()[-1]            # what is missing of the first portion: the start was said by the speaker himself
    assert waiting

    # scene 2: a question in the middle of the speech
    said_final(rig, 'q1', PRICE)
    answered(rig, 0, MARGIN)
    assert rig.said()[-1] == MARGIN, 'scene 2: the question got no answer of its own'
    read_back(rig, 'b1', 1)
    assert waiting in rig.said()[-1], 'scene 2 -> 3: the speech did not go on where it stopped'

    # scene 3: a quiz on time with options, at once after the question
    user_turn(rig, 'q2', QUIZ_Q)
    assert started(rig, 1), 'scene 3: the quiz got no job of its own'
    assert 'вариант г' in job_input(rig, 1).lower()
    answered(rig, 1, QUIZ_HINT)
    assert rig.said()[-1] == QUIZ_HINT and rig.said().count(MARGIN) == 1, 'scene 3: the old answer came back over the quiz'
    read_back(rig, 'b2', 1)
    assert waiting in rig.said()[-1], 'scene 3 -> 4: the speech did not go on where it stopped'

    # scene 4: a question read off a sheet, then the hand writes
    user_turn(rig, 'q3', PAPER_Q)
    assert started(rig, 2), 'scene 4: the question off the sheet got no job of its own'
    answered(rig, 2, PAPER_A)
    cut = chunks(rig)
    assert rig.said()[-1] == cut[0] and rig.said().count(QUIZ_HINT) == 1, 'scene 4: the old answer came back over the sheet'
    read_back(rig, 'b3', len(cut))

    # scene 5: back to the presentation, nobody said «presentation»
    assert waiting in rig.said()[-1], 'scene 5: the speech did not come back to where it stopped'
    assert len(rig.fake.runs) == 3, 'a job of the model was asked for the speech itself'


def test_a_quiz_right_after_a_quiz_and_a_question_after_it_are_each_answered_once(call):
    rig = call(**LIVE_RULES)
    rig.c.max_auto_repeats = 0
    user_turn(rig, 'q1', QUIZ_Q)
    answered(rig, 0, QUIZ_HINT)
    user_turn(rig, 'q2', QUIZ_Q.replace('налога на прибыль организаций', 'налога на добавленную стоимость'))
    assert started(rig, 1), 'the second quiz got no job of its own'
    answered(rig, 1, 'А, двадцать процентов.')
    user_turn(rig, 'q3', PRICE)
    assert started(rig, 2)
    answered(rig, 2, MARGIN)
    rig.pump(30.0)
    assert rig.said() == [QUIZ_HINT, 'А, двадцать процентов.', MARGIN], rig.said()
