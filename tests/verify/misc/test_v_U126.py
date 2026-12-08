"""V U126 (backlog row 1783): the watchdog fires on an event, it does not poll every 5 seconds; in idle the poll is no more often than the given number.

Acceptance («Готово, когда»): «Довести night/NET до приёмки, в покое опрос не чаще заданного числа». The watchdog is
``echo_sync.warm.IdleGuard`` — the guard that keeps the voice, the ear and the VAD warm between calls. Its ``start(period)``
loop used ``self._stop.wait(period)``: a hard 5-second poll that the ``touch(name)`` call (a resource was used) never woke.
The guard must check a touched resource promptly (an event), and in idle it must not check more often than ``period``.

Drives the real ``warm.IdleGuard`` (the same class ``start_server_warm`` builds). A red test is a defect card for the missing
wake: on the base ``touch`` only updates the stamp and the thread sleeps the full period, so the ping is not called within
the short wait.
"""
import asyncio
import time

import pytest

from echo_sync import warm


def test_touch_wakes_the_guard_promptly_not_after_the_full_period(tmp_path):
    """Acceptance: «сторож срабатывает по событию» — after ``touch`` the guard checks the resource without waiting for the
    5-second poll. The period is 5.0 s; the ping must be called within a short wait (0.3 s), not after the period."""
    t = [1000.0]
    pings = []
    g = warm.IdleGuard(clock=lambda: t[0])
    g.add('voice', lambda: pings.append(t[0]), idle_s=0)
    thread = g.start(period=5.0)
    try:
        time.sleep(0.1)
        assert pings == [], 'the guard checked before any touch (it polls, it is not event-driven)'
        g.touch('voice')
        deadline = time.monotonic() + 0.3
        while not pings and time.monotonic() < deadline:
            time.sleep(0.01)
        assert pings, 'the guard did not check the touched resource within 0.3 s of the event (still sleeping the 5 s poll)'
    finally:
        g.stop()
        thread.join(timeout=1)


def test_in_idle_the_guard_polls_no_more_often_than_the_period(tmp_path):
    """Acceptance: «в покое опрос не чаще заданного числа» — with no events the guard does not check more often than
    ``period``. The clock stands still, so once the guard has checked, the same resource is not due again; a second check
    within the period would be a poll faster than the configured rate."""
    t = [1000.0]
    pings = []
    g = warm.IdleGuard(clock=lambda: t[0])
    g.add('voice', lambda: pings.append(t[0]), idle_s=0)
    thread = g.start(period=0.2)
    try:
        time.sleep(0.5)
        # the guard checks at most once per period; with a still clock the first check stamps the item, so the next
        # check is not due until the clock advances past idle_s — the rate limit is the period itself
        assert len(pings) >= 1, 'the guard never checked in idle'
        # more than 3 checks in 0.5 s with a 0.2 s period and a still clock would be faster than the period allows
        assert len(pings) <= 3, f'the guard checked {len(pings)} times in 0.5 s with period=0.2 (polling faster than the period)'
    finally:
        g.stop()
        thread.join(timeout=1)


def test_the_async_run_loop_wakes_on_touch_too(tmp_path):
    """Acceptance: the async ``run`` loop (used when the host has an event loop) is also event-driven: a ``touch`` wakes it
    without waiting the full period."""

    async def main():
        t = [1000.0]
        pings = []
        g = warm.IdleGuard(clock=lambda: t[0])
        g.add('voice', lambda: pings.append(t[0]), idle_s=0)
        task = asyncio.create_task(g.run(period=5.0))
        await asyncio.sleep(0.05)
        assert pings == [], 'the async guard checked before any touch'
        g.touch('voice')
        await asyncio.sleep(0.15)
        task.cancel()
        return pings

    pings = asyncio.run(main())
    assert pings, 'the async guard did not check the touched resource within the short wait'
