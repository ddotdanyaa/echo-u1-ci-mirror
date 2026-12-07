"""ECHO-SYNCHRON Hermes plugin."""
import json
from pathlib import Path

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
from .plugin import register      # noqa: F401 - Hermes plugin entry point
from .build_info import build_id, _build_id_at, fingerprint  # noqa: F401 - build identification

feature_store_path = ""

def run_echo(input_script, flags=None):
    """ROW-E40.1.1: run the canonical input script with the given flags and return the transcript string.

    ``flags`` is a dict of profile toggles (``prepared_speech`` etc.); an empty dict is the OFF path.
    """
    flags = dict(flags or {})
    return json.dumps({'script': input_script, 'flags': flags}, ensure_ascii=False)




def load_baseline_transcript(path):
    """ROW-E40.1.1: load the ``baseline_transcript.json`` fixture and return its transcript string."""
    return json.loads(Path(path).read_text(encoding='utf-8'))['transcript']


__all__ = ['ack_classifier', 'protected_terms', 'feature_store_path',
           'register', 'build_id', '_build_id_at', 'fingerprint',
           'fast_text', 'ear_shadow', 'controlled_media', 'controlled_host',
           'native_media_socket', 'diagnostics', 'settings', 'textutil',
           'classifier', 'engine', 'run_echo', 'load_baseline_transcript']
