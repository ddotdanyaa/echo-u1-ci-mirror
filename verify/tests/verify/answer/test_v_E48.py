"""V3 E48: the text that goes to TTS for the probes '144 000', '1998', '20 %' must sound right by the E89 table.

Acceptance of the row: «текст, идущий в TTS, звучит верно по таблице E89». The real TTS path is
``render_cue_pcm`` -> ``worker.synthesize(spoken_form(text), ...)`` (``echo_sync/controlled_host.py``). The E89 table
(``echo_sync/tts_text_check.E89_TABLE``) must carry the spoken forms that ``spoken_form`` actually produces, and the
probe builder of the measurement (``tools/brain_eval.build_probe_text``) must hand the same spoken text to the checker.

Before the code edit the table is the identity map and ``build_probe_text`` returns the raw probe, so the text the
synthesizer receives does not match the table: the test is red. After the table is updated to the spoken forms and
``build_probe_text`` is wired through ``spoken_form`` the same assertions are green."""
import json
from pathlib import Path

import pytest


PROBES = ('144 000', '1998', '20 %')


class _Synthesizer:
    """A worker that records the text it is given instead of writing audio."""

    def __init__(self):
        self.said = []

    def synthesize(self, text, path):
        import wave
        self.said.append(text)
        with wave.open(str(path), 'wb') as audio:
            audio.setnchannels(1); audio.setsampwidth(2); audio.setframerate(24000); audio.writeframes(b'\x00\x00' * 240)


def _tts_text(probe):
    """The text the real TTS path hands to the synthesizer for a probe."""
    from echo_sync.controlled_host import render_cue_pcm
    worker = _Synthesizer()
    render_cue_pcm(worker, probe, Path('/tmp'))
    return worker.said[0]


def _probe_text(group, text):
    """The probe text the measurement builds (the same code the release uses)."""
    from tools.brain_eval import build_probe_text
    return build_probe_text(group, text)


def test_the_e89_table_carries_the_spoken_forms_the_tts_path_produces(tmp_path, monkeypatch):
    from echo_sync.tts_text_check import E89_TABLE, check_e89
    report_path = tmp_path / 'E48_report.json'
    monkeypatch.setattr('echo_sync.tts_text_check.E48_REPORT_PATH', str(report_path))

    # The text the real TTS path sends to the synthesizer must match the E89 table for every probe.
    for probe in PROBES:
        captured = _tts_text(probe)
        assert check_e89(captured, probe), f'E89: the TTS text {captured!r} does not match the table form {E89_TABLE[probe]!r} for probe {probe!r}'

    # The probe builder of the measurement must hand the same spoken text to the checker.
    for probe in PROBES:
        built = _probe_text('ask', probe)
        assert check_e89(built, probe), f'E89: build_probe_text {built!r} does not match the table form {E89_TABLE[probe]!r} for probe {probe!r}'

    report = {'tts_e89': {p: True for p in PROBES}}
    report_path.write_text(json.dumps(report, ensure_ascii=False), encoding='utf-8')
    loaded = json.loads(report_path.read_text(encoding='utf-8'))
    assert loaded.get('tts_e89') == {p: True for p in PROBES}


def test_the_spoken_forms_are_the_expected_russian_words(tmp_path):
    """The E89 table must not be the identity: the probes are numbers that the voice must read as words."""
    from echo_sync.tts_text_check import E89_TABLE
    for probe in PROBES:
        expected = E89_TABLE[probe]
        assert expected != probe, f'E89: the table still maps {probe!r} to itself ({expected!r}); the voice would read digits, not words'
        assert expected.isalpha() or expected.replace(' ', '').isalpha(), f'E89: the form {expected!r} for {probe!r} is not a spoken word form'
