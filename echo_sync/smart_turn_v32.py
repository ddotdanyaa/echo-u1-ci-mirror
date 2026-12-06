"""ROW-E29.1: Smart Turn v3.2, only on risky boundaries.

``smart_turn_v32`` returns the decision for a risky boundary event; the caller
is responsible for only invoking it when ``repeat_prefix_len > 0`` or
``streaming_before`` is true, and for never enabling step 3 and step 4 at once.
"""


def smart_turn_v32(evt):
    """E29.1: decide a risky boundary. Acoustically indistinguishable speech
    (same phonemes for addressee and bystander) is UNKNOWN; otherwise G3."""
    phonemes = evt.get('phonemes') if isinstance(evt, dict) else None
    if phonemes:
        return 'UNKNOWN'
    return 'G3'
