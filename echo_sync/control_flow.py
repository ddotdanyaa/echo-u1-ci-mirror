"""control_flow: prepared-speech plan selection (H6 п.10, commit 8d86939)."""
import re

OPENING_WORDS = ('начинаем', 'начинай', 'старт', 'поехали')


def read_prepared_speech_flag(settings=None):
    """Read the prepared_speech flag from config; default OFF."""
    if settings is not None and hasattr(settings, 'get'):
        return settings.get('prepared_speech', 'off')
    return 'off'


def detect_opening_words(text):
    """Return True when ``text`` starts with an opening word."""
    if not text:
        return False
    first = text.strip().lower().split()[0] if text.strip() else ''
    return first in OPENING_WORDS


def plan_for(text, settings=None):
    """Choose the plan for a user turn.

    No-mode branch (ROW-E40.2.1): when no prepared-speech mode is set and the
    flag is read from config (default OFF), detect opening words and set
    plan='material'. The OFF branch logic is unchanged.
    """
    flag = read_prepared_speech_flag(settings)
    mode = getattr(settings, 'prepared_speech_mode', None) if settings is not None else None
    if mode is None and flag == 'off':
        if detect_opening_words(text):
            return 'material'
    return None
