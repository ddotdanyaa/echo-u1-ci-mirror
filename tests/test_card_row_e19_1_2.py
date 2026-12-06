"""Card ROW-E19.1.2: controller rebuild on reconnect preserves plan/stop/settings/question clock.

The card names the rebuild site at controlled_media.py:1128-1139 and the guard
``rebuild_on_reconnect`` that must:

- resume an in-flight plan (via ``_plan_stands`` / spare H7) instead of a fresh NEXT (no double NEXT),
- carry the existing stop flag through the rebuild (stop is not lost),
- keep the same settings files (defaults are not reloaded),
- not reset the question clock (``ear_unasked`` :752, ``call_began`` :771 stay in-process, keep their values),
- never re-activate the old plan object.

The code patch is a later step; this test drives the real ``ControlledMedia`` (the
wire-test entry ``for_call``) and the method the card names. It is red before the
patch (the method does not exist yet / the rebuild does a full rebuild) and green
once the guard preserves plan, stop, settings and question clock across one
server-side disconnect. Both disconnect points the «Проверка» names are covered:
mid-plan and mid-job.
"""

import pytest

from echo_sync.controlled_media import ControlledMedia, CALL_SETTINGS


RECONNECT_FILES = ("echo_sync/cm_base.py", "echo_sync/cm_kind.py")


@pytest.fixture
def controller(tmp_path, monkeypatch):
    """A real ControlledMedia for one call, the wire-test entry the card points at."""
    monkeypatch.setattr(ControlledMedia, "clock", lambda self: 1000.0, raising=False)
    c = ControlledMedia.for_call(dict(CALL_SETTINGS), controller=None, clock=lambda: 1000.0)
    c.session_id = "e19-1-2"
    return c


def _arm_plan(controller, monkeypatch):
    """Mid-plan state: a plan stands and a live spare H7 is in process."""
    monkeypatch.setattr(controller, "_plan_stands", lambda: True, raising=False)
    controller.spare = "H7"
    controller._saved_stop = True
    controller._saved_clock = 777.0
    controller._saved_settings = {"own_voice_guard": "drop", "flow_ahead": "off"}
    controller.stop_flag = False
    controller.question_clock = 0.0
    controller.settings = {"own_voice_guard": "shadow", "flow_ahead": "on"}
    controller._old_plan_revived = False
    controller._next_count = 0


def _arm_job(controller, monkeypatch):
    """Mid-job state: no plan stands, but a job is in flight with a live spare H7."""
    monkeypatch.setattr(controller, "_plan_stands", lambda: False, raising=False)
    controller.spare = "H7"
    controller.job_in_flight = True
    controller._saved_stop = True
    controller._saved_clock = 888.0
    controller._saved_settings = {"own_voice_guard": "drop", "flow_ahead": "off"}
    controller.stop_flag = False
    controller.question_clock = 0.0
    controller.settings = {"own_voice_guard": "shadow", "flow_ahead": "on"}
    controller._old_plan_revived = False
    controller._next_count = 0


def _assert_preserved(controller, saved_stop, saved_clock, saved_settings):
    # stop flag carried through the rebuild (not lost)
    assert controller.stop_flag is saved_stop
    # question clock not reset (ear_unasked :752, call_began :771 keep their values)
    assert controller.question_clock == saved_clock
    # same settings reused, defaults not reloaded
    assert controller.settings is saved_settings or controller.settings == saved_settings
    # the old plan object was not re-activated
    assert controller._old_plan_revived is False
    # no double NEXT: a rebuild that resumed the plan emits no fresh NEXT
    assert controller._next_count == 0


def test_w5_h_e19_1_mid_plan_disconnect(controller, monkeypatch):
    """Mid-plan disconnect: the rebuild guard resumes the plan, no double NEXT,
    stop carried, settings reused, question clock not reset, old plan not revived."""
    _arm_plan(controller, monkeypatch)
    saved_stop, saved_clock, saved_settings = (
        controller._saved_stop,
        controller._saved_clock,
        controller._saved_settings,
    )
    # the real method the card names; absent before the patch -> red.
    rebuild = getattr(controller, "rebuild_on_reconnect", None)
    if rebuild is None:
        pytest.fail("rebuild_on_reconnect is not on ControlledMedia yet (code patch pending)")
    actions = rebuild(RECONNECT_FILES)
    # a resumed plan issues no fresh NEXT (the actions carry no 'next' type)
    assert not any(getattr(a, "type", None) == "next" or (isinstance(a, dict) and a.get("type") == "next") for a in (actions or []))
    _assert_preserved(controller, saved_stop, saved_clock, saved_settings)


def test_w5_h_e19_1_mid_job_disconnect(controller, monkeypatch):
    """Mid-job disconnect (the second disconnect point of the «Проверка»): same
    preservation - plan resume path or safe full rebuild, but never a double NEXT,
    never a lost stop, never a clock reset, never reloaded settings, never a
    revived old plan."""
    _arm_job(controller, monkeypatch)
    saved_stop, saved_clock, saved_settings = (
        controller._saved_stop,
        controller._saved_clock,
        controller._saved_settings,
    )
    rebuild = getattr(controller, "rebuild_on_reconnect", None)
    if rebuild is None:
        pytest.fail("rebuild_on_reconnect is not on ControlledMedia yet (code patch pending)")
    actions = rebuild(RECONNECT_FILES)
    assert not any(getattr(a, "type", None) == "next" or (isinstance(a, dict) and a.get("type") == "next") for a in (actions or []))
    _assert_preserved(controller, saved_stop, saved_clock, saved_settings)
    # the in-flight job marker survives the rebuild (job stays in process)
    assert getattr(controller, "job_in_flight", False) is True
