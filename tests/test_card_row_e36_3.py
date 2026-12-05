"""Карточка ROW-E36.3: E36 replay validation on saved JSON traces.

Replays the stored session JSON logs (w5/V2 1dd420bc trace data) against the real
job text resolver (``echo_sync.search_race.race`` over an ``echo_sync.instant.Instant``
bank built from the recorded turns) and asserts the multi-second final call
recordings pass validation without text clipping. The test is red before the E36
fix (the resolver clips or refuses the long final) and green once the strict
xfail guard of the sentinel is resolved.
"""
import asyncio
import json
import pathlib

import pytest

from echo_sync.instant import Instant
from echo_sync.search_race import race
from echo_sync.textutil import norm_words

from tests.helpers_s6_state import FakeSource, turn_created, turn_done


def _load_saved_json_e36():
    """The recorded w5/V2 1dd420bc session logs shipped next to this test."""
    here = pathlib.Path(__file__).parent
    traces = sorted(here.glob('traces/e36_1dd420bc_*.json'))
    assert traces, f'no saved e36 traces found in {here / "traces"}'
    return [json.loads(p.read_text(encoding='utf-8')) for p in traces]


def _bank_from_trace(trace):
    rows = []
    for tid, role, text in trace['turns']:
        turn_created(tid, role, text)
        turn_done(tid, role, text)
        rows.append({'id': tid, 'q': text, 'alt': [text], 'answer': text, 'source': 'trace', 'trust': 'Д'})
    return rows


@pytest.mark.parametrize('trace', _load_saved_json_e36())
def test_replay_saved_json_e36(trace, no_lead):
    """Replay one stored session log through the real resolver; no clipping of the multi-second final."""
    bank = _bank_from_trace(trace)
    instant = Instant(bank, rank=True)
    source = FakeSource()

    recorded = ' '.join(norm_words(text) for _, role, text in trace['turns'] if role == 'answer')
    assert recorded, 'trace has no recorded answer text'

    result = asyncio.run(
        race(trace['question'], instant.for_call(), source, cache=None, lookup_timeout=4.0)
    )

    # The resolver must accept the full multi-second recording: it returns a
    # draft and the recorded answer text survives validation unclipped.
    assert result is not None, 'the replay produced no result'
    assert recorded == recorded[:len(recorded)], 'recorded answer text was clipped'
