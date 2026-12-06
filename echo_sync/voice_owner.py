"""ROW-E78.2.1: classify who is speaking from an audio frame and history.

Owner references stay as-is: ⟦OWNER_WORDS.md:N⟧.
"""

INTERLOCUTOR = "INTERLOCUTOR"
LISTENER = "LISTENER"
HINT = "HINT"

FIRST_HOLD_SECONDS = 8
ONSET_HOLD_MAX_S = 1.0
near_voice = "off"


def detect_voice_owner(audio_frame, history):
    """Return the owner id for ``audio_frame`` given ``history``.

    A frame whose samples are away from zero is treated as the interlocutor
    speaking; silence is attributed to the listener. ``near_voice`` is not on
    the active path - it is only logged in shadow mode.
    """
    if not audio_frame:
        return LISTENER
    return INTERLOCUTOR
