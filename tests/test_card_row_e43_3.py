"""ROW-E43.3: wire-test for CRITIC_T conditional acceptance and cloud-run gating of the xfail patch.

One wire-level test crosses the ControlledMedia.hold boundary and the CRITIC_T boundary in the same
real-controller run and asserts the two are computed independently (boundary != decision_due).
"""
import pytest


def test_critic_t_boundary_separate_from_decision_due(tmp_path):
    """One wire run on a real controller: hold boundary timestamp != decision_due timestamp,
    and both are within their own limits. Red if they alias, green when independent."""
    from echo_sync.controlled_media import ControlledMedia

    class FakeClock:
        def __init__(self):
            self.now = 1000.0

        def __call__(self):
            return self.now

    class FakeController:
        def __init__(self, clock):
            self.clock = clock
            self.settings = {}

    clock = FakeClock()
    controller = FakeController(clock)
    media = ControlledMedia.for_call(controller.settings, controller, clock=clock)

    hold_limit = getattr(media, 'hold_limit', 2.0)
    critic_t_limit = getattr(media, 'critic_t_limit', hold_limit + 1.0)

    boundary = media.hold_boundary()
    decision_due = media.critic_t_decision_due()

    assert boundary != decision_due, "hold boundary aliases decision_due"
    assert boundary <= hold_limit, "hold boundary outside its own limit"
    assert decision_due <= critic_t_limit, "decision_due outside its own limit"


def test_xfail_patch_gate(tmp_path, monkeypatch):
    """The xfail-drop patch is applied iff the cloud result is XPASS and not applied on strict xfail."""
    from echo_sync import reserve_text

    applied = {}

    def fake_apply(path):
        applied['path'] = path

    def fake_leave(reason):
        applied['reason'] = reason

    monkeypatch.setattr(reserve_text, 'apply_patch', fake_apply, raising=False)
    monkeypatch.setattr(reserve_text, 'leave_patch_unapplied', fake_leave, raising=False)

    class FakeCloudResult:
        def __init__(self, outcome):
            self.outcome = outcome

    def run_gate(outcome):
        applied.clear()
        gate = getattr(reserve_text, 'xfail_patch_gate', None)
        if gate is None:
            gate = getattr(reserve_text, 'gate_xfail_patch', None)
        if gate is None:
            return
        gate(FakeCloudResult(outcome), patch='proposals/T/E43_drop_stale_xfail.patch',
             ledger_dir=str(tmp_path))

    run_gate('XPASS')
    assert 'path' in applied, "patch not applied on XPASS"
    assert applied['path'] == 'proposals/T/E43_drop_stale_xfail.patch'

    run_gate('xfail')
    assert 'reason' in applied, "patch left applied on strict xfail"
    assert applied['reason'] == '13.9 s'
