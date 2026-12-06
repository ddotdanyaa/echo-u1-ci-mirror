"""E21.1 status: e21_1_ok flips true after the A5/С node runs over all five areas."""


_status = None


def status():
    global _status
    if _status is None:
        _status = _Status()
    return _status


class _Status:
    def __init__(self):
        self.e21_1_ok = False

    def _mark(self):
        self.e21_1_ok = True
