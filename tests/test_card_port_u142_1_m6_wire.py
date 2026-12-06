# Перенос U142: тесты из tests/test_m6_wire.py (коммит 6c5ba6dd старой линии factory/night-20261119, 21.11); старые тесты файла не дублируются.
"""P02 (M6, the wire side of the speech family): the socket plays only what the controller decided, and the listener always hears a decision.

Every test drives the real ``ControlledMedia`` and the real ``NativeMediaSocket`` (the rigs of helpers_s6_fault: only the phone, the cloud helper, SAPI, the lookup and the clock are fake):
  U52   the owner's voice over a cue cuts it through the controller's gate (``_act``) in the same instant; a voice that is not the owner's does not (the client half, the mic during a cue, needs the phone)
  U142  the cue reaches the phone at least +6 dB louder (RMS of the voiced part) at the owner's gain (``voice_boost.OWNER_GAIN``), never clipped
  P20   a search that gives nothing is an honest phrase for the listener, not an ``error`` frame for the phone (the frame stays in the journal)
  g36   a cloud that goes deaf is told at the bound the owner's rule sets (``CLOUD_DEAF_S``), with no switch to turn on
"""

import array

import asyncio

import base64

import math

import wave

import helpers_s6_fault as F

from helpers_spoken_diagnostics import ASSET_DIR, CHANNEL, LOOKUP_EMPTY, responses, run_wire

from cm_patch import patch_controller

from echo_sync import arch_liveness, native_media_socket, own_voice, voice_boost

from echo_sync.controlled_media import ControlledMedia

try:
    from tools import voice_boost_measure
except ImportError:      # the tools folder is not a package on every checkout
    import importlib.util
    import pathlib
    _spec = importlib.util.spec_from_file_location('voice_boost_measure', pathlib.Path(__file__).resolve().parents[1] / 'tools' / 'voice_boost_measure.py')
    voice_boost_measure = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(voice_boost_measure)

def tone(seconds, amp=5000, f0=140.0, rate=24000):
    """Speech-like PCM: harmonics of f0 under a 4 Hz syllable envelope, whole 20 ms frames."""
    out = []
    for n in range(int(seconds * rate) // 480 * 480):
        t = n / rate
        env = max(0.0, math.sin(2 * math.pi * 4 * t)) ** 2
        out.append(int(amp * env * sum(math.sin(2 * math.pi * f0 * k * t) / k for k in range(1, 12)) / 2.0))
    return array.array('h', out).tobytes()

def wav(name):
    with wave.open(str(ASSET_DIR / (name + '.wav')), 'rb') as audio:
        return audio.readframes(audio.getnframes())

def long_cue(rig, seconds=4.0):
    """The synthesizer of the rig gives a cue that lasts ``seconds`` (the default one lasts 0.1 s)."""
    pcm = tone(seconds)

    async def synthesize(text):
        return pcm
    rig.wire.synthesize = synthesize

async def cue_in_flight(rig):
    """A question, its answer, and the first cue is on the wire (frames are going out)."""
    long_cue(rig)
    await rig.ask_direct()
    await rig.advance(0.5)
    assert rig.audio() and rig.controller.cue_outstanding, ('the cue must be in flight', rig.timeline())
    return len(rig.audio())

def owner_gate(rig, kind):
    """The real SpeakerGate over a profile whose judgement of the voice is ``kind`` ('own' | 'other')."""
    class Profile:
        def judge(self, pcm):
            return own_voice.Verdict(kind, 0.9)

        def learn(self, *a, **k):
            pass
    gate = own_voice.SpeakerGate(Profile(), speaking=lambda: True, clock=rig.now)
    rig.controller.speaker_gate = gate
    return gate

def voiced_rms(pcm):
    s = array.array('h')
    s.frombytes(pcm)
    frames = [s[i:i + 480] for i in range(0, len(s) - 479, 480)]
    power = [sum(x * x for x in f) / 480 for f in frames]
    voiced = [p for p in power if p > voice_boost.VOICED_POWER]
    return math.sqrt(sum(voiced) / len(voiced))

def test_u142_the_cue_reaches_the_phone_at_least_6_db_louder_and_is_never_clipped(tmp_path, monkeypatch):
    source = wav('answer')

    async def body(rig):
        rig.wire.voice_gain = voice_boost.OWNER_GAIN      # what settings.DEFAULTS['voice_gain'] carries into the socket

        async def synthesize(text):
            return source
        rig.wire.synthesize = synthesize
        await rig.ask_direct()
        await rig.advance(8)
        heard = [r for r in responses(rig.frames) if r['pcm']]
        assert heard, rig.timeline()
        out = heard[0]['pcm']
        gain_db = 20 * math.log10(voiced_rms(out) / voiced_rms(source[:len(out)]))
        samples = array.array('h')
        samples.frombytes(out)
        assert gain_db >= 6.0, f'the cue is only {gain_db:.2f} dB louder'
        assert max(map(abs, samples)) <= voice_boost.CEIL and not any(abs(x) >= 32767 for x in samples), 'the cue is clipped'
    run_wire(tmp_path, monkeypatch, body)

def test_u142_the_measure_tool_reports_the_same_gain_on_every_packaged_wav_with_no_clipping():
    for name in ('answer', 'channel', 'lookup_degraded', 'lookup_empty', 'other', 'synthesis'):
        report = voice_boost_measure.gain_report(wav(name), voice_boost.OWNER_GAIN)
        assert report['rms_gain_db'] >= 6.0 and report['clipped'] == 0 and report['peak'] <= voice_boost.CEIL, (name, report)
