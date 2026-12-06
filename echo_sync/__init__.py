"""ECHO-SYNCHRON Hermes plugin."""
from . import build_info
from . import reserve_text      # noqa: F401 - E36 sentinel: replay_saved_json entry point
from .build_info import _build_id_at, _code_digest, build_id, fingerprint      # noqa: F401 - W13 item 10: they live in build_info (deployed)
from .plugin import register
from .run_query import run_query                                              # noqa: F401 - ROW-U24.3

feature_store_path = ""

__all__ = ['register', 'build_id', 'fingerprint', 'feature_store_path', 'run_query']
