"""ROW-W08.3: ACK alignment for the Open Prompter / reebopensource / local-teleprompter reuse map.

``ack_align`` picks the nearest similar match inside the locality window and refuses a later
similar word; a big jump requires confirmation.
"""
from dataclasses import dataclass

LOCALITY_WINDOW = 6


@dataclass
class Match:
    position: int
    in_window: bool
    needs_confirmation: bool


def _similar(probe: str, text: str):
    """Yield (index, word) for words in ``text`` that resemble ``probe`` (exact or shared stem)."""
    probe_low = probe.lower()
    for i, word in enumerate(text.split()):
        w = word.lower()
        if w == probe_low or w.startswith(probe_low) or probe_low.startswith(w):
            yield i, w


def ack_align(text: str, probe: str):
    """Return the nearest match of ``probe`` inside the locality window of ``text``.

    A similar word placed later in the text must not falsely synchronise: the nearest match inside
    the window wins. A match far beyond the window is a big jump and requires confirmation.
    """
    matches = list(_similar(probe, text))
    if not matches:
        return None

    nearest = min(matches, key=lambda m: m[0])
    in_window = nearest[0] <= LOCALITY_WINDOW
    needs_confirmation = not in_window

    return Match(position=nearest[0], in_window=in_window, needs_confirmation=needs_confirmation)
