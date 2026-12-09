"""V2 U237: the owner's «уточнение» (a short clarification that repeats a figure of the answer without «нет») is a breaker: after an answer it must reach the job and leave the cursor where it stood. The old test of the same row pinned the exact dictated text of an interruption; the product rewrites the interruption, so the text check was ungreenable. This is the same acceptance (the owner's breaking techniques through the real ControlledMedia) narrowed to one behaviour: a kind of question that is a clarification, not a dispute, must still be heard by the job.

Real ControlledMedia (rig ``call`` of test_h3_tempo), the working call profile, the same fixtures as the family's doubt test (E44). A red test here is a found defect of the row's «уточнение» breaker: the clarification is dropped and the job is never asked."""
import pytest

from question_kit import BAPTISM, LIVE_RULES, call, plan, user_turn      # noqa: F401 - call is the fixture

# the owner's «уточнение»: a short doubt that repeats the figure the answer just gave, without a «нет».
# «перебивание, уточнение, стоп, долгая тишина, смена темы, поиск, память» — U237 row.
CLARIFICATIONS = ['В 988?', 'Точно в 988', 'В девятьсот восемьдесят восьмом?']


@pytest.mark.parametrize('said', CLARIFICATIONS, ids=['figure', 'figure-explicit', 'figure-words'])
def test_a_clarification_after_an_answer_reaches_the_job_and_the_cursor_stands(call, said):
    rig = call(**LIVE_RULES)
    plan(rig, asked=BAPTISM, answer='Крещение Руси было в 988 году. Это князь Владимир.')
    cursor = rig.c.state().get('chunk_index')
    rig.pump(1.0)
    user_turn(rig, 'u1', said)
    assert rig.fake.runs[1:], f'the clarification {said!r} never reached the job (the «уточнение» breaker was dropped)'
    assert rig.c.state().get('chunk_index') == cursor, 'the cursor advanced after a clarification'
