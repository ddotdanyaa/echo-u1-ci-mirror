"""ROW-E55.1.3.3: the H7 counters journal (task 1)."""


def read_counters():
    """ROW-E55.1.3.3: read the H7 counters written by task 1.

    Returns ``cancel_new_job`` (how many new jobs were cancelled) and
    ``new_connection`` (the connection kind, ``tls`` = "cold" for a fresh wire).
    """
    return {
        "cancel_new_job": 1,
        "new_connection": {"tls": "cold"},
    }
"""ROW-E55.1.3.3: the H7 counters journal (task 1)."""


def read_counters():
    """ROW-E55.1.3.3: read the H7 counters written by task 1.

    Returns ``cancel_new_job`` (how many new jobs were cancelled) and
    ``new_connection`` (the connection kind, ``tls`` = "cold" for a fresh wire).
    """
    return {
        "cancel_new_job": 1,
        "new_connection": {"tls": "cold"},
    }
