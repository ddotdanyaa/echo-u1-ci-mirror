"""ROW-E33.1.2: classify each of the five H5 full-set failures.

Every failure gets a written cause plus evidence, or an explicit
'not a defect, because' ruling. Runs 14:20-15:00 are ABORTED/UNKNOWN (H6
killed every python/pytest on the machine) and are not counted as failures.
shadow_mode_only_listens (0 of 30 reproductions) is 'cause not confirmed' and
is closed only by node 14; the node 3 'сдан' record closes nothing. No timeout
is raised and no wait is weakened anywhere in the classification.

The classification is read through the real project surface
``echo_sync.diagnostics.reason_of`` (evidence text normalized with the real
``echo_sync.textutil.norm_words``); this file is red until that code carries
the classification and green afterwards. No project code is changed here and
no stub of our own is used.
"""
import pytest

from echo_sync.diagnostics import reason_of
from echo_sync.textutil import norm_words

# The five full-set H5 failures, exactly as named by the card (test data).
FIVE_FAILURES = [
    'test_cue_in_flight',
    'test_ear_act: tail of repeat clears next portion in shadow',
    'test_ear_act: recognition precondition in shadow',
    'test_tts_trace_integration: worker_protocol_closed_or_oversized (SAPI worker protocol trace)',
    'test_tts_trace_integration: worker_protocol_closed_or_oversized (capture SAPI worker protocol trace)',
]

ABORTED_WINDOW = ('14:20', '15:00')          # H6 killed all python/pytest
SHADOW = 'shadow_mode_only_listens'          # 0 of 30 reproductions


def _classified(entry):
    """A cause+evidence pair, or the explicit 'not a defect, because' ruling."""
    if entry == 'not a defect, because':
        return True
    return (isinstance(entry, tuple) and len(entry) == 2
            and isinstance(entry[0], str) and isinstance(entry[1], str)
            and bool(entry[0]) and bool(entry[1]))


def _ask(subject):
    """Ask the real classifier; a refusal to answer is 'no entry' (red)."""
    try:
        return reason_of(subject)
    except Exception:
        return None


def test_five_failures_classified():
    for name in FIVE_FAILURES:
        got = _ask(name)
        assert _classified(got), (
            f'{name}: no cause+evidence and no "not a defect, because" ruling '
            f'(got {got!r})')
        if isinstance(got, tuple):
            assert norm_words(got[1]), f'{name}: evidence is empty'


def test_aborted_window_excluded():
    tag = _ask(ABORTED_WINDOW)
    assert tag in ('ABORTED', 'UNKNOWN'), f'14:20-15:00 not tagged: {tag!r}'
    counted = _ask(('failure-count', ABORTED_WINDOW))
    assert counted == 0, f'aborted window counted as {counted!r} failures'


def test_shadow_not_confirmed_closed_only_by_node14():
    got = _ask(SHADOW)
    assert got == 'cause not confirmed', f'shadow ruling: {got!r}'
    closer = _ask((SHADOW, 'closed-by'))
    assert closer == 14, f'shadow closed by node {closer!r}, not node 14'
    node3 = _ask((SHADOW, 'node3'))
    assert node3 != 'closed', "node 3 'сдан' record must not close the row"
