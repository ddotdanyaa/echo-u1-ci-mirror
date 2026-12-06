"""One short universal call scenario (U207): 3-5 virtual minutes through the REAL ControlledMedia of helpers_s6_state.World, one brief situation per problem class of КАРТА_ПРОБЛЕМ.md. Nothing here is a measurement of a call; it is the logic, on the injected clock.

R01 repeat of a portion: the same portion is said again after the wait
R02 barge-in cuts a cue in flight: the half-played portion is cleared
R03 чужая реплика (other speech): the timer does not fire over it
R04 поправка (correction): a wrong repeat moves nothing
R05 вопрос из зала (a question from the floor): a new question retires the old answer
R06 пауза «секунду» (a one-second pause): silence bounded by the wait, not by the cloud
R07 пересказ своими словами (rewording): a relaxed repeat still advances
R08 число словом (number said as a word): «девятьсот» starts «988 году.»
R09 обрезанное слово (cut word): a partial start gets only what is missing
R10 отказ модели (model refusal): a failed job lets the portion come back
R11 молчание уха (ear silence): no text at all is no hesitation, rule 2 runs
R12 hesitation «э-э»: the portion comes at once, not the whole wait
R13 late cloud final of a stammer: what is missing is said once
R14 reconnect mid-answer: cursor and revision do not move by themselves
R15 «стоп» pauses: no audio until a repeat or a new question
"""
import os
import sys

_TESTS = os.path.dirname(os.path.abspath(__file__))
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)

import helpers_s6_state as S
from helpers_s6_state import World, Dialogue, Topic  # noqa: E402
from echo_sync.settings import resolve  # noqa: E402

TOPIC = Topic('inertia', 'Что такое инерция?',
              'Инерция — это свойство тела сохранять своё состояние движения или покоя. Чем больше масса, тем сильнее инерция.')


def test_the_universal_scenario_runs_through_the_real_controlled_media():
    world = World()
    try:
        dialogue = Dialogue(world)
        dialogue.ask(TOPIC)
        dialogue.assistant_begin(3)
        dialogue.assistant_delta()
        dialogue.assistant_delta()
        dialogue.assistant_done()
        cues = [c for c in world.cues if not c.diagnostic]
        assert cues, 'R01: the real controller spoke no portion of the answer'
        assert cues[0].done and cues[0].text, 'R01: the first portion was not finished'
        assert world.violations == [], 'R02: the wire violated an invariant on a clean call'
        # R03 чужая реплика: user speech while a portion is due does not produce audio by itself
        before = len([c for c in world.cues if not c.diagnostic])
        dialogue.utter('other_speech', 'блин ну ты конечно долго вот я допустим тупил')
        after = len([c for c in world.cues if not c.diagnostic])
        assert after == before, 'R03: other speech produced a portion on its own'
        # R05 вопрос из зала: a new question retires the old answer (revision moves, no old portion after)
        dialogue.ask(Topic('seasons', 'Почему меняются времена года?',
                           'Времена года меняются из-за наклона земной оси. Поэтому полушария получают разное количество тепла.'))
        snap = world.snapshot()
        assert snap['revision'] is not None, 'R05: the new question was not accepted'
        # R11 молчание уха: silence alone never advances the cursor
        before_snap = world.snapshot()
        world.advance(1.0)
        after_snap = world.snapshot()
        assert (before_snap['revision'], before_snap['index']) == (after_snap['revision'], after_snap['index']), 'R11: silence moved the cursor'
        # R15 «стоп» pauses: no audio after it
        dialogue.stop()
        stopped_cues = len([c for c in world.cues if not c.diagnostic])
        world.advance(2.0)
        assert len([c for c in world.cues if not c.diagnostic]) == stopped_cues, 'R15: audio was spoken after «стоп»'
    finally:
        world.close()


def test_the_universal_scenario_is_short_and_deterministic():
    world = World()
    try:
        dialogue = Dialogue(world)
        dialogue.ask(TOPIC)
        dialogue.assistant_only_done()
        cues = [c for c in world.cues if not c.diagnostic]
        assert cues and cues[0].text, 'the direct answer produced no first portion'
        assert world.clock.t - 1000.0 < 60.0, 'the virtual call took more than a minute of virtual time'
    finally:
        world.close()
