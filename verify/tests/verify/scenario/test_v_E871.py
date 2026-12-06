"""V4 E871: the replay stand (tools/replay/stand.py) builds the controller WITH ``settings=controller_settings(profile)``, so ``ear_job`` is alive in a replay; and
with it alive a statement of the cloud (no question in its turn) still opens nothing before the cloud's final (decision of the coordinator: the rule of
tests/test_c22_speed.py::test_a_statement_of_the_cloud_opens_nothing is right, the product is made to keep it). Real ControlledMedia of the stand."""
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
_TESTS = os.path.join(_ROOT, 'tests')
for _p in (_ROOT, _TESTS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from tools.replay import first_clock as F       # noqa: E402
from tools.replay import speed as G             # noqa: E402
from tools.replay import stand as A             # noqa: E402

EAR_JOB = {**F.candidate(), 'ear_job': 'on'}


def test_the_stand_controller_gets_the_settings_of_the_profile():
    stand = A.Stand(1, profile=dict(EAR_JOB), length=5.0)
    try:
        controller = stand.w.controller
        assert (controller.settings or {}).get('ear_job') == 'on', f'E871: the stand built the controller without settings=controller_settings(...): {sorted((controller.settings or {}))[:8]}'
        assert controller.ear_job, 'E871: ear_job is dead in the replay'
    finally:
        stand.close()


def test_a_statement_of_the_cloud_opens_nothing_with_the_ear_job_alive():
    said = lambda q: A.Q(q.family, q.params, q.text.rstrip('?') + '.')
    row = G.scene(0, family='verb', profile={**EAR_JOB, 'cloud_form': 'on'}, question=said, **G.PHONE)
    assert (row['cue'] is None or row['cue'] >= row['final']), f'E871: a statement of the cloud opened a cue before its final: {row}'
