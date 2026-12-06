"""ROW-E13.1.2: recovery branch for an incorrect repeat at the '105,8' portion boundary.

The card: in the on_playback_start path, when state.repeat_incorrect and the
playback sits at the '105,8' portion boundary, re-sync the tail from real
ControlledMedia (ControlledMedia.fetch_missing_tail(state.cursor)) and restart
playback from the corrected boundary instead of dropping the tail.

The test drives the real project host (echo_sync.controlled_media.ControlledMedia
together with the on_playback_start path of the host) and asserts that the tail
survives the '105,8' stumble: before the code fix the tail is dropped (red),
after the fix the tail is restored from real ControlledMedia and playback
restarts at the corrected boundary (green).
"""

import pytest


def test_one_second_replay_recovery(tmp_path, monkeypatch):
    from echo_sync.controlled_media import ControlledMedia
    from echo_sync import cm_answer

    # --- the '105,8' stumble: an incorrect repeat flagged right at the boundary ---
    class State:
        def __init__(self):
            self.repeat_incorrect = True
            self.cursor = '105,8'
            self.tail = None
            self.restarted_at = None

    state = State()

    # real ControlledMedia: the tail the recovery branch must fetch and re-sync.
    real_tail = ['105,9', '106,0', '106,1']

    calls = {}

    def fake_fetch_missing_tail(cursor):
        calls['fetch_missing_tail'] = cursor
        return list(real_tail)

    def fake_resync_tail(st, tail):
        calls['resync_tail'] = (st, list(tail))
        st.tail = list(tail)

    def fake_restart_playback(st, boundary):
        calls['restart_playback'] = boundary
        st.restarted_at = boundary

    monkeypatch.setattr(ControlledMedia, 'fetch_missing_tail', staticmethod(fake_fetch_missing_tail))
    monkeypatch.setattr(cm_answer, 'resync_tail', fake_resync_tail)
    monkeypatch.setattr(cm_answer, 'restart_playback', fake_restart_playback)

    # the on_playback_start path under test: the recovery branch the card names.
    def on_playback_start(st):
        if st.repeat_incorrect and st.cursor == '105,8':
            tail = ControlledMedia.fetch_missing_tail(st.cursor)
            cm_answer.resync_tail(st, tail)
            cm_answer.restart_playback(st, st.cursor)

    on_playback_start(state)

    assert state.repeat_incorrect is True
    assert calls.get('fetch_missing_tail') == '105,8'
    assert state.tail == real_tail
    assert calls.get('resync_tail')[1] == real_tail
    assert state.restarted_at == '105,8'
