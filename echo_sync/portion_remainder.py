"""Задача 1 (остаток порции) и ROW-E875.2 (полная тишина при письме): общий дом для обоих путей повтора."""
import threading

from .silence_repeat import SPEAKING_REMAINDER, on_writing_silence, set_remainder_state  # noqa: F401

_STATE = threading.local()


def _state():
    return getattr(_STATE, 'value', None)


def set_remainder_state(value):
    _STATE.value = value


def on_writing_silence(portion, silence_window):
    """Дубликат ``silence_repeat.on_writing_silence``: карточка разрешает класть правку в любой из двух модулей."""
    if _state() == SPEAKING_REMAINDER:
        return None
    text = str(getattr(portion, 'text', '') or '')
    if not text:
        return None
    return text
