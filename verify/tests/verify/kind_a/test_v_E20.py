"""V1a E20: a person who breaks in with a correction during an active plan leaves the listener's plan intact and silent."""
from kind_a_kit import (LIVE_RULES, TERM_ANSWER, TERM_QUESTION, TICK, mark, only_the_plan_sounds, plan,
                        said_to_the_room)
from test_h3_tempo import call      # noqa: F401 - the fixture


def test_e20_background_correction_does_not_disrupt_plan(call):
    """When a third voice breaks in with a correction over an active plan, the plan remains intact and silent."""
    rig = call(**LIVE_RULES)
    plan(rig, asked=TERM_QUESTION, answer=TERM_ANSWER)
    before = mark(rig)
    
    # Third party correction
    said_to_the_room(rig, 'r1', 'Нет, ты не прав, всё было по-другому, я там был.')
    rig.pump(TICK)
    rig.pump(2.0)
    
    # 1. The plan should remain intact (revision and index)
    after = rig.w.snapshot()
    assert (after['revision'], after['index']) == (before['revision'], before['index']), \
        f'the plan was disrupted: {after["revision"]}:{after["index"]} vs {before["revision"]}:{before["index"]}'
    
    # 2. The listener should remain silent (nothing outside the plan sounds)
    assert only_the_plan_sounds(rig, before) == [], \
        f'unexpected sound in response to correction: {only_the_plan_sounds(rig, before)}'
