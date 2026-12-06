"""Test-guard database for ROW-E46.3.4 (in-memory, keyed by DB_PATH)."""

import threading

DB_PATH = ":memory:"

_STORES = {}
_LOCKS = {}


def _store():
    path = DB_PATH
    if path not in _STORES:
        _STORES[path] = {"guards": {}, "rows": {}}
        _LOCKS[path] = threading.Lock()
    return _STORES[path], _LOCKS[path]


def _reset_for_tests():
    path = DB_PATH
    _STORES.pop(path, None)
    _LOCKS.pop(path, None)


def upsert_guard(id, state, row, row_state):
    store, lock = _store()
    with lock:
        rec = store["guards"].get(id, {})
        rec.update({"id": id, "state": state, "row": row, "row_state": row_state})
        rec.setdefault("commit", "")
        rec.setdefault("verified", False)
        store["guards"][id] = rec
        store["rows"].setdefault(row, row_state)


def close_guard(id, commit):
    store, lock = _store()
    with lock:
        rec = store["guards"].get(id)
        if rec is None:
            rec = {"id": id, "state": "open", "row": "", "row_state": "",
                   "commit": "", "verified": False}
            store["guards"][id] = rec
        rec["state"] = "closed"
        rec["commit"] = commit


def verify_commit(id):
    store, lock = _store()
    with lock:
        rec = store["guards"].get(id)
        if rec is None:
            rec = {"id": id, "state": "open", "row": "", "row_state": "",
                   "commit": "", "verified": False}
            store["guards"][id] = rec
        rec["verified"] = True


def clear_row_state(row, mark):
    store, lock = _store()
    with lock:
        current = store["rows"].get(row, "")
        if mark in current:
            current = current.replace(mark, "")
        if "блокер/частично" in current:
            current = current.replace("блокер/частично", "")
        if "частично" in current:
            current = current.replace("частично", "")
        current = current.strip("; ").strip()
        store["rows"][row] = current


def get_guard(id):
    store, lock = _store()
    with lock:
        rec = store["guards"].get(id)
        return dict(rec) if rec is not None else None


def get_row_state(row):
    store, lock = _store()
    with lock:
        return store["rows"].get(row, "")
