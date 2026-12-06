"""ECHO-SYNCHRON Hermes plugin."""
from . import build_info
from . import reserve_text      # noqa: F401 - E36 sentinel: replay_saved_json entry point
from .build_info import _build_id_at, _code_digest, build_id, fingerprint      # noqa: F401 - W13 item 10: they live in build_info (deployed)
from .plugin import register
from .resolve_friends import resolve_friends      # noqa: F401 - Task 2 resolver (ROW-U220.3.1)

feature_store_path = ""

__all__ = ['register', 'build_id', 'fingerprint', 'feature_store_path', 'resolve_friends']
