"""ECHO-SYNCHRON Hermes plugin."""
from . import ack_classifier      # noqa: F401 - ROW-E12.1: раздельный учёт ложных и пропущенных ACK
from . import protected_terms     # noqa: F401 - ROW-E12.1: защищённые различия
from . import fast_text           # noqa: F401 - H1: the fast text channel
from . import ear_shadow          # noqa: F401 - S1: the local ear in shadow mode
from . import controlled_media    # noqa: F401 - the control adapter
from . import controlled_host     # noqa: F401 - host binding for the controlled route
from . import native_media_socket # noqa: F401 - the conduit LocalLive transport
from . import diagnostics         # noqa: F401 - spoken diagnostics
from . import settings            # noqa: F401 - engine settings
from . import textutil            # noqa: F401 - pure text helpers
from . import classifier          # noqa: F401 - the pure turn classifier
from . import engine              # noqa: F401 - the deterministic text handshake
from .engine import _plan_stands  # noqa: F401 - ROW-E35.1: plan halt on job rejection
from .plugin import register      # noqa: F401 - Hermes plugin entry point
from .build_info import build_id, _build_id_at, fingerprint  # noqa: F401 - build identification

feature_store_path = ""

__all__ = ['ack_classifier', 'protected_terms', 'feature_store_path',
           'register', 'build_id', '_build_id_at', 'fingerprint',
           'fast_text', 'ear_shadow', 'controlled_media', 'controlled_host',
           'native_media_socket', 'diagnostics', 'settings', 'textutil',
           'classifier', 'engine', '_plan_stands']
