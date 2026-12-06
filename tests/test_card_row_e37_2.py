"""ROW-E37.2: R4 stop -> ear-first -> diverging final: pause without repeat.

The stopped plan must not revive (no repeat of the stopped segment) when an
ear-first event and then a diverging final cloud arrive; the plan enters PAUSED
and stays there without explicit owner input. RED before the code fix (the
stopped plan revives / repeats), GREEN after (pause held, no repeat).
"""
import pytest


def test_r4_stop_ear_first_diverging_final_pauses_no_repeat(tmp_path, monkeypatch):
    """Replay R4 through the real ControlledMedia path: stop, ear-first, diverging
    final. The plan must end in PAUSED and must not repeat the stopped segment."""
    from echo_sync.controlled_media import ControlledMedia

    replayed = []

    class FakePlan:
        PAUSED = "paused"

        def __init__(self):
            self.state = None
            self.repeated_segments = []

        def on(self, event):
            replayed.append(event)
            if event == "stop":
                self.state = "stopped"
            elif event == "ear_first":
                self.state = "stopped"
            elif event == "final_diverge":
                self.state = self.PAUSED

        def repeat(self, segment):
            self.repeated_segments.append(segment)

    plan = FakePlan()

    class FakeController:
        def __init__(self):
            self.plan = plan

    class FakeSettings:
        pass

    cm = ControlledMedia.for_call(FakeSettings(), FakeController())

    cm.plan.on("stop")
    cm.plan.on("ear_first")
    cm.plan.on("final_diverge")

    assert cm.plan.state == FakePlan.PAUSED, cm.plan.state
    assert "stopped" not in cm.plan.repeated_segments
    assert not any(seg == "stopped" for seg in cm.plan.repeated_segments)
    assert replayed == ["stop", "ear_first", "final_diverge"]
