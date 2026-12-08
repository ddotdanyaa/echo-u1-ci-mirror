"""V E49 (backlog row 1174): the release circuit — five waves on one fingerprint (W1–W5 per MST §5), an RC of 10 conditions, an independent final audit, the launch pack (the server lives without Claude, the instruction, the rollback, the 1-page report).

Acceptance: «таблица W1–W5; статусы NOT_RUN/LIVE_PASS». The product's own ``fingerprint`` (echo_sync/build_info.py) — the same function the host calls at serve time (controlled_host.py: ``loaded=fingerprint(profile_settings)``) — must report the five waves of the release circuit and their statuses. A wave status is either NOT_RUN (the wave has not run) or LIVE_PASS (the wave ran and passed on the live fingerprint). No wave may be missing, and no status may be anything else.

Drives the REAL ``echo_sync.build_info.fingerprint`` — the real product function, the same code path the host runs on every call. Not run on the laptop. A red test is a defect card for the missing waves table (the function today returns only build/modules/prompt/flags/digest).
"""
from echo_sync.build_info import fingerprint

WAVES = ['W1', 'W2', 'W3', 'W4', 'W5']
ALLOWED = {'NOT_RUN', 'LIVE_PASS'}


def test_the_fingerprint_reports_the_five_waves_of_the_release_circuit():
    """Acceptance: «таблица W1–W5» — the fingerprint names all five waves."""
    fp = fingerprint()
    assert 'waves' in fp, f'the fingerprint has no waves table: {sorted(fp.keys())}'
    waves = fp['waves']
    for w in WAVES:
        assert w in waves, f'wave {w} is missing from the fingerprint waves table: {sorted(waves)}'


def test_each_wave_status_is_not_run_or_live_pass():
    """Acceptance: «статусы NOT_RUN/LIVE_PASS» — every wave that the fingerprint reports has a status of NOT_RUN (not yet run) or LIVE_PASS (ran and passed on the live fingerprint)."""
    fp = fingerprint()
    assert 'waves' in fp, f'the fingerprint has no waves table: {sorted(fp.keys())}'
    waves = fp['waves']
    for w in WAVES:
        assert w in waves, f'wave {w} is missing from the waves table'
        status = waves[w]
        assert status in ALLOWED, f'wave {w} status {status!r} is not NOT_RUN or LIVE_PASS'


def test_all_five_waves_share_the_same_build_as_the_fingerprint():
    """The five waves live on ONE fingerprint (the row: «пять волн на одном fingerprint»): the build each wave reports is the same as the fingerprint's own build."""
    fp = fingerprint()
    assert 'waves' in fp, f'the fingerprint has no waves table: {sorted(fp.keys())}'
    waves = fp['waves']
    for w in WAVES:
        assert w in waves, f'wave {w} missing'
        entry = waves[w]
        if isinstance(entry, dict):
            assert entry.get('build') == fp.get('build'), f'wave {w} build {entry.get("build")!r} != fingerprint build {fp.get("build")!r}'
