"""ECHO-SYNCHRON Hermes plugin."""
from . import ack_classifier      # noqa: F401 - ROW-E12.1: раздельный учёт ложных и пропущенных ACK
from . import protected_terms     # noqa: F401 - ROW-E12.1: защищённые различия
from .plugin import register      # noqa: F401 - Hermes plugin entry point
from .build_info import build_id, _build_id_at, fingerprint  # noqa: F401 - build identification

feature_store_path = ""

__all__ = ['ack_classifier', 'protected_terms', 'feature_store_path',
           'register', 'build_id', '_build_id_at', 'fingerprint']
