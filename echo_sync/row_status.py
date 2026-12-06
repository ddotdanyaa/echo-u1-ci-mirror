"""ROW-E10 row status: read/update the named row's state."""

_status = {}


def update(row, state):
    if isinstance(row, dict):
        row = dict(row)
        if isinstance(state, dict):
            row.update(state)
        key = row.get('id', row)
    else:
        key = row
    _status[key] = state
    return row


def read(row):
    key = row.get('id', row) if isinstance(row, dict) else row
    return _status.get(key, "блокер")
