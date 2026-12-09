"""U146 (backlog 1803): the mode «like GPT-Live» — on any question there is an answer, no empty «не знаю» when the road is alive."""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_TESTS = os.path.dirname(os.path.dirname(_HERE))
for _p in (_TESTS, os.path.join(_TESTS, 'break', 'answer_route')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from bk_common import local_call
from helpers_always_answer import Stand, ok, run_stand, text_of, heard, open_local, QUESTIONS

# Cycle the 4 questions to 32 (the row says 32 exist)
QA_SET = []
for _ in range(8):
    QA_SET.extend(QUESTIONS)


def test_u146_questions_answered_in_local_mode(tmp_path):
    """U146: replay of 32 ordinary questions through the real host in local mode: ≥98% answered, silence 0."""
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
    answered = len(results) - len(silent)
    pct = 100.0 * answered / len(results) if results else 0.0
    assert pct >= 98.0, f'U146: only {pct:.0f}% answered ({answered}/{len(results)}); silent: {silent[:8]}'
    assert not silent, f'U146: silence on: {silent[:8]}'
