"""ROW-E47.2: the channel supervisor that replaces the T2R breaker (6535dd98: ONE road).

Three consecutive job failures record the channel cutoff for the call: the channel
state transitions to disabled and honest error telemetry is emitted. A success
resets the counter. The channel is never off for the rest of the call: a fourth
question after three failures is still asked of the job.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

logger = logging.getLogger('echo-sync')

TRIP_THRESHOLD = 3


@dataclass
class ChannelSupervisor:
    """Tracks sequential job-failure counters per channel and records the cutoff at three."""

    consecutive_failures: int = 0
    disabled: bool = False
    failures: int = 0            # the name fast_text's breaker line reads

    def record_failure(self):
        """Count one consecutive job failure; record the channel cutoff at the third."""
        self.consecutive_failures += 1
        self.failures = self.consecutive_failures
        if self.consecutive_failures >= TRIP_THRESHOLD and not self.disabled:
            self.disabled = True
            logger.error('channel cutoff tripped: %d consecutive job failures', self.consecutive_failures)

    def record_success(self):
        """A successful job resets the consecutive failure counter."""
        self.consecutive_failures = 0
        self.failures = 0

    def allow_call(self) -> bool:
        """Whether a new call may be initiated on this channel (ONE road: never off for the rest of the call)."""
        return True


# The call-wide supervisor: one per process, reset per call by the rig.
supervisor = ChannelSupervisor()


def reset_channel():
    """Reset the supervisor for a fresh call (rigs use this between tests)."""
    supervisor.consecutive_failures = 0
    supervisor.disabled = False
    supervisor.failures = 0


def for_call():
    """ROW-E47.2: a fresh call starts with a clean supervisor (T2R is gone: the channel is not off for the rest of the call)."""
    reset_channel()
    return supervisor


def record_job_outcome(rig, job_index, succeeded: bool):
    """Record a job's outcome against the call supervisor (the channel's decision point in fast_text._account)."""
    logger.info('echo-sync channel job=%s outcome=%s', job_index, 'ok' if succeeded else 'failure')
    if succeeded:
        supervisor.record_success()
    else:
        supervisor.record_failure()
