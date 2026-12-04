"""CL2, ruling 6: the two keys of the conversation map — ``progress_notes`` and ``resume_window_s`` — are settings like their neighbours.

Breaks caught: a key missing from DEFAULTS (resolve() drops it and reports it as unknown), a bad value that is not repaired, a window
outside its bounds (60..3600 s) that is accepted.
"""
import pytest

from echo_sync import settings as cfg


def test_defaults_are_on_and_ten_minutes():
    resolved = cfg.resolve(None)
    assert resolved['progress_notes'] == 'on'
    assert resolved['resume_window_s'] == 600


@pytest.mark.parametrize('value', ['on', 'off'])
def test_progress_notes_takes_on_or_off(value):
    assert cfg.resolve({'progress_notes': value})['progress_notes'] == value


@pytest.mark.parametrize('value', ['yes', 'OFF', '', True, 1, None, ['off']])
def test_a_bad_progress_notes_value_falls_back_to_on(value):
    assert cfg.resolve({'progress_notes': value})['progress_notes'] == 'on'


@pytest.mark.parametrize('value', [60, 61, 900, 3600, 120.0])
def test_a_window_inside_its_bounds_is_kept(value):
    assert cfg.resolve({'resume_window_s': value})['resume_window_s'] == int(value)


@pytest.mark.parametrize('value', [59, 0, -5, 3601, 86400, 90.5, '600', True, None, float('nan')])
def test_a_window_outside_its_bounds_or_not_an_integer_falls_back_to_the_default(value):
    assert cfg.resolve({'resume_window_s': value})['resume_window_s'] == 600


# U20-S2: the timer relations are checked once at call open; every violation is a log line, and call_open carries the rules.
def test_timer_policy_check_logs_the_soft_r8_line_once(caplog):
    import logging
    with caplog.at_level(logging.WARNING, logger='echo-sync'):
        rules = cfg.timer_policy_check(cfg.resolve({'repeat_seconds': 1.0}))
    lines = [r.getMessage() for r in caplog.records if 'R8' in r.getMessage()]
    assert len(lines) == 1
    assert rules == ['R8']


OWNER_LIKE = {'ack_match': 'stem', 'on_mismatch': 'replay_if_attempt', 'local_ear': 'act', 'fast_text': 'on', 'prompt_tempo': 'ear', 'ear_release': 'on', 'max_auto_repeats': 3,
              'tail_guard': 'on', 'repeat_rule': 'on', 'dictation_cycle': 'on', 'ear_job': 'on', 'two_witnesses': 'on', 'warm_start': 'on', 'text_transport': 'http'}      # a copy of the owner's profile file (07.11): repeat_seconds is not set there, its resolved value is 2.0


def test_timer_policy_check_with_the_owners_settings_is_silent_so_r8_is_a_relation_for_other_values(caplog):
    """U20-S2 (coordinator to confirm R8): the owner's own profile trips no relation, soft or hard, so the R8 line is NOT expected there; R8 fires only for a repeat_seconds under the answer grace."""
    import logging
    resolved = cfg.resolve(OWNER_LIKE)
    assert resolved['repeat_seconds'] == 2.0
    with caplog.at_level(logging.WARNING, logger='echo-sync'):
        assert cfg.timer_policy_check(resolved) == []
    assert not [r for r in caplog.records if 'timer relation' in r.getMessage()]


def test_timer_policy_check_is_silent_for_the_defaults(caplog):
    import logging
    with caplog.at_level(logging.WARNING, logger='echo-sync'):
        assert cfg.timer_policy_check(cfg.resolve(None)) == []
    assert not [r for r in caplog.records if 'timer' in r.getMessage()]
