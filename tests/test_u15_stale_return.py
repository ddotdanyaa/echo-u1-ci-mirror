"""U15-S10: ``stale_return_guard``: an older answer does not come back by itself over a newer question; only an explicit «продолжай» brings it back. Quantities, no phrase list."""
import logging

import helpers_s6_state as S
from echo_sync import settings as cfg
from test_h3_tempo import call      # noqa: F401 - the fixture
from test_h5_live import LIVE, plan
from test_h6 import INERTIA, NOTICE, remark


def _scene(call, mode):
    rig = call(**LIVE)
    rig.c.stale_return_guard = mode
    plan(rig, asked=INERTIA, answer=NOTICE)
    rig.pump(1.0)
    remark(rig, 'u1', 1)
    rig.pump(2.0)
    return rig


def test_settings():
    assert cfg.resolve(None)['stale_return_guard'] == 'shadow'
    assert cfg.resolve({'stale_return_guard': 'bogus'})['stale_return_guard'] == 'shadow'
    assert cfg.resolve({'stale_return_guard': 'on'})['stale_return_guard'] == 'on'


def test_on_the_older_answer_does_not_come_back_by_itself(call, caplog):
    caplog.set_level(logging.INFO)
    rig = _scene(call, 'on')
    rig.pump(5.0)
    assert rig.said() == [NOTICE], 'A said once, B declined, silence: A stays in the history'
    assert 'stale_return_guard mode=on' in caplog.text


def test_on_an_explicit_resume_brings_it_back(call):
    rig = _scene(call, 'on')
    rig.pump(3.0)
    assert rig.said() == [NOTICE]
    said_before = len(rig.said())
    rig.w.feed(S.turn_created('u2', 'user', ''))
    rig.w.feed(S.turn_done('u2', 'user', 'Продолжай'))
    rig.pump(3.0)
    assert len(rig.said()) > said_before and rig.said()[-1] == NOTICE


def test_shadow_goes_on_as_before_and_tells(call, caplog):
    caplog.set_level(logging.INFO)
    rig = _scene(call, 'shadow')
    assert rig.said()[:2] == [NOTICE, NOTICE]
    assert 'stale_return_guard mode=shadow' in caplog.text and 'would=block' in caplog.text


def test_off_is_silent_in_the_log(call, caplog):
    caplog.set_level(logging.INFO)
    rig = _scene(call, 'off')
    assert rig.said()[:2] == [NOTICE, NOTICE] and 'stale_return_guard' not in caplog.text
