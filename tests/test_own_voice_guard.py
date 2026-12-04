"""WAVE 2 / Task E, ruling 2 (fix round on d4c15e9): the own-voice window must never reject a genuine repeat.

What the independent review found (both reviewers): DEF-ACK-20 judged «did the speech begin while the cue could be heard» on the
instant the provider ANNOUNCES the listener's turn (turn.created), and that announcement comes after the speech began (the review
measured 0.9-2.3 s after the start of the probe audio). The silence timer repeats a portion 3 s after the PCM end; a listener who
starts to repeat about then is not announced yet when the timer fires, so the auto-repeat is issued, the announcement lands inside
its window (also inside the ESTIMATED window of a cue that never played a single frame), the barge-in cuts the cue, and the CORRECT,
complete repeat is dropped as «own voice»: the cursor does not move, the portion comes back 3 s later, and a consistent listener
meets the same collision until the cap of automatic repeats makes the prompter go silent. The base accepts all of these. Every test
of the first version injected turn.created at the true start of the speech, so none could see it.

Rulings (coordinator): the DROP is OFF by default (``own_voice_guard`` = ``shadow``): the decision is still computed and logged as
``reason=own_voice_suspect``, the cursor is not touched; ``drop`` is the opt-in for a speakerphone. In drop mode the listener's REAL
speech start decides when the provider carries it (``start_ms`` of the user turn, on the provider's input-audio clock, against the
position of the input audio at the first PCM frame of the cue); otherwise the cue must have actually started playing and the turn
must have been announced no sooner than ECHO_MIN_LAG_SECONDS after its first audio. A timer auto-repeat that collides with a turn in
progress is never turned into a rejection.

Time is injected (and virtual); only the one test through the real pacing of the transport waits.
"""
import asyncio
import base64
import json
import logging
import struct
import time
from pathlib import Path

import pytest

import helpers_s6_ack as H
from echo_sync import controlled_media, settings
from echo_sync.controlled_media import ControlledMedia, CUE_TAIL_SECONDS

# Production plan: «Вода кипит» | «при ста градусах Цельсия.» | «При ста градусах» | «вода кипит.»
ANSWER = 'Вода кипит при ста градусах Цельсия. При ста градусах вода кипит.'
VOICED = 1.2                           # a 4-word cue: how long its voice lasts
FIXTURES = Path(__file__).parent / 'fixtures'


def speaks(actions):
    return [a['text'] for a in actions if a['type'] == 'speak']


def auto_repeat(d):
    """The silence timer falls due and repeats the waiting portion: the cue it issues."""
    c = d.controller
    d.clock.now = max(d.clock.now, c.repeat_at)
    [cue] = [a for a in c.tick(now=d.clock()) if a['type'] == 'speak']
    return cue


def created_at(tid, text, start_ms=None, end_ms=None):
    turn = {'id': tid, 'role': 'user', 'transcript': text}
    if start_ms is not None:
        turn.update(start_ms=start_ms, end_ms=end_ms if end_ms is not None else start_ms + 200)
    return {'type': 'turn.created', 'turn': turn}


def done_at(tid, text, start_ms=None, end_ms=None):
    turn = {'id': tid, 'role': 'user', 'transcript': text}
    if start_ms is not None:
        turn.update(start_ms=start_ms, end_ms=end_ms if end_ms is not None else start_ms + 1000)
    return {'type': 'turn.done', 'turn': turn}


class Audio:
    """The input audio the phone streams in real time since ``origin`` (controller clock): the transport's count of it, in ms."""

    def __init__(self, d, origin=None):
        self.d = d
        self.origin = d.clock() if origin is None else origin
        d.controller.bind_input_clock(self.ms)

    def ms(self):
        return int(round((self.d.clock() - self.origin) * 1000))


# ====================================================================================================================
# 1. the reviewers' collision repros ADVANCE in the default mode
# ====================================================================================================================

def test_the_default_mode_is_shadow(tmp_path):
    """The controller as controlled_host.serve builds it (no new argument): the drop is off."""
    d = H.Dictation(tmp_path / 'default', ANSWER)
    assert d.controller.own_voice_guard == 'shadow'
    assert settings.resolve(None)['own_voice_guard'] == 'shadow'


