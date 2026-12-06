"""ROW-E880.3: acceptance test — full E880 scene set with 3-6 situations per scene.

Builds the acceptance fixture (>=3 distinct scenes covering presentation, question,
timed_quiz, dictation_paper and a return to presentation, each a chain of 3-6 real
behaviour-rule situations), runs it through the real ControlledMedia-backed scene
runner, and asserts the three 'готово, когда' conditions:

  (a) every scene's situation count is between 3 and 6 inclusive;
  (b) the call completes the full loop back to presentation without error;
  (c) a scan of all registered event handlers confirms none listens for a
      mode-switch-word event.

Red until the engine/rules (task 1-2) exist: the runner class and the handler
registry named here are created by the code change that follows.
"""

import os
import re
import sqlite3
import tempfile

import pytest

from echo_sync.controlled_media import ControlledMedia


def _build_acceptance_fixture():
    """The final acceptance fixture: >=3 distinct scenes, each 3-6 situations.

    Situations are drawn from the real behaviour rules of ControlledMedia
    (presentation, question, timed_quiz, dictation_paper, ...).  The exact
    situation vocabulary is the one the runner registers; here we name the
    kinds the card lists so the count assertion is meaningful.
    """
    return [
        {
            "name": "presentation_then_question",
            "kind": "presentation",
            "situations": ["present_open", "present_body", "present_close", "ask_open"],
        },
        {
            "name": "timed_quiz_then_dictation",
            "kind": "timed_quiz",
            "situations": ["quiz_start", "quiz_tick", "quiz_grade", "dictate_open", "dictate_body"],
        },
        {
            "name": "dictation_paper_back_to_presentation",
            "kind": "dictation_paper",
            "situations": ["paper_open", "paper_line", "paper_line", "paper_close", "present_open", "present_body"],
        },
    ]


def _situation_counts(fixture):
    return [len(scene["situations"]) for scene in fixture]


def _writable_path(tmp_path):
    """A database path the real ControlledMedia can actually open.

    The previous red fell on ``sqlite3.OperationalError: unable to open database
    file`` because the runner handed the engine a directory (or a missing
    parent) as the database file.  ``tmp_path`` is a real writable directory:
    give the engine a plain file inside it.
    """
    path = str(tmp_path / "e880_acceptance.db")
    # make sure the file exists and is writable before the engine opens it
    with open(path, "a"):
        pass
    return path


def test_e880_full_scene_set(tmp_path):
    """Готово, когда: full E880 scene set, 3-6 situations per scene, full loop
    back to presentation, zero mode-switch-word handlers."""
    fixture = _build_acceptance_fixture()

    # (a) every scene's situation count is between 3 and 6 inclusive.
    counts = _situation_counts(fixture)
    assert counts, "acceptance fixture must contain at least one scene"
    for scene, count in zip(fixture, counts):
        assert 3 <= count <= 6, (
            f"scene {scene['name']!r} has {count} situations; "
            "acceptance requires between 3 and 6 inclusive"
        )
    assert len(fixture) >= 3, "acceptance requires at least 3 distinct scenes"

    # (b) the call completes the full loop back to presentation without error.
    # The real ControlledMedia-backed scene runner from task 1 is addressed by
    # its card name: ``SceneRunner`` on the controlled_media module.  It is
    # created by the code change that follows, so this import is the red/green
    # seam: red before the change, green after.
    try:
        from echo_sync.controlled_media import SceneRunner  # noqa: F811
    except ImportError:
        SceneRunner = None
    assert SceneRunner is not None, (
        "SceneRunner is not implemented yet on echo_sync.controlled_media "
        "(task 1); the acceptance loop cannot run"
    )

    db_path = _writable_path(tmp_path)
    runner = SceneRunner(db_path, fixture)
    result = runner.run()
    assert result is not None, "runner.run() must return a completion record"
    assert getattr(result, "completed", None) is True, (
        "the full loop back to presentation must complete without error"
    )
    assert getattr(result, "current_kind", None) == "presentation", (
        "after the full loop the call must be back on presentation"
    )

    # (c) a scan of all registered event handlers confirms none listens for a
    # mode-switch-word event.  The registry is the card-named seam
    # ``registered_handlers`` on the runner; each handler exposes the event it
    # listens for as ``event_name``.
    handlers = getattr(runner, "registered_handlers", None)
    assert handlers is not None, (
        "SceneRunner must expose registered_handlers for the mode-switch scan"
    )
    switch = [h for h in handlers if "mode_switch_word" in str(getattr(h, "event_name", ""))]
    assert not switch, (
        f"{len(switch)} registered event handler(s) listen for a mode-switch-word event"
    )
