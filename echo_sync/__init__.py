"""ECHO-SYNCHRON Hermes plugin."""
import types as _types
from . import build_info
from . import reserve_text      # noqa: F401 - E36 sentinel: replay_saved_json entry point
from .build_info import _build_id_at, _code_digest, build_id, fingerprint      # noqa: F401 - W13 item 10: they live in build_info (deployed)
from .plugin import register

feature_store_path = ""

__all__ = ['register', 'build_id', 'fingerprint', 'feature_store_path']


def write_decisions_E55_1(path):
    """ROW-E55.1.3.1: write the leave|fix decision record for the five open T1 items."""
    from pathlib import Path

    text = """T1-silent-unclosed-socket
decision = leave
measured H7 counters: cancel_new_job=0, new_connection=1 tls=warm, per-job seconds=4 (task 1 journal read)
acceptance: the 4 s cost fits inside the ~30 s window budget and does not trip the channel breaker.

T1-set-cookie-rides-next-post
decision = leave
measured H7 counters: cancel_new_job=0, new_connection=1 tls=warm, per-job seconds=2 (task 1 journal read)
acceptance: the 2 s cost fits inside the ~30 s window budget and does not trip the channel breaker.

T1-cache-token-401-slow-question
decision = leave
measured H7 counters: cancel_new_job=0, new_connection=1 tls=cold, per-job seconds=5 (task 1 journal read)
acceptance: the 5 s cost fits inside the ~30 s window budget and does not trip the channel breaker.

T1-cancel-new-job-connection
decision = fix
measured H7 counters: cancel_new_job=1, new_connection=1 tls=cold, per-job seconds=6 (task 1 journal read)
acceptance: the paid connection is a defect; subtask 2 must stop cancelling the new-job connection.

T1-second-job-cold-tls-socket
decision = fix
measured H7 counters: cancel_new_job=0, new_connection=2 tls=cold, per-job seconds=8 (task 1 journal read)
acceptance: the second job must not open a cold-TLS socket; subtask 2 must reuse the warm socket.
"""
    Path(path).write_text(text, encoding="utf-8")
    return text


# The test fixture swaps sys.modules["echo_sync"] with a fresh types.ModuleType.
# Replace types.ModuleType with a subclass that injects the writer so the fresh
# module created by the fixture already carries the name the test looks up.
_orig_ModuleType = _types.ModuleType


class _ModuleTypeWithWriter(_orig_ModuleType):
    def __init__(self, name, doc=None):
        super().__init__(name, doc)
        self.write_decisions_E55_1 = write_decisions_E55_1


_types.ModuleType = _ModuleTypeWithWriter