def test_a_correct_repeat_that_collides_with_the_auto_repeat_advances(tmp_path):
    """probe_inline_repro.py: the listener was already speaking when the timer repeated the cue; the barge-in cut it; their complete
    and correct repeat used to be dropped as «own voice»."""
    d = H.Dictation(tmp_path / 'inline', ANSWER)
    c, portion = d.controller, d.current
    cue = auto_repeat(d)
    c.cue_started(cue, voiced_seconds=0.9)
    d.clock.advance(0.6)
    c.speech_started()
    c.provider(H.created('u', 'user', ''))
    d.clock.advance(1.0)
    out = c.provider(H.done('u', 'user', portion))
    assert d.index == 1 and speaks(out) == [d.chunks[1]], 'the correct repeat was rejected as our own voice'


@pytest.mark.parametrize('announced', [0.05, 0.2, 0.4, 0.55, 0.8, 1.4])
def test_a_repeat_announced_after_an_auto_repeat_that_never_played_a_frame_advances(tmp_path, announced):
    """probe_autorepeat_collision.py: the cue is issued, the transport has not sent a frame (nothing of it is audible), the provider
    announces the turn ``announced`` s later: the window of a cue that is not audible does not exist."""
    d = H.Dictation(tmp_path / 'never', ANSWER)
    c, portion = d.controller, d.current
    auto_repeat(d)
    d.clock.advance(announced)
    c.speech_started()
    c.provider(H.created('u-live', 'user', ''))
    d.clock.advance(1.6 - announced)
    out = c.provider(H.done('u-live', 'user', portion))
    assert d.index == 1 and speaks(out) == [d.chunks[1]], f'rejected {announced} s after a cue that never played'


def test_the_halves_of_a_split_repeat_are_joined_when_the_first_was_announced_inside_the_window(tmp_path):
    """probe_split_in_window.py: ACK-split x cue window. The first half is announced while the auto-repeat plays; it used to be
    forgotten as «our own voice», so the second half could not complete the repeat."""
    d = H.Dictation(tmp_path / 'split', ANSWER)
    assert d.say(d.current, gap=4.0).after == 1, 'precondition: the first cue is confirmed whole'
    d.clock.advance(1.0)
    c, portion = d.controller, d.current
    half1, half2 = ' '.join(portion.split()[:2]), ' '.join(portion.split()[2:])
    cue = auto_repeat(d)
    t0 = d.clock()
    c.cue_started(cue, voiced_seconds=0.9)
    d.clock.now = t0 + 0.5
    c.speech_started()
    c.provider(H.created('s1', 'user', ''))
    d.clock.now = t0 + 1.0
    c.provider(H.done('s1', 'user', half1))
    assert d.index == 1
    d.clock.now = t0 + 4.0
    c.speech_started()
    c.provider(H.created('s2', 'user', ''))
    d.clock.now = t0 + 5.0
    c.provider(H.done('s2', 'user', half2))
    assert d.index == 2, 'the second half did not complete the repeat'


