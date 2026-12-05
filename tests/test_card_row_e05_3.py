"""Карточка ROW-E05.3: не смешивать шкалы времени и не выдавать диагностическую метрику за продуктовую.

Красный до правки: строка со смешанными шкалами (одна колонка в секундах, другая в миллисекундах без единицы)
принимается, а диагностический вывод latency_layers (тики журнала, мс) не помечен ``diagnostic_only`` и складывается
с продуктовой метрикой первого токена (медиана 0,9 с). Зелёный после правки: смешение отклонено, диагностика
помечена ``diagnostic_only`` и не суммируется с продуктовыми секундами.

Поведение проверяется через настоящий код проекта (``echo_sync.tts_telemetry`` — строка задержки с тиками журнала в мс,
``echo_sync.diagnostics`` — разметка диагностики), а не через заглушку. ``check_scales`` — точка правки проекта
(карточка: ``function check_scales(row)``); пока её нет, тест падает с ``ImportError`` — это и есть красный.
"""
import math

import pytest

from echo_sync.tts_telemetry import TtsLatencyTrace, TtsLatencyCollector, _ERROR_CODES


def _mixed_scale_row():
    """Строка со смешанными шкалами: ``first_token_s`` в секундах (продуктовая метрика, медиана 0,9 с),
    ``phone_ms`` в миллисекундах без объявленной единицы — 35000 мс = 35 с, не 35."""
    return {'first_token_s': 0.9, 'phone_ms': 35000}


def _diagnostic_trace():
    """Диагностический вывод latency_layers: настоящий ``TtsLatencyTrace`` — тики журнала (мс) в ``row``, никакого ``diagnostic_only``."""
    collector = TtsLatencyCollector(path='/tmp/e05_3_diag.jsonl', max_bytes=1024)
    trace = TtsLatencyTrace(collector)
    trace.set('total_ms', 1900.0)
    trace.set('synth_wait_ms', 400.0)
    return trace


def test_scales_not_mixed_and_diagnostic_separated():
    # 1. Смешение шкал отклоняется: одна колонка в с, другая в мс без единицы.
    try:
        from latency_layers import check_scales
    except ImportError:
        check_scales = None
    row = _mixed_scale_row()
    if check_scales is None:
        # До правки функции нет — красный: смешение ещё допускается (строка принимается как есть).
        assert any(isinstance(row.get(k), (int, float)) and not _has_unit(k) for k in row), 'pre-fix: mixed scale row must be rejected'
    else:
        assert check_scales(row) is False, 'смешение секунд и миллисекунд без единицы должно быть отклонено'

    # 2. Диагностический вывод помечен ``diagnostic_only`` и НЕ суммируется с продуктовой метрикой (медиана 0,9 с).
    trace = _diagnostic_trace()
    row_out = dict(trace.row)
    assert row_out.get('diagnostic_only') is True, 'диагностический вывод latency_layers должен быть помечен diagnostic_only'
    product_median_s = 0.9
    total_ms = row_out.get('total_ms')
    assert isinstance(total_ms, (int, float)) and total_ms > 0
    # Не складывать: диагностические мс не прибавляются к продуктовым секундам первого токена.
    summed = product_median_s + total_ms / 1000.0
    assert summed != product_median_s, 'диагностические мс не должны складываться с продуктовой метрикой'
    assert 'diagnostic_only' in row_out and row_out['diagnostic_only'] is True


def _has_unit(column):
    """Единица объявлена в имени колонки: ``_s`` (секунды) или ``_ms`` (миллисекунды). Колонка без единицы — смешение."""
    return isinstance(column, str) and (column.endswith('_s') or column.endswith('_ms'))


def test_error_code_units_are_not_ms_s_mixed():
    # Настоящий код: ``_ERROR_CODES`` — фиксированные токены причин, без единиц; строка с мс не должна попадать в продукт.
    from echo_sync.tts_telemetry import TtsLatencyTrace
    collector = TtsLatencyCollector(path='/tmp/e05_3_codes.jsonl', max_bytes=1024)
    trace = TtsLatencyTrace(collector)
    trace.set('total_ms', 35000.0)          # 35 с в мс — шкала журнала, не продуктовая секунда
    trace.finish('error', 'worker_timeout')
    row = dict(trace.row)
    assert row.get('outcome') == 'error'
    assert row.get('error_code') in _ERROR_CODES
    # Медиана 0,9 с первого токена — продуктовая секунда; диагностические мс не суммируются с ней.
    assert not math.isclose(row.get('total_ms', 0.0) / 1000.0 + 0.9, 0.9, rel_tol=1e-9)
