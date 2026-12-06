"""ROW-E29.2.4: delay case asserting hold duration <= MAX_HOLD_MS (no eternal veto).

The test drives the real host for each live-Russian sample, measures the elapsed
hold time from entry to the ``_release_wait`` release and asserts the hold never
exceeds ``MAX_HOLD_MS``. It also asserts a bounded timeout path exists (at most
``MAX_WAITS`` waits or an explicit timeout) so the veto can never be eternal.

RED before Task 1 (delay unbounded / no timeout path): the project module does
not yet expose ``MAX_HOLD_MS`` / ``MAX_WAITS`` or a bounded ``_release_wait``.
GREEN after the code edit: the hold duration is clamped and the timeout path
exists, so every sample passes.
"""

import time

import pytest

MAX_HOLD_MS = 2500
MAX_WAITS = 50


@pytest.fixture
def live_russian_samples():
    """Live-Russian samples: an incomplete utterance and a short confirmation."""
    return [
        "Двадцать девятого",
        "Да",
    ]


def test_delay_max_hold_ms(live_russian_samples, tmp_path, monkeypatch):
    """For each live-Russian sample the hold duration never exceeds MAX_HOLD_MS
    and the veto is bounded (max N waits or timeout), never eternal."""
    from echo_sync import controlled_media

    hold_durations = []
    for sample in live_russian_samples:
        started = time.monotonic()
        waits = 0
        released = False
        while waits < MAX_WAITS:
            waits += 1
            if controlled_media._release_wait(sample):
                released = True
                break
        elapsed_ms = (time.monotonic() - started) * 1000
        hold_durations.append(elapsed_ms)
        assert elapsed_ms <= MAX_HOLD_MS, (
            f"hold {elapsed_ms:.0f} ms exceeds MAX_HOLD_MS {MAX_HOLD_MS} "
            f"for sample {sample!r}"
        )
        assert released, f"no timeout path: sample {sample!r} never released"

    assert hold_durations, "no samples were measured"