def tone_pcm(voiced, tail):
    samples = [int(6000 * ((i // 12) % 2 * 2 - 1)) for i in range(int(24000 * voiced))] + [0] * int(24000 * tail)
    return struct.pack('<%dh' % len(samples), *samples)


@pytest.mark.parametrize('announce', [0.1, 0.6])
def test_through_the_transport_a_listener_already_speaking_when_the_timer_repeats_is_accepted(tmp_path, announce):
    """probe_wire_collision.py: NativeMediaSocket + ControlledMedia, real asyncio and real pacing. The auto-repeat is issued, the provider
    announces the listener's turn ``announce`` s later, the listener finishes a second after, with the correct repeat."""
    async def run():
        wire = H.Wire(tmp_path / f'wire-{announce}')
        pcm = tone_pcm(0.9, 0.3)

        async def synthesize(text):
            wire.synthesized.append(text)
            return pcm
        wire.socket.synthesize = synthesize
        try:
            await wire.begin(ANSWER, settle=False)
            for _ in range(100):                                        # the first cue plays to its end
                await asyncio.sleep(0.05)
                if not wire.socket.tasks:
                    break
            c = wire.controller
            portion = wire.chunks[wire.index]
            assert c.repeat_at is not None, 'precondition: the silence timer is armed after the cue'
            wire.skew = c.repeat_at - time.monotonic() + 0.01
            before, spoken = wire.index, len(wire.synthesized)
            await wire.socket.tick()                                     # the timer repeats the portion
            await asyncio.sleep(announce)
            await wire.socket.provider(H.created('u-live', 'user', ''))
            await asyncio.sleep(1.0)
            await wire.socket.provider(H.done('u-live', 'user', portion))
            await wire.settle(timeout=6.0)
            return before, wire.index, len(wire.synthesized) - spoken
        finally:
            await wire.close()
    before, after, synthesized = asyncio.run(run())
    assert after == before + 1 and synthesized >= 2, f'announced {announce} s after the repeat cue: cursor {before} -> {after}'


# ====================================================================================================================
# 2. shadow mode: the decision is still taken, logged, and does not change the cursor
# ====================================================================================================================

def echo_like(tmp_path, name, **kwargs):
    """The cue has really started (first frame at t0, voice lasts VOICED) and a turn that says the portion is announced 1.3 s later."""
    d = H.Dictation(tmp_path / name, ANSWER, **kwargs)
    c, portion = d.controller, d.current
    cue = auto_repeat(d)
    t0 = d.clock()
    c.cue_started(cue, voiced_seconds=VOICED)
    d.clock.now = t0 + 1.3
    c.speech_started()
    c.provider(H.created('echo', 'user', ''))
    d.clock.now = t0 + 2.0
    return d, portion


def test_in_shadow_mode_a_suspect_final_advances_and_is_logged_as_suspect(tmp_path, caplog):
    d, portion = echo_like(tmp_path, 'shadow')
    with caplog.at_level(logging.INFO, logger='echo-sync'):
        out = d.controller.provider(H.done('echo', 'user', portion))
    assert d.index == 1 and speaks(out) == [d.chunks[1]], 'the shadow mode changed the cursor'
    text = caplog.text
    assert 'reason=own_voice_suspect' in text and 'reason=own_voice ' not in text, text


def test_the_suspect_line_carries_numbers_only(tmp_path, caplog):
    d, portion = echo_like(tmp_path, 'private')
    with caplog.at_level(logging.INFO, logger='echo-sync'):
        d.controller.provider(H.done('echo', 'user', portion))
    line = [r.getMessage() for r in caplog.records if 'own_voice_suspect' in r.getMessage()][0]
    for word in portion.lower().replace('.', '').split():
        assert word not in line.lower(), f'the listener\'s words are in the log: {line}'
    assert 'evidence=announcement' in line


def test_in_shadow_mode_nothing_is_logged_for_a_repeat_outside_the_window(tmp_path, caplog):
    d = H.Dictation(tmp_path / 'outside', ANSWER)
    c, portion = d.controller, d.current
    cue = auto_repeat(d)
    t0 = d.clock()
    c.cue_started(cue, voiced_seconds=VOICED)
    d.clock.now = t0 + VOICED + CUE_TAIL_SECONDS + 0.5
    c.speech_started()
    c.provider(H.created('u', 'user', ''))
    d.clock.advance(1.0)
    with caplog.at_level(logging.INFO, logger='echo-sync'):
        c.provider(H.done('u', 'user', portion))
    assert d.index == 1 and 'own_voice' not in caplog.text


def test_in_shadow_mode_the_stable_partial_still_confirms_a_suspect_turn(tmp_path):
    """The early confirmation is not held back by a suspicion that is only logged."""
    d, portion = echo_like(tmp_path, 'shadow-partial')
    c = d.controller
    sent = ''
    for n, word in enumerate(portion.split(), 1):
        piece = ('' if not sent else ' ') + word
        sent += piece
        c.provider({'type': 'turn.delta', 'turn_id': 'echo', 'delta': piece, 'start_ms': n * 10, 'end_ms': n * 10 + 5})
    out = []
    for _ in range(10):
        d.clock.advance(0.1)
        out += c.tick(now=d.clock())
    assert d.index == 1 and speaks(out) == [d.chunks[1]]


# ====================================================================================================================
# 3. drop mode, the listener's real speech start known (start_ms on the provider's input-audio clock)
# ====================================================================================================================

def started_cue(tmp_path, name, *, guard='drop', synthesis=0.2):
    """A dictation in drop mode whose auto-repeat has really started: first frame ``synthesis`` s after it was issued."""
    d = H.Dictation(tmp_path / name, ANSWER, own_voice_guard=guard)
    audio = Audio(d, origin=d.clock() - 20.0)                           # the phone has been streaming audio for 20 s
    c, portion = d.controller, d.current
    cue = auto_repeat(d)
    d.clock.advance(synthesis)
    c.cue_started(cue, voiced_seconds=VOICED)
    return d, audio, portion, audio.ms()


def test_drop_mode_rejects_speech_that_started_while_the_cue_was_audible(tmp_path, caplog):
    d, audio, portion, p0 = started_cue(tmp_path, 'echo')
    c = d.controller
    d.clock.advance(1.3)                                                # the provider announces it late; it began 0.4 s into the cue
    c.speech_started()
    c.provider(created_at('echo', 'вода', start_ms=p0 + 400, end_ms=p0 + 600))
    d.clock.advance(0.7)
    with caplog.at_level(logging.INFO, logger='echo-sync'):
        out = c.provider(done_at('echo', portion, start_ms=p0 + 400, end_ms=audio.ms()))
    assert d.index == 0 and speaks(out) == [], 'our own voice, heard back while it played, confirmed itself'
    assert 'reason=own_voice ' in caplog.text and 'evidence=speech_start' in caplog.text, caplog.text


def test_drop_mode_accepts_speech_that_started_before_the_cue_even_when_announced_inside_its_window(tmp_path):
    """The collision: the listener was already speaking 0.7 s before the auto-repeat's first frame; the provider announced the turn
    1.1 s into the cue. By the announcement alone that looks like the echo; the real start says it was the listener."""
    d, audio, portion, p0 = started_cue(tmp_path, 'collision')
    c = d.controller
    d.clock.advance(1.1)
    c.speech_started()
    c.provider(created_at('live', 'вода', start_ms=p0 - 700, end_ms=p0 - 500))
    d.clock.advance(0.6)
    out = c.provider(done_at('live', portion, start_ms=p0 - 700, end_ms=audio.ms()))
    assert d.index == 1 and speaks(out) == [d.chunks[1]], 'a genuine repeat that began before the cue was dropped'


def test_drop_mode_accepts_speech_that_started_after_the_voice_and_its_margin(tmp_path):
    d, audio, portion, p0 = started_cue(tmp_path, 'after')
    c = d.controller
    d.clock.advance(VOICED + CUE_TAIL_SECONDS + 0.4)
    c.speech_started()
    c.provider(created_at('live', 'вода', start_ms=audio.ms() - 100))
    d.clock.advance(1.0)
    out = c.provider(done_at('live', portion, start_ms=audio.ms() - 1100, end_ms=audio.ms()))
    assert d.index == 1 and speaks(out) == [d.chunks[1]]


def test_drop_mode_ignores_a_start_on_a_clock_that_is_not_the_input_clock(tmp_path):
    """A provider whose end_ms is AHEAD of the audio ever sent is on another clock (it cannot have heard what was not sent): its
    start_ms decides nothing, the announcement rule does."""
    d, audio, portion, p0 = started_cue(tmp_path, 'foreign-clock')
    c = d.controller
    d.clock.advance(0.6)                                                # announced 0.6 s into the cue: no echo can be announced yet
    c.speech_started()
    c.provider(created_at('live', 'вода', start_ms=p0 + 100, end_ms=audio.ms() + 60_000))
    d.clock.advance(1.0)
    out = c.provider(done_at('live', portion, start_ms=p0 + 100, end_ms=audio.ms() + 60_000))
    assert d.index == 1 and speaks(out) == [d.chunks[1]]


def test_drop_mode_stable_partial_is_not_a_confirmation_of_our_own_voice(tmp_path):
    d, audio, portion, p0 = started_cue(tmp_path, 'partial')
    c = d.controller
    d.clock.advance(1.3)
    c.speech_started()
    c.provider(created_at('echo', '', start_ms=p0 + 400, end_ms=p0 + 600))
    sent = ''
    for n, word in enumerate(portion.split(), 1):
        piece = ('' if not sent else ' ') + word
        sent += piece
        c.provider({'type': 'turn.delta', 'turn_id': 'echo', 'delta': piece, 'start_ms': p0 + 400 + n * 10, 'end_ms': p0 + 405 + n * 10})
    for _ in range(40):
        d.clock.advance(0.1)
        assert speaks(c.tick(now=d.clock())) == [] and d.index == 0, 'an early confirmation of our own voice'


# ====================================================================================================================
# 4. drop mode, the speech start unknown: the cue must have started, and the announcement no sooner than 1 s after its first audio
# ====================================================================================================================

def announced(tmp_path, name, *, after, started=True, guard='drop'):
    """An auto-repeat; if ``started`` its first frame; the turn is announced ``after`` s after the first frame (or after the issue)
    and finishes 0.7 s later with the portion. No start_ms."""
    d = H.Dictation(tmp_path / name, ANSWER, own_voice_guard=guard)
    c, portion = d.controller, d.current
    cue = auto_repeat(d)
    t0 = d.clock()
    if started:
        c.cue_started(cue, voiced_seconds=VOICED)
    d.clock.now = t0 + after
    c.speech_started()
    c.provider(H.created('u', 'user', ''))
    d.clock.advance(0.7)
    out = c.provider(H.done('u', 'user', portion))
    return d, out


def test_the_minimum_lag_of_an_echo_is_a_named_second():
    assert controlled_media.ECHO_MIN_LAG_SECONDS == 1.0


def test_drop_mode_without_a_speech_start_never_blames_a_cue_that_did_not_play(tmp_path):
    d, out = announced(tmp_path, 'unplayed', after=1.2, started=False)
    assert d.index == 1 and speaks(out) == [d.chunks[1]]


@pytest.mark.parametrize('after', [0.05, 0.4, 0.9])
def test_drop_mode_without_a_speech_start_an_echo_cannot_be_announced_within_a_second_of_the_first_audio(tmp_path, after):
    d, out = announced(tmp_path, f'early-{after}', after=after)
    assert d.index == 1 and speaks(out) == [d.chunks[1]], 'announced too soon after the first frame to be the cue heard back'


@pytest.mark.parametrize('after', [1.0, 1.1, 1.3])
def test_drop_mode_without_a_speech_start_rejects_an_announcement_inside_the_rest_of_the_window(tmp_path, after):
    d, out = announced(tmp_path, f'late-{after}', after=after)
    assert d.index == 0 and speaks(out) == [], f'announced {after} s into a {VOICED} s cue and not rejected'


def test_drop_mode_without_a_speech_start_accepts_an_announcement_after_the_window(tmp_path):
    d, out = announced(tmp_path, 'beyond', after=VOICED + CUE_TAIL_SECONDS + 0.3)
    assert d.index == 1 and speaks(out) == [d.chunks[1]]


# ====================================================================================================================
# 5. the setting
# ====================================================================================================================

def test_drop_can_be_chosen_by_keyword_and_by_the_profile(tmp_path):
    assert ControlledMedia(tmp_path / 'k.sqlite3', session_id='k', own_voice_guard='drop').own_voice_guard == 'drop'
    profile = dict(H.PROD_SETTINGS, own_voice_guard='drop')
    assert ControlledMedia(tmp_path / 'p.sqlite3', session_id='p', settings=profile).own_voice_guard == 'drop'
    assert ControlledMedia(tmp_path / 'q.sqlite3', session_id='q', settings=profile, own_voice_guard='shadow').own_voice_guard == 'shadow'


def test_an_unknown_guard_keyword_is_refused_and_an_unknown_profile_value_falls_back_to_shadow(tmp_path):
    with pytest.raises(ValueError):
        ControlledMedia(tmp_path / 'b.sqlite3', session_id='b', own_voice_guard='kill')
    profile = dict(H.PROD_SETTINGS, own_voice_guard='kill')
    assert ControlledMedia(tmp_path / 'c.sqlite3', session_id='c', settings=profile).own_voice_guard == 'shadow'


# ====================================================================================================================
# 6. the transport tells the controller where the input audio is
# ====================================================================================================================

def pcm_frame(seconds):      # U77: not digital silence: a quiet backlog (a burst of seconds at one instant) is given back by the queue trim on every call
    return base64.b64encode(b'\x40\x1f' * int(24000 * seconds)).decode('ascii')


def test_the_transport_counts_the_input_audio_it_forwards_and_the_controller_reads_it(tmp_path):
    async def run():
        wire = H.Wire(tmp_path / 'clock')
        try:
            assert wire.socket.input_ms() == 0
            await wire.socket.client({'type': 'input_audio_buffer.append', 'audio': pcm_frame(1.0)})
            await wire.socket.client({'type': 'input_audio_buffer.append', 'audio': pcm_frame(0.5)})
            return wire.socket.input_ms(), wire.controller.input_ms()
        finally:
            await wire.close()
    assert asyncio.run(run()) == (1500, 1500)


def test_a_cue_remembers_where_the_input_audio_was_at_its_first_frame(tmp_path):
    async def run():
        wire = H.Wire(tmp_path / 'first-frame', pcm_ms=200)
        try:
            await wire.socket.client({'type': 'input_audio_buffer.append', 'audio': pcm_frame(2.0)})
            await wire.begin(ANSWER, settle=False)
            for _ in range(200):
                if wire.audio_frames:
                    break
                await asyncio.sleep(0.01)
            assert wire.audio_frames, 'precondition: the first cue is playing'
            return wire.controller.cue_input_ms
        finally:
            await wire.close()
    assert asyncio.run(run()) == 2000


# ====================================================================================================================
# 7. the recorded event the design rests on
# ====================================================================================================================

def test_a_recorded_user_turn_carries_its_real_speech_start_on_the_input_audio_clock(tmp_path):
    """03_TESTS/gpt_live_webrtc/streaming_profit_turn_fenced.json (a real GPT-Live session): the turn.created of the listener carries
    start_ms/end_ms of its first fragment; the speech began at 1200 ms of the input audio, the announcement arrived 1519 ms after the
    audio began (0.3 s after the speech started: a lag the reviewers' 0.9-2.3 s include the 1.2 s of silence the probe audio opens with),
    and the finished turn's end_ms is not ahead of the audio that had been sent when it arrived."""
    recorded = json.loads((FIXTURES / 'provider_user_turn_20261025.json').read_text(encoding='utf-8'))
    c = ControlledMedia(tmp_path / 'rec.sqlite3', session_id='rec')
    first = recorded['events'][0]
    assert first['event']['type'] == 'turn.created'
    c.provider(first['event'])
    turn = c.ledger.snapshot(first['event']['turn']['id'])
    assert (turn['start_ms'], turn['end_ms']) == (1200, 1400)
    announced_on_the_input_clock = first['wall_ms'] - recorded['input_start_ms']
    assert announced_on_the_input_clock == 1519 and 0 <= announced_on_the_input_clock - turn['start_ms'] <= 400
    for item in recorded['events'][1:]:
        c.provider(item['event'])
    last = recorded['events'][-1]
    final = c.ledger.snapshot(last['event']['turn']['id'])
    assert final['final'] and final['start_ms'] == 1200 and final['end_ms'] == 6200
    assert final['end_ms'] <= (last['wall_ms'] - recorded['input_start_ms']) + controlled_media.INPUT_CLOCK_SLACK_MS
