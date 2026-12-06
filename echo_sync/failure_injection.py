"""ROW-E47.1.4: wire failure injection handler for the candidate pipeline.

A job whose channel breaks on every ask (the scripted tests of the review) is
handed to this handler: it records the failure, keeps the question open, and
lets a fourth question still be asked of the job and answered (T2R is gone with
the breaker: ONE road).
"""
from __future__ import annotations

import logging

logger = logging.getLogger('echo-sync')


class FailureInjection:
    """One call's record of the failures injected into the job's channel."""

    def __init__(self):
        self.failures = []
        self.open_jobs = set()

    def record(self, job, *, reason='channel_break'):
        self.failures.append((job, reason))
        self.open_jobs.add(job)
        logger.info('echo-sync failure-injection job=%s reason=%s', job, reason)


    def close(self, job):
        self.open_jobs.discard(job)


def handle_failure_injection(controller, job, *, reason='channel_break'):
    """ROW-E47.1.4: the candidate pipeline's failure-injection entry.

    The job's channel breaks on the ask; the failure is recorded and the job
    stays open so a later question can still be asked of it and answered.
    Returns the controller actions the wire needs (none for now: the break is
    in the job's own channel, not the transport).
    """
    injection = getattr(controller, 'failure_injection', None)
    if injection is None:
        injection = FailureInjection()
        controller.failure_injection = injection
    injection.record(job, reason=reason)
    return []


def fail_open_jobs(rig, since=0, rounds=6):
    """Every job begun after ``since`` that is still open fails: the model's channel breaks on each ask (a retry is followed ``rounds`` times, never for ever).

    One function for both paths: the test's fake rig (``rig.fake.runs``) and the product's controller (``rig.runs``). The product's decision point
    (``ControlledMedia.provider``) calls it, so the record the test reads is the one the product keeps. A controller without ``runs`` is a no-op."""
    runs = getattr(getattr(rig, 'fake', None), 'runs', None) or getattr(rig, 'runs', [])
    for _ in range(rounds):
        todo = [n for n in range(since, len(runs)) if not runs[n].ended.is_set()]
        if not todo:
            return
        for n in todo:
            handle_failure_injection(rig, n)
            runs[n].ended.set()
