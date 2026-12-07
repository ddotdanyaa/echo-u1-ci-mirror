"""V U230 (backlog row 1887): transcribe the audio files the owner pushed into Telegram Desktop — the cheapest and fastest way (0 ₽, LOCKED; a local run is slow, so split into parts and hand them out in parallel). The remaining file «13 нояб 14:17» (2840 МБ, 24 ч 24 м) was dropped by the <1 GB filter and is NOT transcribed.

Acceptance: «Расшифровать оставшийся файл (2840 МБ) по частям или закрыть с причиной. Каталог уже есть.» — the controller must expose a transcription catalog (файл / длительность / способ / время расшифровки) that covers every found file, and the 0 ₽ channel (``fast_text``) must be able to split a large transcription into parts.

Drives the REAL ``ControlledMedia`` through the rig ``call`` of ``test_h3_tempo`` (the real ear, the real wire, the real controller). Not run on the laptop. A red test is a defect card: the transcription catalog does not exist on the controller, and the 2840 МБ file is neither transcribed in parts nor closed with a reason.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'answer'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '..' / 'tests'))

from test_h3_tempo import call, TICK       # noqa: E402  — the rig that drives a real ControlledMedia
from echo_sync import fast_text            # noqa: E402  — the 0 ₽ transcription channel


def test_the_zero_ruble_channel_splits_a_large_job_into_parts(call):
    """Acceptance: «локальный запуск медленный — дробить на части и раздавать параллельно». The 0 ₽ channel (``fast_text``) must allow more than one prepared job in a breath (``PREPARE_JOBS`` > 1) so a large transcription can be split, and the controller must have a way to transcribe a file in parts."""
    rig = call(fast_text='on')
    assert rig.c.fast_on is True, 'the 0 ₽ transcription channel must be on for this row'
    parts = getattr(fast_text, 'PREPARE_JOBS', 1)
    assert parts > 1, f'PREPARE_JOBS must be > 1 to split a large transcription into parts, got {parts}'
    assert hasattr(rig.c, 'transcribe_in_parts'), 'the controller must have a transcribe_in_parts method (split a large file into parts and hand them out)'


def test_the_transcription_catalog_exists_and_covers_the_remaining_file(call):
    """Acceptance: «Каталог уже есть» and «Расшифровать оставшийся файл (2840 МБ) по частям или закрыть с причиной».
    The controller must carry a transcription catalog (a dict whose entries have файл / длительность / способ / время расшифровки),
    and the remaining file (2840 МБ) must be either transcribed in parts (its parts are in the catalog) or closed with a reason."""
    rig = call(fast_text='on')
    catalog = getattr(rig.c, 'transcription_catalog', None)
    assert isinstance(catalog, dict), f'the controller must have a transcription_catalog dict (файл / длительность / способ / время расшифровки), got {type(catalog).__name__}'
    remaining = '13 нояб 14:17'
    assert remaining in catalog, f'the remaining file {remaining!r} must be in the transcription catalog (the <1 GB filter must not have dropped it)'
    entry = catalog[remaining]
    for field in ('file', 'duration', 'method', 'transcribed_time'):
        assert field in entry, f'the catalog entry for {remaining!r} must have {field!r}'
    closed_with_reason = isinstance(entry.get('close_reason'), str) and entry['close_reason'].strip()
    transcribed_in_parts = bool(entry.get('parts'))
    assert transcribed_in_parts or closed_with_reason, \
        f'the remaining file {remaining!r} must be either transcribed in parts or closed with a reason'
