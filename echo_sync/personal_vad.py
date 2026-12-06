"""ROW-E28.1: Personal VAD in shadow.

The shadow score is logged for every intervention event and never overwrites
the addressee decision (``PVAD_ADDRESSEE`` is False by construction).
"""

PVAD_ADDRESSEE = False


def shadow_score(evt):
    """E28.1 shadow: a score for the event, never handed the addressee decision."""
    text = evt.get('text', '') if isinstance(evt, dict) else str(evt)
    return 0.0 if not text.strip() else 1.0
