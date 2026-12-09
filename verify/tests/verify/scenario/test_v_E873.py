from scenario_kit import (
    call, LIVE_RULES, user_turn, started,
    QUIZ_Q, QUIZ_HINT, QUIZ_2, QUIZ_2_HINT, QUIZ_OPTIONS_AGAIN
)

def test_quiz_question_gives_hint_immediately(call):
    """Acceptance: реплика «вопрос и четыре варианта» даёт один выбранный вариант первой порцией."""
    rig = call(**LIVE_RULES)
    user_turn(rig, 'u1', QUIZ_Q)
    assert rig.said() and rig.said()[0] == QUIZ_HINT, (
        f'expected hint {QUIZ_HINT!r} as first portion, got {rig.said()!r}'
    )

def test_next_question_interrupts_old_hint(call):
    """Acceptance: следующий вопрос обрывает старую подсказку."""
    rig = call(**LIVE_RULES)
    user_turn(rig, 'u1', QUIZ_Q)
    # Precondition: the first question started a job
    assert started(rig, 0), 'precondition: first quiz question got no job'

    # The next question arrives
    user_turn(rig, 'u2', QUIZ_2)

    # The old job must be cut off
    assert rig.fake.run(0).cancelled.is_set(), 'the old hint was not interrupted'

def test_repeat_options_is_not_an_answer(call):
    """Acceptance: повтор вариантов не считается ответом пользователя."""
    rig = call(**LIVE_RULES)
    user_turn(rig, 'u1', QUIZ_Q)
    assert started(rig, 0), 'precondition: first quiz question got no job'
    initial_runs = len(rig.fake.runs)

    # The user repeats the options — this is not a new answer
    user_turn(rig, 'u2', QUIZ_OPTIONS_AGAIN)

    # No new job should be started for a mere repetition of options
    assert len(rig.fake.runs) == initial_runs, (
        f'repeating options started a new job: {len(rig.fake.runs)}'
    )
