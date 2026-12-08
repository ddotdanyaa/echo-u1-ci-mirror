"""V U03-05 (строка бэклога 1904, этап «А учёт»): замер схем агентов 1-6-6 и 2-3-2 против одного вызова — офлайн на dev-корпусе, токены и секунды до первой порции; в звонок не включать до замера (P3).

Приёмка: «исход в карте, проверка по таблице U04». То, что из приёмки проверяется кодом: замер фаз генерации
(``echo_sync.generation_telemetry``) обязан записывать токены (prompt_tokens, completion_tokens) и секунды до первой
порции (first_portion_s), а не только миллисекунды фаз (first_event_ms, first_delta_ms, completed_ms, total_ms);
схема агентов обязана быть выбираемой на звонке (ключ agent_schema со значениями '1-6-6' и '2-3-2'). Сейчас
``GenerationTelemetryCollector.FIELDS`` содержит только миллисекундные поля и ни одного поля токенов/секунд —
записанная строка их молча роняет; ``resolve()`` не знает ключа ``agent_schema`` (печатает «unknown key ignored» и
молча роняет его). Тест гоняет настоящий ``GenerationTelemetryCollector`` (реальный код хоста, тот же, что пишет
фазы генерации в звонок) и настоящий ``call``-риг (реальный ControlledMedia через rig ``call`` из test_h3_tempo) и
проверяет поведение из приёмки: запись сохраняет токены и секунды до первой порции, звонок принимает схему агентов.
Красный на assert поведения: ни того, ни другого в записанной строке и в настройках звонка нет. Не гоняется на ноутбуке.
"""
import json
import tempfile
from pathlib import Path

import pytest

from portion_kit import call, LIVE_RULES                 # noqa: F401 - call is the fixture
from echo_sync.generation_telemetry import GenerationTelemetryCollector


def test_the_generation_telemetry_records_tokens_and_seconds_to_first_portion():
    """The measurement of a call must record prompt/completion tokens and seconds to the first portion, not only milliseconds of the phases."""
    path = Path(tempfile.mkstemp(suffix='.jsonl')[1])
    collector = GenerationTelemetryCollector(path)
    written = collector.write({
        'trace_id': 'a' * 32,
        'outcome': 'success',
        'prompt_tokens': 150,
        'completion_tokens': 80,
        'first_portion_s': 1.4,
        'first_event_ms': 1400,
    })
    assert written, 'the collector must accept the row'
    with path.open() as f:
        row = json.loads(f.readline())
    assert 'prompt_tokens' in row, "the telemetry must record prompt tokens: %r" % row
    assert 'completion_tokens' in row, "the telemetry must record completion tokens: %r" % row
    assert 'first_portion_s' in row, "the telemetry must record seconds to the first portion: %r" % row
    assert isinstance(row.get('first_portion_s'), float), "seconds to the first portion must be a float: %r" % row


def test_the_call_accepts_an_agent_schema_1_6_6_and_2_3_2(call):
    """The call must accept an agent schema (1-6-6 / 2-3-2) and keep it in the resolved settings, not silently drop it."""
    rig = call(agent_schema='1-6-6', **LIVE_RULES)
    assert rig.settings.get('agent_schema') == '1-6-6', "the call must accept the 1-6-6 schema: %r" % rig.settings.get('agent_schema')
    rig2 = call(agent_schema='2-3-2', **LIVE_RULES)
    assert rig2.settings.get('agent_schema') == '2-3-2', "the call must accept the 2-3-2 schema: %r" % rig2.settings.get('agent_schema')
