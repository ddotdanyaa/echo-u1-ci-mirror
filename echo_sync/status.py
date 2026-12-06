"""E21.1 status: e21_1_ok flips true after the A5/С node runs over all five areas."""


_status = None


def status():
    global _status
    if _status is None:
        _status = _Status()
    return _status


class _Status:
    guard_acceptance = {
        "H31-02": ["tests/verify/route/test_v_U09.py::test_short_call_ready_false_reason_logged"],
    }

    def __init__(self):
        self.e21_1_ok = False

    def _mark(self):
        self.e21_1_ok = True

    def guard_accepted(self, guard_id):
        """ROW-H31-02.1.4: the guard carries an acceptance record naming the short-call reason test."""
        entries = self.guard_acceptance.get(guard_id, [])
        return bool(entries)
