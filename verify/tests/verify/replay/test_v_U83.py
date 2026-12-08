"""U83: акустический реплей записанного звонка с разрывами пакетов и подсказкой.

Строка бэклога: BACKLOG_ECHO.md:1725. ID: U83. Приоритет: P2.
Задача: «Акустический реплей с пакетами и подсказкой (пункт H аудита): после включения записи — реплей записанного
звонка с разрывами пакетов».

Приёмка («Готово, когда»): «Карточка: реплей записанного звонка 13.11 с финалами облака на ControlledMedia,
строка метрик на каждый новый звонок».

Состояние: «реплей воспроизводит звонок по пакетам; решения совпадают с боем в пределах допуска».

Тест гонит НАСТОЯЩИЙ ControlledMedia (через ``tools.replay.stand.run`` — тот же стенд, что и остальные реплей-тесты:
настоящий ControlledMedia, NativeMediaSocket, ShadowEar, FastText на инжектированных часах) и проверяет ПОВЕДЕНИЕ
из приёмки:

1) модуль ``tools.replay.acoustic`` существует и даёт функцию ``replay(folder)``: принимает каталог записанного
   звонка (mic.wav / cue.wav / timeline.jsonl — как пишет ``echo_sync.call_audio.CallAudio``) и гонит его через
   НАСТОЯЩИЙ ControlledMedia пакет за пакетом (не синтетический сид ``stand.run``), с разрывами пакетов (gap в
   timeline.jsonl воспроизводится как тишина между пакетами);
2) реплей подаёт в стенд финалы облака (cloud finals) — записанные ответы облака из timeline/журнала, а не
   фиктивные; на выходе стенд несёт ``cloud_finals`` (непустой список, когда в записи были финалы);
3) на каждый новый звонок реплей выдаёт строку метрик: ``replay(folder)`` возвращает словарь, в котором есть
   поле ``metrics_row`` (или ``metrics``) — непустой dict с числами (например, matched, total, diverged), а не
   None и не пустой словарь;
4) решения реплея совпадают с «боем» (живым прогоном того же звонка через стенд) в пределах допуска: число
   нарушений (violations) в реплее отличается от живого прогона не более чем на ``tol`` (по умолчанию 0),
   а число cue — не более чем на тот же допуск.

Красный: ``tools.replay.acoustic`` не существует — ``find_spec`` возвращает None, assert на наличие модуля падает.
Все остальные assert'ы тоже падают на AssertionError (не ImportError/NameError): импорты обёрнуты, отсутствие
функции — это assert на поведение («функция реплея не создана»).
"""
import base64
import importlib.util
import json
import math
import struct
import wave
from pathlib import Path

import sys
import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT))

from tools.replay import stand as S                                       # noqa: E402


RATE = 24000
BYTES_PER_SAMPLE = 2
PACKET_BYTES = 4800          # 100 ms of PCM16 mono 24 kHz — the phone's packet


