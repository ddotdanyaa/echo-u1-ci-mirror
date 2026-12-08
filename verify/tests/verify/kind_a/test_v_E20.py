"""V1a E20: a person who breaks in with a correction during an active plan leaves the listener's plan intact and silent (the scene roles are general, Р-16: background speech is not a new question to the listener)."""
from kind_a_kit import (LIVE_RULES, TERM_ANSWER, TERM_QUESTION, TICK, let_jobs_decline, mark, only_the_plan_sounds, plan,
                        said_to_the_room, sounded_since, spoken_failures)
from test_h3_tempo import call      # noqa: F401 - the fixture


def test_e20_person_breaking_in_with_correction_does_not_disrupt_plan(call):
    """When a third voice breaks in with a correction («Нет, ты не прав, всё было по-другому, я там был.») over an active plan, the plan and the cursor stay where they were and nothing of that remark is said."""
    rig = call(**LIVE_RULES)
    plan(rig, asked=TERM_QUESTION, answer=TERM_ANSWER)
    before = mark(rig)
    said_to_the_room(rig, 'r1', 'Нет, ты не прав, всё было по-другому, я там был.')
    rig.pump(TICK)
    let_jobs_decline(rig, before['runs'])
    rig.pump(6.0)
    assert not spoken_failures(rig), 'no failure is spoken about the correction'
    assert only_the_plan_sounds(rig, before) == [], f'a cue that is not a portion of the plan: {only_the_plan_sounds(rig, before)}'
    assert 'шест' not in ' '.join(sounded_since(rig, before)), f'the plan answer was re-said on a correction: {sounded_since(rig, before)}'
    after = rig.w.snapshot()
    assert (after['revision'], after['index']) == (before['revision'], before['index']), 'the plan and the cursor moved on background speech'