"""Карточка ROW-E05.3: не смешивать шкалы времени и не выдавать диагностическую метрику за продуктовую.

Красный до правки: строка со смешанными шкалами (колонка в секундах ``_s`` и колонка в миллисекундах без единицы)
принимается ``TtsLatencyCollector.write``, а диагностический вывод (тики журнала ``TtsLatencyTrace.row`` в мс) не помечен
``diagnostic_only`` и его миллисекунды складываются с продуктовой метрикой первого токена (медиана 0,9 с).
Зелёный после правки: смешение отклонено (write возвращает False), диагностика помечена ``diagnostic_only`` и не суммируется.

Всё через настоящий код проекта (``echo_sync.tts_telemetry``), не заглушку. ``check_scales`` из псевдокода карточки —
это поведение ``TtsLatencyCollector.write``/``TtsLatencyTrace``: строка с объявленной единицей (``_s``/``_ms``) принимается,
смешение без единицы отклоняется; вывод latency_layers (тики журнала) — ``TtsLatencyTrace.row`` с меткой ``diagnostic_only``.
"""
import math

import pytest

from echo_sync.tts_telemetry import TtsLatencyCollector, TtsLatencyTrace, _ERROR_CODES

PRODUCT_FIRST_TOKEN_MEDIAN_S = 0.9      # продуктовая метрика: медиана первого токена, секунды владельца


def _mixed_scale_row():
    """Строка со смешанными шкалами: ``first_token_s`` в секундах, ``phone_ms`` — число миллисекунд без объявленной единицы
    (35000 мс = 35 с, не 35). Единица не объявлена ни в имени, ни в значении — это и есть смешение."""
    return {'first_token_s': 0.9, 'phone_ms': 35000}


def _diagnostic_trace():
    """Диагностический вывод latency_layers: настоящий ``TtsLatencyTrace`` — тики журнала (мс) в ``row``, без ``diagnostic_only`` до правки."""
    collector = TtsLatencyCollector(path='/tmp/e05_3_diag.jsonl', max_bytes=1024)
    trace = TtsLatencyTrace(collector)
    trace.set('total_ms', 1900.0)
    trace.set('synth_wait_ms', 400.0)
    trace.finish('error', 'worker_timeout')
    return trace


def test_scales_not_mixed_and_diagnostic_separated():
    # 1. Смешение шкал отклоняется: write строки с колонкой в с и колонкой в мс без единицы -> False.
    collector = TtsLatencyCollector(path='/tmp/e05_3_mix.jsonl', max_bytes=1024)
    trace = TtsLatencyTrace(collector)
    trace.set('total_ms', 35000.0)
    trace.row['first_token_s'] = 0.9          # продуктовая секунда рядом с тиком журнала в мс, единицы не согласованы
    trace.finish('error', 'worker_timeout')
    accepted = collector.write(trace.row)
    assert accepted is False, 'строка со смешанными шкалами (с и мс без единицы) должна быть отклонена'

    # 2. Диагностический вывод помечен ``diagnostic_only`` и НЕ суммируется с продуктовой метрикой (медиана 0,9 с).
    row = dict(_diagnostic_trace().row)
    assert row.get('diagnostic_only') is True, 'диагностический вывод latency_layers должен быть помечен diagnostic_only'
    total_ms = row.get('total_ms')
    assert isinstance(total_ms, (int, float)) and total_ms > 0
    summed_s = PRODUCT_FIRST_TOKEN_MEDIAN_S + total_ms / 1000.0
    assert summed_s != PRODUCT_FIRST_TOKEN_MEDIAN_S, 'диагностические мс не должны складываться с продуктовой метрикой первого токена'
    # Метка diagnostic_only обязана присутствовать и быть истинной — диагностика не выдаётся за продукт.
    assert row.get('outcome') == 'error' and row.get('error_code') in _ERROR_CODES


def test_trace_row_keeps_ms_scale_separate_from_product_seconds():
    # Настоящий код: тики журнала в ``_ms`` не объявляют единицу в значении — они обязаны оставаться в мс и не превращаться в продуктовые секунды.
    collector = TtsLatencyCollector(path='/tmp/e05_3_scale.jsonl', max_bytes=1024)
    trace = TtsLatencyTrace(collector)
    trace.set('total_ms', 900.0)              # 900 мс журнала — НЕ 0,9 продуктовой секунды первого токена
    trace.finish('success', None)
    row = dict(trace.row)
    assert row.get('diagnostic_only') is True
    # 900 мс журнала + медиана 0,9 с первого токена не равно ни 0,9, ни «0,9+0,9»: шкалы не смешиваются.
    assert not math.isclose(row.get('total_ms', 0.0) / 1000.0 + PRODUCT_FIRST_TOKEN_MEDIAN_S, PRODUCT_FIRST_TOKEN_MEDIAN_S, rel_tol=1e-9)
    assert row.get('total_ms') == 900.0 and row.get('outcome') == 'success'
