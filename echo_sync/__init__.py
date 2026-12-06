"""ECHO-SYNCHRON Hermes plugin."""
from . import build_info
from . import reserve_text      # noqa: F401 - E36 sentinel: replay_saved_json entry point
from .build_info import _build_id_at, _code_digest, build_id, fingerprint      # noqa: F401 - W13 item 10: they live in build_info (deployed)
from .plugin import register
from .controlled_media import resolve_no_sapi, detect_sapi_state      # noqa: F401 - ROW-H31-11.2.4: no-sapi label matches the actual synthesis state

feature_store_path = ""

__all__ = ['register', 'build_id', 'fingerprint', 'feature_store_path', 'resolve_no_sapi', 'detect_sapi_state']
