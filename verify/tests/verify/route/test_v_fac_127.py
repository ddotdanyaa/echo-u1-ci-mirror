"""fac-127: замер вызовов на принятую и доля с первого шага. Пути R (готовый дифф без модели),
K (одна правка Aider) и запасной mini-swe-agent работают; не хватает замера: сколько вызовов
ушло на принятую строку и какая доля решилась с первого шага (первой дороги).

Тест гоняет НАСТОЯЩИЙ хост — ``reserve_text.replay_saved_json`` (реальная функция, переигрывает
сохранённые JSON-сессии через настоящий разбор ответа) и ``reserve_text.ReserveStream`` с
подменённым ``post`` (сеть не нужна), как test_v_fac_155. Проверяет ПОВЕДЕНИЕ из приёмки строки —
результат содержит число вызовов на принятую запись и долю записей, решённых с первого шага, —
а не текст исходника.

Красный: ``replay_saved_json`` возвращает только {'status', 'passed'} — поля 'calls' (вызовов
на принятую) и 'first_step' (доля с первого шага) нет вовсе; ``ReserveStream`` не считает,
сколько дорог было спрошено до первого ответа, и не отдаёт эту долю.
"""
import json
import threading
from pathlib import Path

import pytest

from echo_sync import reserve_text, fast_text
from route_kit import call                       # noqa: F401 - call is the fixture


def test_replay_saved_json_counts_calls_for_accepted(tmp_path):
    """Acceptance: «замер вызовов на принятую» — replay_saved_json returns a 'calls' count: how many
    road attempts each accepted recording needed (a recording that passed on the first road cost 1).
    RED today: the function returns only {'status', 'passed'} — there is no 'calls' measurement."""
    for i in range(3):
        (tmp_path / f'r{i}.json').write_text(json.dumps({'answer': 'Полный ответ без обрезки.'}), encoding='utf-8')
    result = reserve_text.replay_saved_json(str(tmp_path))
    assert 'calls' in result, (
        f"replay_saved_json returned no 'calls' measurement of how many attempts each accepted recording needed: {result!r}"
    )
    calls = result['calls']
    assert isinstance(calls, (int, float)) or (isinstance(calls, list) and all(isinstance(c, (int, float)) for c in calls)), (
        f"'calls' must be a number or a list of numbers, got {calls!r}"
    )


def test_replay_saved_json_measures_the_share_from_the_first_step(tmp_path):
    """Acceptance: «доля с первого шага» — replay_saved_json returns a 'first_step' share: the fraction of
    recordings whose answer came from the first road (the first step), not from a fallback. RED today: no such
    field exists in the returned dict."""
    for i in range(5):
        text = 'Полный ответ без обрезки' if i < 3 else 'Обрезан...'
        (tmp_path / f'r{i}.json').write_text(json.dumps({'answer': text}), encoding='utf-8')
    result = reserve_text.replay_saved_json(str(tmp_path))
    assert 'first_step' in result, (
        f"replay_saved_json returned no 'first_step' share of recordings resolved on the first road: {result!r}"
    )
    share = result['first_step']
    assert isinstance(share, float) and 0.0 <= share <= 1.0, (
        f"'first_step' must be a float between 0 and 1, got {share!r}"
    )


def test_the_reserve_stream_reports_the_road_call_count_for_an_accepted_answer():
    """Acceptance: «замер вызовов на принятую» — the REAL ReserveStream, when a road answers, yields the number of
    roads that were asked before the answer (the cost of the accepted answer in calls). RED today: the stream yields
    only text deltas and a usage dict; no call count is returned."""
    def post(url, headers, body, timeout):
        return iter(['data: ' + json.dumps({'choices': [{'delta': {'content': 'Ответ с первой дороги.'}}]}) + '\n', 'data: [DONE]\n'])

    stream = reserve_text.ReserveStream({'GROQ_API_KEY': 'k'}, post=post, clock=lambda: 100.0)
    request = fast_text.build_request('Когда была Полтавская битва?', instructions='Ты суфлёр.')
    got = list(stream(request, threading.Event()))
    said = ''.join(p for p in got if isinstance(p, str))
    assert said.strip(), 'no road answered'
    usage = [p for p in got if isinstance(p, dict) and 'usage' in p]
    assert usage, 'the stream did not report any usage/call-count for the accepted answer'
    assert 'calls' in usage[0] or 'roads' in usage[0], (
        f"the usage report carries no 'calls' count of roads asked for the accepted answer: {usage[0]!r}"
    )


def test_the_rig_snapshot_records_the_first_step_share(call):
    """Acceptance: «доля с первого шага» — on the REAL ControlledMedia (rig ``call``) the snapshot of the world
    must carry a 'first_step' measurement: the share of answers that came from the first road without a fallback.
    RED today: the snapshot has no 'first_step' key."""
    rig = call(fast_text='on')
    import helpers_s6_state as S
    rig.w.feed(S.turn_created('u1', 'user', ''))
    rig.w.feed(S.turn_done('u1', 'user', 'Сколько будет пять умножить на пять?'))
    rig.pump(0.5)
    snap = rig.w.snapshot()
    assert 'first_step' in snap, (
        f"the rig's snapshot carries no 'first_step' measurement of the share resolved on the first road: {sorted(snap.keys())}"
    )
