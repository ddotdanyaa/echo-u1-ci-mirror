"""V4 E47: a controlled refusal of the job on the final: the job's channel breaks (a controlled_answer_timeout, the cloud's «no_assistant_turn»), and the listener hears the honest refusal — the channel's «Ответа пока нет.» — as a cue (a portion, not the diagnostic "Нет ответа. Повторите вопрос." that the host frame carries).

Real ControlledMedia and wire (rig ``call``). One question, one job, one break: the honest refusal as a cue is checked. The old test chased the breaker (three failures and a fourth question) — that is the T2R automaton that is gone, and it pulled in ``tests/test_c22_reviewfix_breaker.py``. This is the one behaviour of the row: the refusal is triggered and what the listener hears is the honest refusal as a cue, not silence and not the diagnostic alone. Not run on the laptop."""
from answer_kit import LIVE, asked, call, fails, heard_all, texts      # noqa: F401
from echo_sync.controlled_media import ANSWER_WAIT_SECONDS

HONEST = 'Ответа пока нет.'


def test_the_controlled_refusal_says_the_honest_phrase_as_a_cue(call):
    rig = call(**LIVE)
    asked(rig)
    fails(rig, 0)
    rig.pump(ANSWER_WAIT_SECONDS + 2.0)
    said = texts(rig)
    every = [c.text for c in heard_all(rig)]
    assert any(HONEST in t for t in said), f'the honest refusal was not said as a cue: {said} (all cues: {every})'
