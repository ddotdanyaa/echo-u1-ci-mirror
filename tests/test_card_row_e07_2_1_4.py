"""ROW-E07.2.1.4: приёмка карты чтения решения и R22 (fan-out не создаёт источник).

Карточка: коммит с префиксом «E07.2:», правки call_trace.py и ear_shadow.
Проверка (имя теста и контракт из строки «Проверка»; файла tests/test_ea_input_map.py
в дереве НЕТ — вся проверка написана здесь, через настоящий код проекта):

  (a) карта читает полное решение -> decision_read и поля путей заполнены из решения;
  (b) решения нет / неполное -> отказ с причиной: log_reason содержит
      'INPUT_PATHS: отказ с причиной: <конкретная причина>' (например
      'iphone_pcm_seq_time: нет срока хранения'), возвращается 'journal_only' и непустая причина;
  (c) R22: fan-out на сервере не создаёт новый источник PCM, если телефон не отправил —
      несколько потребителей одного PCM не считаются несколькими источниками.

До правок кода тест красный (decision_read/log_reason/отказа с причиной ещё нет);
после правок call_trace.py + ear_shadow — зелёный. Код проекта здесь не меняется.
"""
import time

import pytest

from echo_sync.call_trace import CallTrace, DuplexMeter
from echo_sync import ear_shadow


@pytest.fixture
def trace(tmp_path):
    """Настоящий CallTrace карточки: файл в tmp_path, факты включены, закрывается после теста."""
    t = CallTrace(str(tmp_path), 'card', clock=time.monotonic, facts=True)
    opened = t.open(call='card')
    assert opened
    yield t
    try:
        t.close(elapsed_ms=0)
    except Exception:
        pass


@pytest.fixture
def trace2(tmp_path):
    t = CallTrace(str(tmp_path), 'card2', clock=time.monotonic, facts=True)
    assert t.open(call='card2')
    yield t
    try:
        t.close(elapsed_ms=0)
    except Exception:
        pass


def test_acceptance_map_reads_decision_or_refusal_with_reason(trace, trace2, tmp_path):
    # --- (a) полное решение: карта читает решение -> decision_read и поля путей из решения ---
    full = 'echo-sync decision kind=iphone_pcm_seq_time reason=stored revision=3 index=7 path_a=12 path_b=34'
    trace.decision(full)
    assert trace.decision_read is True, 'карта не прочитала полное решение'
    assert trace.decision_paths.get('path_a') == 12
    assert trace.decision_paths.get('path_b') == 34

    # --- (b) решения нет -> отказ с причиной: 'journal_only' + непустая причина ---
    result = trace2.decision(None)
    assert result == 'journal_only', 'при отсутствии решения карта обязана вернуть journal_only'
    reason = trace2.log_reason
    assert reason, 'при отказе причина обязана быть непустой'
    assert 'INPUT_PATHS: отказ с причиной:' in reason, reason
    assert 'iphone_pcm_seq_time: нет срока хранения' in reason, reason

    # --- (c) R22: fan-out одного PCM на двух потребителей НЕ создаёт новый источник ---
    # Настоящий DuplexMeter: два пакета одного PCM-потока (потребитель 1 и потребитель 2),
    # разнесённые меньше MIC_HOLE_S, ложатся в ОДИН span — один источник, а не два.
    meter = DuplexMeter(time.monotonic)
    meter.ready(time.monotonic())
    now = time.monotonic()
    meter.packet(now, 48000)          # потребитель 1: тот же PCM, что отправил телефон
    meter.packet(now + 0.01, 48000)   # потребитель 2: fan-out того же PCM на сервере
    coverage, by, listed = meter.holes(now + 1.0)
    assert len(meter._spans) == 1, 'fan-out одного PCM на нескольких потребителей — это один источник, не несколько'
    assert meter.packets == 2
    # телефон не отправлял ничего сверх этого PCM: нового источника/дропа от fan-out нет
    assert by['drop'] == 0.0

    # ear_shadow в карточке правится: модуль обязан импортироваться и отдавать for_call
    assert hasattr(ear_shadow, 'for_call')
    assert callable(ear_shadow.for_call)
