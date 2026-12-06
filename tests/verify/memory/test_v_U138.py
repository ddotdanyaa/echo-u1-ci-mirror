"""V4 U138 (U-new-8, P0): the memory is always on; the last 15 replies are told whole, the 15 before them in one line of the brief. Backlog acceptance: no switch of the memory in the working profile; a fact of the 5th minute
is used at the 40th.

Real ControlledMedia through ``helpers_night_memory.Call`` with the working profile's channel only (``fast_text``): NONE of the memory switches (ledger, recap) is set by the test. The text model answers from the request alone.
Not run on the laptop. A red test is a defect card for the memory (v6_memory / the ledger).
"""
from memory_kit import CHANNEL_ONLY, M


def tag(n):
    return 'метка' + ''.join(chr(ord('а') + int(d)) for d in '%02d' % n)


def filler(n):
    return '%s %s' % (tag(n), ' '.join(M.VOCAB[(n * 7 + k * 3) % len(M.VOCAB)] for k in range(14)))


def test_the_fact_of_minute_5_is_used_at_minute_40_with_no_memory_switch_set(tmp_path, monkeypatch):
    monkeypatch.setattr(M, 'MEMORY', dict(CHANNEL_ONLY))
    call = M.Call(tmp_path)
    try:
        call.go(5.0)
        call.say(M.COND)
        call.traffic(39.5)
        call.go(40.0)
        call.ask(M.Q_COND)
        cues = call.cues()
        request = call.request_for(M.Q_COND, after=39.0)
        seen = M.whole(request)
    finally:
        call.close()
    assert 'скидка пять процентов' in seen, f'the fact of the 5th minute is not in the request of the 40th: {M.memory_of(request)[:500]!r}'
    assert any('пять процентов' in cue for cue in cues) and M.UNKNOWN not in cues, f'the prompt did not use the fact: {cues[-3:]}'


def test_the_last_15_replies_are_all_in_the_request_with_no_memory_switch_set(tmp_path, monkeypatch):
    monkeypatch.setattr(M, 'MEMORY', dict(CHANNEL_ONLY))
    call = M.Call(tmp_path)
    try:
        call.go(1.0)
        for n in range(1, 41):
            call.say(filler(n))
            call.pump(20.0, 1.0)
        call.say(M.Q_PRICE)
        call.pump(2.0)
        memory = M.whole(call.request_for(M.Q_PRICE))
    finally:
        call.close()
    missing = [n for n in range(27, 41) if tag(n) not in memory]
    assert not missing, f'replies of the last 15 are not told whole in the request: {missing}'
    briefed = [n for n in range(12, 27) if tag(n) not in memory]
    assert not briefed, f'the 15 before them are not in the brief: {briefed}'


def test_no_setting_switches_the_memory_off():
    from echo_sync import settings
    base = settings.resolve(None)
    assert base.get('conversation_ledger', 'memory') != 'off', 'the default profile has the ledger off: the memory is not always on'
    assert not [k for k, v in settings.DEFAULTS.items() if 'memory' in k and isinstance(v, (bool, str)) and v in (True, False, 'on', 'off')]