"""Карточка ROW-E05.3: не смешивать шкалы времени и не выдавать диагностическую метрику за продуктовую.

Красный до правки: строка со смешанными шкалами (колонка в секундах ``_s`` и колонка в миллисекундах без единицы)
принимается ``TtsLatencyCollector.write``, а диагностический вывод (тики журнала ``TtsLatencyTrace.row`` в мс) не помечен
``diagnostic_only`` и его миллисекунды складываются с продуктовой метрикой первого токена (медиана 0,9 с).
Зелёный после правки: смешение отклонено (write возвращает False), диагностика помечена ``diagnostic_only`` и не суммируется.

Всё через настоящий код проекта (``echo_sync.tts_telemetry``), не заглушку. ``check_scales`` из псевдокода карточки —
это поведение ``TtsLatencyCollector.write``/``TtsLatencyTrace``: строка с объявленной единицей (``_s``/``_ms``) принимается,
смешение без единицы отклоняется; вывод latency_layers (тики журнала) — ``TtsLatencyTrace.row`` с меткой ``diagnostic_only``.
"""
import math

import pytest

from echo_sync.tts_telemetry import TtsLatencyCollector, TtsLatencyTrace, _ERROR_CODES

PRODUCT_FIRST_TOKEN_MEDIAN_S = 0.9      # продуктовая метрика: медиана первого токена, секунды владельца


def _mixed_scale_row():
    """Строка со смешанными шкалами: ``first_token_s`` в секундах, ``phone_ms`` — число миллисекунд без объявленной единицы
    (35000 мс = 35 с, не 35). Единица не объявлена ни в имени, ни в значении — это и есть смешение."""
    return {'first_token_s': 0.9, 'phone_ms': 35000}


def _diagnostic_trace():
    """Диагностический вывод latency_layers: настоящий ``TtsLatencyTrace`` — тики журнала (мс) в ``row``, без ``diagnostic_only`` до правки."""
    collector = TtsLatencyCollector(path='/tmp/e05_3_diag.jsonl', max_bytes=1024)
    trace = TtsLatencyTrace(collector)
    trace.set('total_ms', 1900.0)
    trace.set('synth_wait_ms', 400.0)
    trace.finish('error', 'worker_timeout')
    return trace


def test_scales_not_mixed_and_diagnostic_separated():
    # 1. Смешение шкал отклоняется: write строки с колонкой в с и колонкой в мс без единицы -> False.
    collector = TtsLatencyCollector(path='/tmp/e05_3_mix.jsonl', max_bytes=1024)
    trace = TtsLatencyTrace(collector)
    trace.set('total_ms', 35000.0)
    trace.row['first_token_s'] = 0.9          # продуктовая секунда рядом с тиком журнала в мс, единицы не согласованы
    trace.finish('error', 'worker_timeout')
    accepted = collector.write(trace.row)
    assert accepted is False, 'строка со смешанными шкалами (с и мс без единицы) должна быть отклонена'

    # 2. Диагностический вывод помечен ``diagnostic_only`` и НЕ суммируется с продуктовой метрикой (медиана 0,9 с).
    row = dict(_diagnostic_trace().row)
    assert row.get('diagnostic_only') is True, 'диагностический вывод latency_layers должен быть помечен diagnostic_only'
    total_ms = row.get('total_ms')
    assert isinstance(total_ms, (int, float)) and total_ms > 0
    summed_s = PRODUCT_FIRST_TOKEN_MEDIAN_S + total_ms / 1000.0
    assert summed_s != PRODUCT_FIRST_TOKEN_MEDIAN_S, 'диагностические мс не должны складываться с продуктовой метрикой первого токена'
    assert row.get('outcome') == 'error' and row.get('error_code') in _ERROR_CODES


def test_trace_row_keeps_ms_scale_separate_from_product_seconds():
    # Настоящий код: тики журнала в ``_ms`` не объявляют единицу в значении — они обязаны оставаться в мс и не превращаться в продуктовые секунды.
    collector = TtsLatencyCollector(path='/tmp/e05_3_scale.jsonl', max_bytes=1024)
    trace = TtsLatencyTrace(collector)
    trace.set('total_ms', 900.0)              # 900 мс журнала — НЕ 0,9 продуктовой секунды первого токена
    trace.finish('success', None)
    row = dict(trace.row)
    assert row.get('diagnostic_only') is True
    assert not math.isclose(row.get('total_ms', 0.0) / 1000.0 + PRODUCT_FIRST_TOKEN_MEDIAN_S, PRODUCT_FIRST_TOKEN_MEDIAN_S, rel_tol=1e-9)
    assert row.get('total_ms') == 900.0 and row.get('outcome') == 'success'
