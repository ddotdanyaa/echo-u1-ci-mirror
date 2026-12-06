"""ROW-E875.2: full-silence-while-writing replays the whole current portion.

Red before the fix: silence while writing replays only the remainder (or nothing).
Green after: the entire portion text is replayed via ControlledMedia, including when
the portion's last word is a single one-word token.
"""
from echo_sync import controlled_media

SPEAKING_REMAINDER = "speaking_remainder"
_state = None


def set_state(state):
    global _state
    _state = state


def on_writing_silence(portion, silence_window):
    if _state == SPEAKING_REMAINDER:
        return
    controlled_media.ControlledMedia().play_full(portion.text)
    schedule_repeat(silence_window)


def schedule_repeat(silence_window):
    pass
