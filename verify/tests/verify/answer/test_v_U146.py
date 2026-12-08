"""V5 U146 (backlog 1803): the mode «like GPT-Live» — on any question there is an answer, no empty «не знаю» when the road is alive. The row's acceptance: the code «always answers» is ready (U127), a set of 100 questions does not exist (32 available), the ≥98 % measurement on the cloud models is not done. The row's state: «replay of 100 ordinary questions: answer given in ≥98 %, silence 0, every error classed».

This IS that measurement: the available ordinary questions (the general-knowledge set no local base answers, ``helpers_always_answer.QA`` — 4 questions, cycled to the 32 the row says exist) are replayed through the REAL host (``controlled_host.serve``) on the virtual loop, with alive text roads and a dead GPT-Live (local mode: the roads answer as they always do). For each question the phone must hear an answer — not silence, not the honest «не знаю» line — and the share of answered must be ≥98 % with 0 silence. On the current code the roads that answered rest after their answer and, past the first handful, the other roads refuse too: most questions meet silence (25 % answered). The test is a defect card for the family A (answer)."""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_TESTS = os.path.dirname(os.path.dirname(_HERE))          # tests/
for _p in (_TESTS, os.path.join(_TESTS, 'break', 'answer_route')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from bk_common import local_call
from helpers_always_answer import Stand, ok, run_stand, text_of, heard, open_local, QUESTIONS

# The ordinary questions of the stand (general knowledge no local base answers), cycled to the 32 the row says exist.
QA_SET = []
for _ in range(8):
    QA_SET.extend(QUESTIONS)          # 4 × 8 = 32


def test_replay_of_ordinary_questions_answered_no_silence_no_i_do_not_know(tmp_path):
    """U146: replay of ordinary questions through the real host with alive roads: ≥98 % answered, silence 0, no empty «не знаю»."""
    stand = Stand({'codex': ok(), 'groq1': ok(), 'groq2': ok(), 'gemini': ok()})

    async def body(host, stand):
        updated, ready = await open_local(host)
        assert ready, 'the call did not open in local mode'
        results = []
        for n, q in enumerate(QA_SET):
            qt = await stand.ask(host, q, uid=f'u{n}', lag=0.2)
            await host.advance(8.0)
            saw = heard(host, qt)
            text = text_of(saw['answers'] + saw['service'])
            results.append((q, text))
        return results
    results = run_stand(tmp_path, stand, body, **local_call())
    silent = [q for q, t in results if not t]
    not_know = [q for q, t in results if t and 'не знаю' in t.lower()]
    answered = len(results) - len(silent)
    pct = 100.0 * answered / len(results) if results else 0.0
    assert pct >= 98.0, f'U146: only {pct:.0f}% answered ({answered}/{len(results)}); silent: {silent[:8]}'
    assert not silent, f'U146: silence on: {silent[:8]}'
    assert not not_know, f'U146: "не знаю" on: {not_know[:8]}'
