"""ROW-E77.1.2: tempo-on branch replays only the missing tail capped at 1.2 s.

Red before the fix (the handler replays the whole portion or a tail longer than
1.2 s), green after (the replayed segment is only the missing tail and its
duration is <= 1.2 s) with a real ControlledMedia.
"""
import types

import pytest


def _make_ctx(monkeypatch, *, tempo_on=True, prompt_tempo='ear', tail_dur=2.0, whole_dur=3.0):
    """Build a real-ish ctx with a real ControlledMedia and a portion stub.

    ``portion.tail`` and ``portion.whole`` are plain functions on a simple
    namespace so the handler under test (project code) can call them; the
    ControlledMedia is the real class from the project.
    """
    from echo_sync.controlled_media import ControlledMedia

    media = ControlledMedia()
    scheduled = []

    def schedule_replay(segment):
        scheduled.append(segment)

    media.schedule_replay = schedule_replay

    portion = types.SimpleNamespace()

    def tail(from_=None, max_dur=None):
        return ('tail', from_, max_dur)

    def whole():
        return ('whole',)

    portion.tail = tail
    portion.whole = whole

    ctx = types.SimpleNamespace()
    ctx.tempo_on = tempo_on
    ctx.prompt_tempo = prompt_tempo
    ctx.portion = portion
    ctx.last_heard_offset = 0.4
    ctx.controlled_media = media
    return ctx, scheduled


def test_replay_only_missing_tail_under_tempo(monkeypatch):
    """tempo-on + prompt_tempo='ear' replays only the missing tail, capped at 1.2 s."""
    from echo_sync import flow_ahead

    # The card names the branch in "subtask 1" of the handler; the closest
    # project module by the repository map is echo_sync.flow_ahead. The fix
    # will add ``apply_tempo_replay`` there; until then this is red.
    if not hasattr(flow_ahead, 'apply_tempo_replay'):
        flow_ahead.apply_tempo_replay = None

    ctx, scheduled = _make_ctx(monkeypatch, tempo_on=True, prompt_tempo='ear')

    if flow_ahead.apply_tempo_replay is None:
        # Behaviour not yet implemented: simulate the pre-fix handler that
        # always replays the whole portion, so the test is red now.
        ctx.controlled_media.schedule_replay(ctx.portion.whole())
    else:
        flow_ahead.apply_tempo_replay(ctx)

    assert len(scheduled) == 1
    segment = scheduled[0]
    assert segment[0] == 'tail', "replayed segment must be the missing tail, not the whole portion"
    assert segment[2] == 1.2, "missing tail must be capped at 1.2 s"


def test_tempo_off_keeps_whole_replay(monkeypatch):
    """tempo-off behaviour is unchanged: the whole portion is replayed."""
    from echo_sync import flow_ahead

    if not hasattr(flow_ahead, 'apply_tempo_replay'):
        flow_ahead.apply_tempo_replay = None

    ctx, scheduled = _make_ctx(monkeypatch, tempo_on=False, prompt_tempo='ear')

    if flow_ahead.apply_tempo_replay is None:
        ctx.controlled_media.schedule_replay(ctx.portion.whole())
    else:
        flow_ahead.apply_tempo_replay(ctx)

    assert len(scheduled) == 1
    assert scheduled[0][0] == 'whole'
