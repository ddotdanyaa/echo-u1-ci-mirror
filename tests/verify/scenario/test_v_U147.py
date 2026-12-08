"""V5 U147: a reserve at a failure. «Резерв при сбое: ухо, модель, поиск, VPN — при отказе одного звонок продолжает на другом».

Backlog (U147, open, 06.12 13:05): «влить тест хаоса по 4 отказам (ухо, модель, поиск, VPN), следующий вопрос ≤3 с, через ControlledMedia»; acceptance: «тест хаоса по 4 отказам: следующий вопрос получает ответ ≤3 с в 4 из 4».
The chain of the stand (``tools.replay.chaos``, the real ControlledMedia on the world's virtual clock): five questions, one failure at one of them, then the next question must get its own answer within 3 s of the moment the
system had it. The failures: the ear (ear_down), the model (model_hang), the lookup (search_hang), the cloud's network, as the VPN dropping makes it (cloud_flicker). The virtual clock is the stand's: no number here is a phone's.
Not run on the laptop.
"""
import os
import sys

import pytest

_TESTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _path in (_TESTS, os.path.dirname(_TESTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from tools.replay import chaos      # noqa: E402

BOUND = 3.0
FAILURES = ('ear_down', 'model_hang', 'search_hang', 'cloud_flicker')


def next_answer_delays(monkeypatch, seed, fault, at):
    """Seconds from the moment the system had each question after the failure to the first cue that fits it (None: none)."""
    seen = {}
    original = chaos.check_chaos

    def spy(stand, out, lines):
        seen['stand'], seen['out'] = stand, out
        return original(stand, out, lines)
    monkeypatch.setattr(chaos, 'check_chaos', spy)
    chaos.run(seed, fault, at)
    stand, out = seen['stand'], seen['out']
    delays = []
    for u in stand.asked[at:]:
        had = u.final_at if u.final_at is not None else (u.ear_at if u.ear_at is not None else u.offset)
        cues = [c[0] for c in out.cues if not c[6] and c[0] >= u.onset and u.meaning[1].fits(' '.join(c[4]))]
        delays.append(round(min(cues) - had, 2) if cues else None)
    return delays


@pytest.mark.parametrize('fault', FAILURES)
def test_after_the_failure_the_next_question_is_answered_within_three_seconds(monkeypatch, fault):
    for seed in range(3):
        delays = next_answer_delays(monkeypatch, seed, fault, 2)
        assert delays, f'{fault}: seed {seed}: no question after the failure'
        first = delays[0]
        assert first is not None and first <= BOUND, f'{fault}: seed {seed}: the next question after the failure got its answer {first} s after it was had (the rule: within {BOUND} s)'
