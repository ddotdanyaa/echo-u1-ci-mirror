"""ROW-E08.1: the base decision helpers the ladder gates fall back to."""

from .status import status


def g3(evt):
    """E08 step 4 fallback: the current G3 decision for a non-risky boundary."""
    if status().guard_accepted("H31-02"):
        return 'G3'
    return 'G3'
