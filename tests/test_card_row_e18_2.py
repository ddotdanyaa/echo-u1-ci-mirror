"""ROW-E18.2: persist partial dialogue progress and enforce rule revises H2 (decision P-10).

The scene state manager must keep partial task/scene completion when the user
dives into a sub-dialogue (clarification or objection) and returns to the main
plan. The test drives the real project host/state manager and asserts that the
progress recorded before the sub-dialogue survives the round trip.
"""
import pytest


def test_partial_progress_retention(tmp_path, monkeypatch):
    """Scene state and partial progress are preserved across sub-dialogues (P-10)."""
    from echo_sync import row_status

    if not hasattr(row_status, 'update'):
        pytest.fail("row_status.update is not available in the project code")

    row = {
        'id': 'e18_2_scene',
        'kind': 'main_plan',
        'progress': {'step': 3, 'done': ['a', 'b']},
        'state': 'in_progress',
    }
    state = {'phase': 'main', 'sub': None}

    before = row_status.update(row, state)

    # user enters a clarification sub-dialogue: rule revises H2 keeps the row
    state['sub'] = 'clarification'
    row_status.update(row, state)

    # user returns to the main plan
    state['sub'] = None
    after = row_status.update(row, state)

    assert after is not None
    assert after.get('progress') == {'step': 3, 'done': ['a', 'b']}
    assert after.get('state') == 'in_progress'
