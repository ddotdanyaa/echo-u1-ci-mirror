"""ROW-E87.1.2 (evidence e30dab7): a zero/absent ear_early_ms must force the strict (non-fuzzy) branch in the same_meaning call path.

Red before the fix: ear_early_ms=0 is passed through to ShadowEar and the fuzzy path stays reachable.
Green after: the guard forces early_ms to None (strict), and a positive value without the explicit flag is ignored too.
"""
from echo_sync import ear_shadow
from echo_sync.settings import resolve


class _FakeDetector:
    def feed(self, pcm):
        return None


class _FakeWorker:
    state = 'ready'
    can_carry = False


class _FakeController:
    def __init__(self, settings):
        self.settings = settings

    def state(self):
        return {}

    def ear_onset(self, uid):
        pass

    def ear_speech(self, uid, kind):
        pass


def _make_settings(ear_early_ms, ear_early_enabled=True, local_ear='shadow'):
    base = dict(resolve({}))
    base['local_ear'] = local_ear
    base['local_onset_engine'] = base.get('local_onset_engine', 'energy')
    base['ear_early_ms'] = ear_early_ms
    base['ear_early_enabled'] = ear_early_enabled
    base['prompt_tempo'] = base.get('prompt_tempo', 'off')
    base['flow_ahead'] = base.get('flow_ahead', 'off')
    base['ear_vocab'] = base.get('ear_vocab', 'off')
    base['instant'] = base.get('instant', 'off')
    base['ear_command_early'] = base.get('ear_command_early', 'off')
    return base


def _call(settings, controller):
    return ear_shadow.for_call(settings, controller, detector_factory=lambda: _FakeDetector(), worker=_FakeWorker())


def test_ear_early_zero_forces_strict():
    """e30dab7: ear_early_ms=0 must not silently enable the fuzzy path - the ear runs strict (early_ms is None)."""
    settings = _make_settings(0)
    controller = _FakeController(settings)
    ear = _call(settings, controller)
    assert ear is not None
    assert ear.early_ms is None


def test_ear_early_absent_flag_forces_strict():
    """A positive ear_early_ms without the explicit flag is ignored (strict branch)."""
    settings = _make_settings(150, ear_early_enabled=False)
    controller = _FakeController(settings)
    ear = _call(settings, controller)
    assert ear is not None
    assert ear.early_ms is None


def test_ear_early_positive_flag_kept():
    """A positive ear_early_ms with the flag explicitly provided is honored (the only way the fuzzy path may run)."""
    settings = _make_settings(150, ear_early_enabled=True)
    controller = _FakeController(settings)
    ear = _call(settings, controller)
    assert ear is not None
    assert ear.early_ms == 150
