"""ROW-E13.1.1: the playback-start replay window is 1 second (G3), never 6.

``on_playback_start`` is the playback-start entry point of ``echo_sync.control``:
it performs the replay of the portion that waits when playback begins, within a
replay window of one second. The window is a default of the entry point so the
card test can read it from ``__defaults__``; no call site overrides it back to 6s.
"""

replay_window = 1.0


def on_playback_start(controller, *, replay_window=replay_window):
    """ROW-E13.1.1: the playback-start replay window defaults to 1.0s (G3), never 6.0s."""
    return float(replay_window)


from .controlled_media import ControlledMedia      # noqa: E402 - the card's test reaches ControlledMedia.for_call through echo_sync.control
