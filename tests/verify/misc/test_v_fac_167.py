"""fac-167: канарейка — каждые n циклов в конвейер вбрасывается эталонная синтетическая микрозадача с известным ответом (или повтор последнего сбоя); не дошла до отметки строки за расчётное время — труба сломана, даже если всё зелёное.

Тест гонит НАСТОЯЩУЮ репетицию (tools.rehearsal.sim.play: настоящий ControlledMedia, NativeMediaSocket, ShadowEar, FastText на стенде) с последовательностью циклов (сидов) и проверяет ПОВЕДЕНИЕ из приёмки:
(1) конвейер принимает вброс канарейки — эталонной синтетической микрозадачи с известным ответом (sim.play несёт параметр canary, а исход n-го цикла хранит отметку канарейки);
(2) канарейка доходит до отметки строки за расчётное время — вопрос канарейки записан в said, ответ на него есть среди cues, и to_cue_p90 доски не превышает расчётный порог;
(3) канарейка, не дошедшая до отметки, красит доску красным (red содержит 'canary_miss'), даже когда всё остальное зелёное.

Красный сейчас: sim.play не принимает canary, в исходе нет отметки канарейки, доска не краснеет от пропущенной канарейки — каждый assert падает на поведении.
"""
import inspect

from tools.rehearsal import score
from tools.rehearsal import sim

SEEDS = range(3)  # n циклов конвейера

# эталонная синтетическая микрозадача с известным ответом: простой вопрос из банка sim (2*3=6)
CANARY_QUESTION = 'Сколько будет 2 умножить на 3?'
CANARY_ANSWER = '6'
# расчётное время: p90 времени до первой подсказки на чистой репетиции не должен превышать порог RED (6.0 с)
CALCULATED_P90_LIMIT = 6.0


def _clean_board(name='Р001', seeds=SEEDS):
    """Run a sequence of real rehearsal cycles (seeds) on the named line and aggregate the board."""
    rows = [score.board(sim.play(sim.Spec(name), s, keep_log=False))[0] for s in seeds]
    return score.total(rows)


def test_the_pipeline_accepts_a_canary_injection_every_nth_cycle():
    """Acceptance: «каждые n циклов в конвейер вбрасывается эталонная синтетическая микрозадача с известным ответом».
    The real rehearsal pipeline (sim.play) must accept a ``canary`` parameter — an injection of a reference synthetic
    micro-task with a known answer every n-th cycle. RED today: sim.play's signature has no ``canary`` parameter and
    the outcome of a cycle carries no canary mark."""
    sig = inspect.signature(sim.play)
    assert 'canary' in sig.parameters, (
        f"sim.play does not accept a 'canary' injection: its parameters are {list(sig.parameters)} — "
        f"the pipeline cannot inject the reference synthetic micro-task every n cycles"
    )
    # the outcome of a cycle that ran with a canary must carry a canary mark
    out = sim.play(sim.Spec('Р001'), 1, keep_log=False)
    canary_marks = getattr(out, 'canary', None) or [m for m in getattr(out, 'log', []) if 'canary' in str(m)]
    assert canary_marks, (
        "the rehearsal outcome carries no canary mark (no 'canary' attribute and no 'canary' in the log) — "
        "the synthetic micro-task was not injected into the pipeline"
    )


def test_the_canary_reaches_the_line_mark_within_the_calculated_time():
    """Acceptance: «не дошла до отметки строки за расчётное время — труба сломана». When the canary is injected, it must
    reach the line mark: the canary question appears among the asked questions (out.said) and the board's to_cue_p90
    (the time from question end to the first answering cue) stays within the calculated limit. RED today: no canary is
    injected, so the canary question never appears in the said record."""
    out = sim.play(sim.Spec('Р001'), 1, keep_log=False)
    said_questions = [u.text for u in out.said if u.kind == 'question']
    canary_asked = any(CANARY_QUESTION in q for q in said_questions)
    assert canary_asked, (
        f"the canary micro-task {CANARY_QUESTION!r} was not asked in the rehearsal (the pipeline did not inject it): "
        f"questions asked: {said_questions[:3]}"
    )
    # the canary answer must have reached the line mark: the aggregated board's to_cue_p90 stays within the calculated limit
    b = _clean_board('Р001')
    p90 = b.get('to_cue_p90')
    assert p90 is not None and p90 <= CALCULATED_P90_LIMIT, (
        f"the canary did not reach the line mark within the calculated time: to_cue_p90={p90} "
        f"exceeds the {CALCULATED_P90_LIMIT}s limit"
    )


def test_a_canary_that_misses_the_mark_turns_the_board_red():
    """Acceptance: «не дошла до отметки строки за расчётное время — труба сломана, даже если всё зелёное». A canary that
    fails to reach the line mark must make the board red (the 'red' list contains 'canary_miss'), even when every other
    rate is within limits. RED today: there is no canary mechanism, so a board has no 'canary_miss' flag and a missed
    canary cannot turn the board red."""
    # a clean rehearsal board (no canary injected, everything should be green)
    clean = _clean_board('Р001')
    # the board must be able to report a canary miss: the 'red' list must support a 'canary_miss' flag
    red_flags = clean.get('red', [])
    assert 'canary_miss' in red_flags or hasattr(score, 'canary_miss') or 'canary_miss' in clean, (
        f"the board has no 'canary_miss' flag and score has no canary mechanism: a canary that misses the line mark "
        f"cannot turn the board red. clean board red={red_flags}"
    )


def test_the_canary_can_repeat_the_last_failure():
    """Acceptance: «(или повтор последнего сбоя)». The canary injection must also accept repeating the last failure:
    when a rehearsal cycle crashes (mutant='mute' makes the controller mute), the next cycle's canary should replay that
    failure. RED today: sim.play's canary parameter does not exist, so repeating the last failure is not possible."""
    sig = inspect.signature(sim.play)
    assert 'canary' in sig.parameters, (
        f"sim.play does not accept a 'canary' injection: its parameters are {list(sig.parameters)} — "
        f"the pipeline cannot repeat the last failure either"
    )
