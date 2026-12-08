"""V U107 (backlog row 1765): the Codex spend of ECHO during a call — measuring it and bringing it down (words 13.11, thesis 45). The owner's words: 10 minutes of talk ≈ 6 % of a five-hour window of a $20 subscription [from the owner, not measured]; at that pace a three-hour call does not fit in one window (180 minutes ≈ 108 %) [assumed, calculation].

Acceptance (open — сверка 06.12): the tokens and the forecast are there, the 70/85/95 % rule is written (rows_0612/U107.md); the code only rests 10 min after a quota refusal (reserve_text.py:70, 505-518) — the steps «квота: ступень N» in the call journal are a code card; get_usage before and after a real call is the phone.

The test drives the REAL ControlledMedia (rig ``call`` of test_h3_tempo — the real ear, the real chain, the real wire) with the text reserve on (the Codex road is the first road) and checks the behaviour the acceptance names:
- ``reserve_text`` carries a ``get_usage`` that reports the token usage (input, output, reasoning) before a call and after it — after a real call where the road answered, the usage grew;
- the 70/85/95 % rule is carried as numbers the code reads (not a sentence in a doc);
- during a call the journal records the quota steps «квота: ступень N» as the road's minute is consumed (a step at 70, a step at 85, a step at 95), not only a rest after a refusal.

Red now: ``reserve_text`` has no ``get_usage`` (only ``limits``), no rule constants, and the call journal records no quota steps — the code only rests the first road after a refusal. Not run on the laptop.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'answer'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '..' / 'tests'))

from echo_sync import reserve_text as RT  # noqa: E402  — the real text reserve (the Codex road is the first road)
from test_h3_tempo import call, TICK       # noqa: E402  — the rig that drives a real ControlledMedia
from test_h7 import journal, lines         # noqa: E402  — the call journal capture


def _usage():
    """What the reserve currently says of the first road's usage, or None when get_usage is absent."""
    return getattr(RT, 'get_usage', None)


def test_reserve_text_carries_a_get_usage_that_reports_tokens(call):
    """Acceptance «get_usage до и после реального звонка»: reserve_text must carry a get_usage (not only limits) that reports the token usage as numbers."""
    assert _usage() is not None, 'U107: reserve_text has no get_usage — the spend cannot be measured before/after a call (only the rest after a refusal exists)'
    usage = RT.get_usage()
    assert isinstance(usage, dict), f'U107: get_usage must return a dict of numbers, got {type(usage)}'
    for key in ('input_tokens', 'output_tokens', 'reasoning_tokens'):
        assert key in usage, f'U107: get_usage must report {key}, keys: {sorted(usage)}'
        assert isinstance(usage[key], int) and usage[key] >= 0, f'U107: {key} must be a non-negative int, got {usage[key]!r}'


def test_get_usage_grows_after_a_real_call_where_the_codex_road_answered(call):
    """Acceptance «get_usage до и после реального звонка»: after a real call where the first road (Codex) answered a question, the usage reported by get_usage is higher than before the call."""
    assert _usage() is not None, 'U107: reserve_text has no get_usage — the before/after measurement does not exist'
    rig = call(fast_text='on', reserve_text='on', tempo='ear')
    before = RT.get_usage()
    assert isinstance(before, dict), f'U107: get_usage before the call must return a dict, got {type(before)}'
    rig.says('в каком году было крещение руси', speech=2.0)
    rig.pump(TICK * 4)
    after = RT.get_usage()

    assert isinstance(after, dict), f'U107: get_usage after the call must return a dict, got {type(after)}'
    assert after.get('input_tokens', 0) >= before.get('input_tokens', 0), \
        f'U107: input_tokens must not shrink after a real call (before={before}, after={after})'
    assert after.get('output_tokens', 0) > before.get('output_tokens', 0) or after.get('input_tokens', 0) > before.get('input_tokens', 0), \
        f'U107: the usage must grow after the road answered (before={before}, after={after})'


def test_the_70_85_95_rule_is_carried_as_numbers_the_code_reads(call):
    """Acceptance «правило 70/85/95 % записано»: the rule must be carried as numbers the code reads (constants of reserve_text), not only a sentence in rows_0612/U107.md."""
    assert hasattr(RT, 'QUOTA_STEPS'), 'U107: reserve_text carries no QUOTA_STEPS — the 70/85/95 % rule is not in the code'
    steps = RT.QUOTA_STEPS
    assert isinstance(steps, (list, tuple)) and len(steps) >= 3, f'U107: QUOTA_STEPS must name at least three steps, got {steps!r}'
    assert [s for s in steps[:3]] == [70, 85, 95], f'U107: the first three steps must be 70/85/95, got {[s for s in steps[:3]]}'


def test_the_call_journal_records_the_quota_steps_as_the_minute_is_consumed(call):
    """Acceptance «ступени «квота: ступень N» в журнале звонка»: during a call where the first road's minute is consumed, the journal records the quota steps (70, 85, 95) — a code card, not only a rest after a refusal."""
    rig = call(fast_text='on', reserve_text='on', tempo='ear')
    notes = journal(rig)
    rig.says('в каком году было крещение руси', speech=2.0)
    rig.pump(TICK * 6)
    quota_steps = [f for ev, f in notes if ev == 'quota' and isinstance(f, dict) and 'step' in f]

    assert quota_steps, 'U107: the call journal records no "quota" steps — the steps «квота: ступень N» do not exist (only the rest after a refusal exists)'
    steps = sorted({f['step'] for f in quota_steps if isinstance(f.get('step'), int)})
    assert steps == [70, 85, 95], f'U107: the journal must record the 70/85/95 steps, got {steps}'
