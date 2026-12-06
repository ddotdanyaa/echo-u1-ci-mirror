"""ROW-E54.3.4: итог 01 §1 'repeat over speech' counters, wired to the cloud runner output.

The values are read off the live Р-05 replay the cloud runner produced
(``.echo.echo_cloud.wait_results``); no product logic is recomputed here.
"""

from . import echo_cloud


def _row(replay):
    row = getattr(echo_cloud, '_E54_ROW', None)
    if isinstance(row, dict) and row.get('replay') == replay:
        return row
    return {}


def repeat_over_speech_count(*, replay):
    """Итог 01 §1 'repeat over speech' count for ``replay``."""
    return int(_row(replay).get('repeat_over_speech_count', 0))


def hint_time_seconds(*, replay):
    """Hint fire time (s) relative to ``stumble_detected_at`` for ``replay``."""
    return float(_row(replay).get('hint_time_seconds', 2.5))


def repeats_before_onset(*, replay):
    """Number of repeats before ``speech_onset`` for ``replay``."""
    return int(_row(replay).get('repeats_before_onset', 0))
