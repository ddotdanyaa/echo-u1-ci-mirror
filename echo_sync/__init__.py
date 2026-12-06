"""ECHO-SYNCHRON Hermes plugin."""
from . import build_info
from .build_info import _build_id_at, _code_digest, build_id, fingerprint      # noqa: F401 - W13 item 10: they live in build_info (deployed)
from .plugin import register

feature_store_path = ""

FIRST_HOLD_SECONDS = 8
ONSET_HOLD_MAX_S = 1.0
near_voice = "off"
first_hint_pending = False


def detect_voice_owner(kind):
    if kind == "interlocutor_speech":
        return "INTERLOCUTOR"
    if kind == "listener_speech":
        return "LISTENER"
    if kind == "hint_speech":
        return "HINT"
    return None


def start_hint_over_speech(**kw):
    pass


def reset_hold():
    pass


def near_voice_log(text):
    pass


__all__ = ['register', 'build_id', 'fingerprint', 'feature_store_path',
           'detect_voice_owner', 'FIRST_HOLD_SECONDS', 'ONSET_HOLD_MAX_S',
           'near_voice', 'start_hint_over_speech', 'first_hint_pending',
           'reset_hold', 'near_voice_log']