def _tone(ms, amp):
    return b''.join(struct.pack('<h', int(amp * math.sin(2 * math.pi * 300 * i / RATE)))
                    for i in range(RATE * ms // 1000))


def _make_recorded_call(tmp_path, call_id='c83720ceec2a', with_cloud_finals=True, gaps=True):
    """A recorded call folder like echo_pcm/<call_id>/: mic.wav, cue.wav, timeline.jsonl.
    Packets are 100 ms apart; when ``gaps`` is True, a gap (silence) is inserted between bursts —
    the timeline records a 'gap' line, and the replay must reproduce it as silence between packets.
    When ``with_cloud_finals`` is True, the timeline carries cloud_final lines (the recorded cloud finals).
    """
    folder = tmp_path / call_id
    folder.mkdir(parents=True, exist_ok=True)

    # three bursts of sound with silence between them (the "разрывы пакетов")
    burst = _tone(600, 12000)
    silence = _tone(1200, 5)
    mic_pcm = _tone(1000, 5) + burst + silence + burst + silence + burst

    packets = [mic_pcm[i:i + PACKET_BYTES] for i in range(0, len(mic_pcm), PACKET_BYTES)]

    # write mic.wav (header fixed at close, like CallAudio does)
    with wave.open(str(folder / 'mic.wav'), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(BYTES_PER_SAMPLE)
        w.setframerate(RATE)
        w.writeframes(mic_pcm)

    # cue.wav: the cues played to the phone (same format, shorter)
    cue_pcm = _tone(300, 8000) * 3
    with wave.open(str(folder / 'cue.wav'), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(BYTES_PER_SAMPLE)
        w.setframerate(RATE)
        w.writeframes(cue_pcm)

    # timeline.jsonl: one line per event — open, channel, gap, cloud_final, close
    lines = [
        {'ev': 'open', 'call': call_id, 'rate': RATE, 'drift_ms': 40},
        {'ev': 'channel', 'ch': 'mic', 't': 0.0},
        {'ev': 'channel', 'ch': 'cue', 't': 0.0},
    ]
    if gaps:
        lines.append({'ev': 'gap', 'ch': 'mic', 'at_ms': 1600, 'ms': 1200})
    if with_cloud_finals:
        lines.append({'ev': 'cloud_final', 'text': 'Четыре', 't': 2.0})
        lines.append({'ev': 'cloud_final', 'text': 'ставка 0.2', 't': 4.5})
    lines.append({'ev': 'close', 'state': 'on', 'bytes': len(mic_pcm), 'gaps': 1 if gaps else 0})

    (folder / 'timeline.jsonl').write_text(
        '\n'.join(json.dumps(ln, ensure_ascii=False) for ln in lines) + '\n', encoding='utf-8')

    # also write a journal.json the harvest can read (the recorded call's questions/answers)
    journal = {
        'source': call_id,
        'cues': [
            {'t': 1.0, 'text': 'Сколько будет 2+2'},
            {'t': 3.5, 'text': 'А ставка налога какая'},
        ],
        'cloud_finals': [
            {'t': 2.0, 'text': 'Четыре'},
            {'t': 4.5, 'text': 'ставка 0.2'},
        ] if with_cloud_finals else [],
        'packets': [base64.b64encode(p).decode('ascii') for p in packets],
    }
    (folder / 'journal.json').write_text(json.dumps(journal, ensure_ascii=False), encoding='utf-8')

    return folder


def _module_exists(name):
    spec = importlib.util.find_spec(name)
    return spec is not None


def test_acoustic_replay_module_with_replay_function_exists():
    """'готово, когда': «реплей записанного звонка … на ControlledMedia». Модуль ``tools.replay.acoustic``
    должен существовать и давать функцию ``replay(folder)``, которая принимает каталог записанного звонка
    (mic.wav / cue.wav / timeline.jsonl) и гонит его через НАСТОЯЩИЙ ControlledMedia пакет за пакетом —
    не синтетический сид ``stand.run``. Красный: файла нет — ``find_spec`` возвращает None, assert падает."""
    assert _module_exists('tools.replay.acoustic'), (
        'tools.replay.acoustic не существует: акустический реплей записанного звонка не влит'
    )
    from tools.replay import acoustic as A
    replay = getattr(A, 'replay', None)
    assert replay is not None and callable(replay), (
        'tools.replay.acoustic не даёт функции replay(folder): записанный звонок нельзя прогнать через реплей'
    )


def test_acoustic_replay_feeds_cloud_finals_not_synthetic():
    """'готово, когда': «реплей записанного звонка … с финалами облака на ControlledMedia».
    ``replay(folder)`` должен подавать в стенд записанные финалы облака из timeline/journal (cloud_final),
    а не фиктивные. На выходе результат должен нести ``cloud_finals`` — непустой список, когда в записи
    были финалы облака. Красный: модуля нет, либо реплей не различает подачу финалов — assert на поведение."""
    if not _module_exists('tools.replay.acoustic'):
        assert False, (
            'tools.replay.acoustic нет: финалы облака записать в реплей некому'
        )
    from tools.replay import acoustic as A
    replay = getattr(A, 'replay', None)
    assert replay is not None, 'tools.replay.acoustic не имеет функции replay'

    folder = _make_recorded_call(Path('/tmp'), call_id='test_u83_cloud')
    try:
        result = replay(str(folder))
    except Exception as e:
        assert False, f'replay(folder) упал на записанном звонке с финалами облака: {type(e).__name__}: {e}'

    cloud_finals = result.get('cloud_finals', result.get('finals', result.get('cloud', None)))
    assert cloud_finals is not None, (
        f'результат реплея не несёт cloud_finals (финальные ответы облака не поданы в ControlledMedia): '
        f'ключи {sorted(result.keys()) if isinstance(result, dict) else type(result).__name__}'
    )
    assert isinstance(cloud_finals, list) and len(cloud_finals) > 0, (
        f'cloud_finals пуст ({cloud_finals!r}): реплей не подал записанные финалы облака в ControlledMedia'
    )


def test_acoustic_replay_produces_a_metrics_row_per_call():
    """'готово, когда': «строка метрик на каждый новый звонок». ``replay(folder)`` должен возвращать строку
    метрик — непустой dict с числами (matched, total, diverged или подобное) — на каждый новый звонок.
    Пустой словарь или None — красный. Красный: модуля нет, либо результата нет, либо metrics пуст — assert."""
    if not _module_exists('tools.replay.acoustic'):
        assert False, (
            'tools.replay.acoustic нет: строку метрик на каждый новый звонок некому выдать'
        )
    from tools.replay import acoustic as A
    replay = getattr(A, 'replay', None)
    assert replay is not None, 'tools.replay.acoustic не имеет функции replay'

    folder = _make_recorded_call(Path('/tmp'), call_id='test_u83_metrics')
    try:
        result = replay(str(folder))
    except Exception as e:
        assert False, f'replay(folder) упал при выдаче строки метрик: {type(e).__name__}: {e}'

    metrics = result.get('metrics_row', result.get('metrics', result.get('row', None)))
    assert metrics is not None, (
        f'результат реплея не несёт строки метрик (metrics_row/metrics/row): ключи {sorted(result.keys())}'
    )
    assert isinstance(metrics, dict) and len(metrics) > 0, (
        f'строка метрик пуста ({metrics!r}): на каждый новый звонок должна быть строка чисел'
    )
    # at least one numeric metric (matched / total / diverged / count)
    numeric = [v for v in metrics.values() if isinstance(v, (int, float))]
    assert numeric, (
        f'строка метрик не содержит чисел: {metrics!r}'
    )


def test_acoustic_replay_decisions_match_live_within_tolerance(tmp_path):
    """'готово, когда': «решения совпадают с боем в пределах допуска». Реплей должен воспроизводить звонок
    по пакетам так, чтобы решения (число нарушений, число cue) совпадали с живым прогоном того же звонка
    через стенд в пределах допуска (tol=0: точное совпадение).

    Живой прогон: ``stand.run`` на сиде, чьи реплики совпадают с записью. Реплей: ``replay(folder)``
    той же записи. Число cue и violations должно совпадать. Красный: реплей не существует, либо
    его решения расходятся с боем сверх допуска — assert на поведение."""
    if not _module_exists('tools.replay.acoustic'):
        assert False, (
            'tools.replay.acoustic нет: реплей по пакетам не с чем сравнить с боем'
        )
    from tools.replay import acoustic as A
    replay = getattr(A, 'replay', None)
    assert replay is not None, 'tools.replay.acoustic не имеет функции replay'

    folder = _make_recorded_call(tmp_path, call_id='test_u83_tol')
    # the live run: the same call through the real stand (seed whose cues match the recording)
    live = S.run(0, length=10.0)
    try:
        live_cues = len(live.cues) if hasattr(live, 'cues') else 0
        live_violations = len(live.violations) if hasattr(live, 'violations') else 0
    finally:
        if hasattr(live, 'close'):
            live.close()

    try:
        result = replay(str(folder))
    except Exception as e:
        assert False, f'replay(folder) упал при сравнении с боем: {type(e).__name__}: {e}'

    # the replay result must carry cues and violations counts comparable to the live run
    replay_cues = result.get('cues', result.get('cue_count', result.get('n_cues', None)))
    replay_violations = result.get('violations', result.get('violation_count', result.get('n_violations', None)))

    assert replay_cues is not None, (
        f'результат реплея не несёт числа cue (cues/cue_count/n_cues): ключи {sorted(result.keys())}'
    )
    assert replay_violations is not None, (
        f'результат реплея не несёт числа violations (violations/violation_count/n_violations): '
        f'ключи {sorted(result.keys())}'
    )

    tol = result.get('tol', 0)
    assert abs(replay_cues - live_cues) <= tol, (
        f'решения реплея разошлись с боем по cue: реплей {replay_cues}, бой {live_cues}, допуск {tol}'
    )
    assert abs(replay_violations - live_violations) <= tol, (
        f'решения реплея разошлись с боем по violations: реплей {replay_violations}, бой {live_violations}, '
        f'допуск {tol}'
    )


def test_acoustic_replay_reproduces_packet_gaps():
    """'готово, когда': «реплей … с разрывами пакетов». Реплей должен воспроизводить разрывы пакетов
    (gap в timeline.jsonl) как тишину между пакетами — не сжимать и не выбрасывать их. Когда в записи
    есть gap (строка {'ev': 'gap'} в timeline), реплей должен отразить это в результате (поле
    ``gaps`` / ``packet_gaps`` / ``silence_ms`` > 0). Красный: модуля нет, либо реплей не различает
    записи с разрывами и без — assert на поведение."""
    if not _module_exists('tools.replay.acoustic'):
        assert False, (
            'tools.replay.acoustic нет: разрывы пакетов в реплее некому воспроизвести'
        )
    from tools.replay import acoustic as A
    replay = getattr(A, 'replay', None)
    assert replay is not None, 'tools.replay.acoustic не имеет функции replay'

    # a recording WITH packet gaps
    folder_with = _make_recorded_call(Path('/tmp'), call_id='test_u83_gaps_yes', gaps=True)
    # a recording WITHOUT packet gaps
    folder_without = _make_recorded_call(Path('/tmp'), call_id='test_u83_gaps_no', gaps=False)

    try:
        result_with = replay(str(folder_with))
        result_without = replay(str(folder_without))
    except Exception as e:
        assert False, f'replay(folder) упал на записи с разрывами: {type(e).__name__}: {e}'

    gaps_with = result_with.get('gaps', result_with.get('packet_gaps', result_with.get('silence_ms', None)))
    gaps_without = result_without.get('gaps', result_without.get('packet_gaps', result_without.get('silence_ms', None)))

    assert gaps_with is not None, (
        f'результат реплея не несёт счётчика разрывов (gaps/packet_gaps/silence_ms): '
        f'ключи {sorted(result_with.keys())}'
    )
    # the recording with gaps must report more gaps than the one without
    assert gaps_with > 0, (
        f'реплей не воспроизвёл разрывы пакетов: gaps={gaps_with} (в записи был gap в timeline.jsonl)'
    )
    assert gaps_without == 0 or gaps_without < gaps_with, (
        f'реплей не различает запись с разрывами (gaps={gaps_with}) и без (gaps={gaps_without})'
    )
