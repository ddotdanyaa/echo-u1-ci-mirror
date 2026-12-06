"""ROW-E10 row status: read/update the named row's state."""

_status = {}


def update(row, state):
    _status[row] = state


def read(row):
    return _status.get(row, "блокер")
