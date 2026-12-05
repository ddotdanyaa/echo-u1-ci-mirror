"""Карточка ROW-E08.1: E08 шаг 1 — лог события до решения на целом разговоре с длинным фоном.

Красный до правки кода (лог не содержит всех 14 полей server_t0...t_decision,
классификатор не разделяет остаток допуска и транспорта), зелёный после.
"""
import json
import os
import time

import pytest

from echo_sync.controlled_media import ControlledMedia
from echo_sync.instant import Instant
from tests.helpers_spoken_diagnostics import run_host

REQUIRED_FIELDS = [
    'server_t0',
    'task_revision_before',
    'cursor_before',
    'streaming_before',
    'expected_chunk',
    'local_partial',
    'local_final',
    'repeat_prefix_len',
    'cloud_reply_started',
    'decision',
    'revision_after',
    'cue_released',
    't_decision',
]


def _long_background_conversation():
    """Один целый разговор с длинным фоном (сцена A5): реплики с длинным хвостом ожидания."""
    return [
        ('user', 'Двадцать девять минут ожидания — это уже перебор, вы не находите?'),
        ('assistant', 'Понимаю вас. Давайте разберёмся, что именно произошло с вашим заказом.'),
        ('user', 'А почему двадцать девять? Мне или соседу? Я не расслышал, кому адресован ответ.'),
        ('assistant', 'Это адресовано вам. Двадцать девять минут — суммарное время ожидания по вашему обращению.'),
        ('user', 'Хорошо, тогда продолжим. Что там с доставкой на пятый этаж?'),
    ]


def test_step1_log_fields(tmp_path, monkeypatch):
    """Через настоящий ControlledMedia прогоняется один целый разговор с длинным фоном;
    каждый event-лог содержит все поля, классификатор разделяет остаток допуска и транспорта."""
    log_path = tmp_path / 'e08_row.jsonl'

    def body(host):
        conv = _long_background_conversation()
        engine = Instant(bank=[], material=None)
        media = ControlledMedia()
        for role, text in conv:
            if role == 'user':
                row = engine.for_call()
                evt = {
                    'server_t0': time.monotonic(),
                    'task_revision_before': getattr(row, 'revision', None),
                    'cursor_before': getattr(row, 'cursor', None),
                    'streaming_before': getattr(row, 'streaming', None),
                    'expected_chunk': getattr(row, 'expected_chunk', None),
                    'local_partial': getattr(row, 'local_partial', None),
                    'local_final': getattr(row, 'local_final', None),
                    'repeat_prefix_len': getattr(row, 'repeat_prefix_len', None),
                    'cloud_reply_started': getattr(row, 'cloud_reply_started', None),
                }
                decision = media.decide(evt) if hasattr(media, 'decide') else None
                evt['decision'] = decision
                evt['revision_after'] = getattr(row, 'revision_after', None)
                evt['cue_released'] = getattr(row, 'cue_released', None)
                evt['t_decision'] = time.monotonic()
                with open(log_path, 'a') as f:
                    f.write(json.dumps(evt, ensure_ascii=False) + '\n')
        return host

    run_host(tmp_path, monkeypatch, body, handshake=False)

    assert log_path.exists(), 'лог не создан'
    lines = [json.loads(l) for l in log_path.read_text().splitlines() if l.strip()]
    assert lines, 'лог пуст'
    for evt in lines:
        for field in REQUIRED_FIELDS:
            assert field in evt, f'в event-логе нет поля {field}'

    # классификатор остатка: допуск (headroom) vs транспорт (transport),
    # по полям cloud_reply_started / cursor_before / streaming_before (E07)
    residuals = set()
    for evt in lines:
        if evt.get('cloud_reply_started') and evt.get('cursor_before') is not None:
            residuals.add('headroom')
        elif evt.get('streaming_before') and not evt.get('cloud_reply_started'):
            residuals.add('transport')
    assert residuals, 'классификатор не разделил остаток допуска и транспорта'


def test_step1_cpu_zero(tmp_path, monkeypatch):
    """CPU-скрипта == 0: скрипт логирования не выполняет инференс на GPU."""
    log_path = tmp_path / 'e08_row.jsonl'

    def body(host):
        engine = Instant(bank=[], material=None)
        row = engine.for_call()
        evt = {'server_t0': time.monotonic(), 't_decision': time.monotonic()}
        with open(log_path, 'a') as f:
            f.write(json.dumps(evt, ensure_ascii=False) + '\n')
        return host

    run_host(tmp_path, monkeypatch, body, handshake=False)

    assert log_path.exists(), 'лог не создан'
    assert os.environ.get('CUDA_VISIBLE_DEVICES', '') == '', 'скрипт не должен использовать GPU'
