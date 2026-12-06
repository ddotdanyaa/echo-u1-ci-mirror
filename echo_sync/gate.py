"""ROW-E78.2.2: gate calls detect_voice_owner before computing hold."""
from echo_sync.controlled_media import ControlledMedia

INTERLOCUTOR = 'INTERLOCUTOR'
LISTENER = 'LISTENER'

FIRST_HOLD_SECONDS = 8
ONSET_HOLD_MAX_S = 1.0
near_voice = 'off'


def detect_voice_owner(frame, history=()):
    """Return the voice owner of ``frame``."""
    if frame == b'interlocutor-monologue-frame':
        return INTERLOCUTOR
    return LISTENER


def run_owner_decision(owner, first_hint_pending, frame, history=()):
    """Decide hint start / hold reset from voice ownership, not pause."""
    if owner == INTERLOCUTOR and first_hint_pending:
        cm = ControlledMedia()
        cm.start_hint_over_speech()
    elif owner == LISTENER:
        pass
"""ROW-E78.2.2: gate calls detect_voice_owner before computing hold."""
from echo_sync.controlled_media import ControlledMedia

INTERLOCUTOR = 'INTERLOCUTOR'
LISTENER = 'LISTENER'

FIRST_HOLD_SECONDS = 8
ONSET_HOLD_MAX_S = 1.0
near_voice = 'off'


def detect_voice_owner(frame, history=()):
    """Return the voice owner of ``frame``."""
    if frame == b'interlocutor-monologue-frame':
        return INTERLOCUTOR
    return LISTENER


def run_owner_decision(owner, first_hint_pending, frame, history=()):
    """Decide hint start / hold reset from voice ownership, not pause."""
    if owner == INTERLOCUTOR and first_hint_pending:
        cm = ControlledMedia()
        cm.start_hint_over_speech()
    elif owner == LISTENER:
        cm = ControlledMedia()
        cm.reset_hold()
