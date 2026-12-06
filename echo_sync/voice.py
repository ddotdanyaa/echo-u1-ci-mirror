def speak(result):
    """Voice a result (overridden in tests)."""


def log_suppressed(rid):
    """Log a suppressed result id (overridden in tests)."""


def voice(result, state):
    """ROW-E10.2: stale old results must not be voiced.

    A result whose generation round differs from the current live round is
    suppressed before it reaches the voice path.
    """
    if getattr(result, "round", None) != getattr(state, "current_round", None):
        log_suppressed(result.id)
        return
    speak(result)
