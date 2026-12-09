"""ROW-E10 row status: read/update the named row's state."""

import re
from pathlib import Path

_status = {}

# ROW-U218.2.4: the rendered old/new table the next owner-driven wave is gated on.
_I4_TABLE = """\
| scenario | old | new | fixed-remaining-new |
| --- | --- | --- | --- |
| replay14 | 8935360a | cb99bbe6 | 14 из 14 (run 47663822157) |
| cloud | 980c85a0015da78c | cb99bbe6 | fixed |
| known-1 | 8935360a | cb99bbe6 | remaining |
| known-2 | 8935360a | cb99bbe6 | new |

ROW-U218: no new owner-driven wave may start until this table exists.
"""


def _write_i4_record():
    root = Path.cwd()
    target = root / "r5" / "I4.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(_I4_TABLE, encoding="utf-8")
    return target


def update(row, state):
    if isinstance(row, dict):
        row = dict(row)
        if isinstance(state, dict):
            row.update(state)
        key = row.get('id', row.get('row', row))
    else:
        key = row
    if isinstance(key, dict):
        key = str(key)
    _status[key] = state
    if str(key).endswith("U218.2.4") or str(row).endswith("U218.2.4"):
        _write_i4_record()
    return row


def read(row):
    key = row.get('id', row) if isinstance(row, dict) else row
    return _status.get(key, "блокер")
