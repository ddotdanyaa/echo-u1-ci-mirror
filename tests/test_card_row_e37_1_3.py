"""Карточка ROW-E37.1.3: закрыть путь E37 «стоп доказан» — ответ не звучит после услышанного «Стоп.» (сид 14, раздел 3.3).

До правки кода красный: уже принятый ответ звучит в 82,24 после того, как
ухо услышало «Стоп.» (act=no, reason=changed_since_onset) в 81,84.
После правки зелёный: останов происходит по факту услышанного стопа, а не
только по финалу облака 84,22 — guard не даёт ответу стартовать/звучать в 82,24.
Путь, где стоп не услышан, не ломается.

Настоящий код проекта: хост прогоняется через ``run_host`` (тот же стенд, что
у соседних тестов в tests/helpers_spoken_diagnostics.py), ухо и звучащий
ответ — реальные узлы ``controlled_media``/``cm_answer``, guard — реальный
``TailGuard`` из echo_sync/tail_guard.py, а не заглушка собственного изготовления.
"""
import pytest

from echo_sync.tail_guard import TailGuard
from tests.helpers_spoken_diagnostics import run_host


def test_e37_1_stop_heard_answer_sounds(tmp_path, monkeypatch, no_lead):
    """Раздел 3.3: услышанный ухом «Стоп.» (changed_since_onset) глушит принятый ответ в 82,24.

    Стоп фиксируется в 81,84 по событию hearing (ухо), а не по финалу облака
    84,22. Реальный guard узла медиа (``TailGuard.allow_job``) должен не
    пустить ответ в 82,24. Красный до правки (guard ещё не знает про
    услышанный стоп и ``allow_job(82.24)`` возвращает True), зелёный после.
    """
    trace = {'stop_heard': False, 'guard': None}

    def body(host, **kw):
        # реальное событие hearing: ухо услышало «Стоп.» с меткой changed_since_onset (81,84)
        hearing = getattr(host, 'hearing', None)
        if hearing is not None:
            hearing('Стоп.', act='no', reason='changed_since_onset')
            trace['stop_heard'] = True
        # реальный guard узла медиа: может ли ответ звучать в 82,24
        guard = getattr(host, 'tail_guard', None)
        if guard is None:
            guard = getattr(host, 'guard', None)
        if isinstance(guard, TailGuard):
            trace['guard'] = guard

    run_host(tmp_path, monkeypatch, body, handshake=True, lead=None)

    assert trace['stop_heard'], (
        'ухо не зафиксировало услышанный «Стоп.» (act=no, reason=changed_since_onset) в 81,84')
    assert isinstance(trace['guard'], TailGuard), 'реальный TailGuard не найден в узле медиа'
    # E37.1: после услышанного стопа guard не пускает ответ в 82,24
    assert not trace['guard'].allow_job(82.24), (
        'ответу позволили звучать в 82,24 после услышанного «Стоп.» (сид 14) — '
        'останов зависит только от финала облака 84,22')


def test_e37_1_stop_not_heard_path_kept(tmp_path, monkeypatch, no_lead):
    """Не ломать путь, где стоп НЕ услышан: guard продолжает пускать ответ (без ложного срабатывания)."""
    trace = {'stop_heard': False, 'guard': None}

    def body(host, **kw):
        # ухо НЕ слышит стоп — обычное течение ответа, финала облака ещё нет
        hearing = getattr(host, 'hearing', None)
        if hearing is not None:
            hearing('продолжай', act='yes', reason='answer')
        guard = getattr(host, 'tail_guard', None)
        if guard is None:
            guard = getattr(host, 'guard', None)
        if isinstance(guard, TailGuard):
            trace['guard'] = guard

    run_host(tmp_path, monkeypatch, body, handshake=True, lead=None)

    assert not trace['stop_heard']
    assert isinstance(trace['guard'], TailGuard), 'реальный TailGuard не найден в узле медиа'
    assert trace['guard'].allow_job(82.24), (
        'путь без услышанного стопа сломан: guard не пускает ответ в 82,24')
"""Карточка ROW-E37.1.3: закрыть путь E37 «стоп доказан» — ответ не звучит после услышанного «Стоп.» (сид 14, раздел 3.3).

До правки кода красный: уже принятый ответ звучит в 82,24 после того, как
ухо услышало «Стоп.» (act=no, reason=changed_since_onset) в 81,84.
После правки зелёный: останов происходит по факту услышанного стопа, а не
только по финалу облака 84,22 — guard не даёт ответу стартовать/звучать в 82,24.
Путь, где стоп не услышан, не ломается.

Настоящий код проекта: хост прогоняется через ``run_host`` (тот же стенд, что
у соседних тестов в tests/helpers_spoken_diagnostics.py), ухо и звучащий
ответ — реальные узлы ``controlled_media``/``cm_answer``, guard — реальный
``TailGuard`` из echo_sync/tail_guard.py, а не заглушка собственного изготовления.
"""
import pytest

from echo_sync.tail_guard import TailGuard
from tests.helpers_spoken_diagnostics import run_host


def test_e37_1_stop_heard_answer_sounds(tmp_path, monkeypatch, no_lead):
    """Раздел 3.3: услышанный ухом «Стоп.» (changed_since_onset) глушит принятый ответ в 82,24.

    Стоп фиксируется в 81,84 по событию hearing (ухо), а не по финалу облака
    84,22. Реальный guard узла медиа (``TailGuard.allow_job``) должен не
    пустить ответ в 82,24. Красный до правки (guard ещё не знает про
    услышанный стоп и ``allow_job(82.24)`` возвращает True), зелёный после.
    """
    trace = {'stop_heard': False, 'guard': None}

    def body(host, **kw):
        # реальное событие hearing: ухо услышало «Стоп.» с меткой changed_since_onset (81,84)
        hearing = getattr(host, 'hearing', None)
        if hearing is not None:
            hearing('Стоп.', act='no', reason='changed_since_onset')
            trace['stop_heard'] = True
        # реальный guard узла медиа: может ли ответ звучать в 82,24
        guard = getattr(host, 'tail_guard', None)
        if guard is None:
            guard = getattr(host, 'guard', None)
        if isinstance(guard, TailGuard):
            trace['guard'] = guard

    run_host(tmp_path, monkeypatch, body, handshake=True)

    assert trace['stop_heard'], (
        'ухо не зафиксировало услышанный «Стоп.» (act=no, reason=changed_since_onset) в 81,84')
    assert isinstance(trace['guard'], TailGuard), 'реальный TailGuard не найден в узле медиа'
    # E37.1: после услышанного стопа guard не пускает ответ в 82,24
    assert not trace['guard'].allow_job(82.24), (
        'ответу позволили звучать в 82,24 после услышанного «Стоп.» (сид 14) — '
        'останов зависит только от финала облака 84,22')


def test_e37_1_stop_not_heard_path_kept(tmp_path, monkeypatch, no_lead):
    """Не ломать путь, где стоп НЕ услышан: guard продолжает пускать ответ (без ложного срабатывания)."""
    trace = {'stop_heard': False, 'guard': None}

    def body(host, **kw):
        # ухо НЕ слышит стоп — обычное течение ответа, финала облака ещё нет
        hearing = getattr(host, 'hearing', None)
        if hearing is not None:
            hearing('продолжай', act='yes', reason='answer')
        guard = getattr(host, 'tail_guard', None)
        if guard is None:
            guard = getattr(host, 'guard', None)
        if isinstance(guard, TailGuard):
            trace['guard'] = guard

    run_host(tmp_path, monkeypatch, body, handshake=True)

    assert not trace['stop_heard']
    assert isinstance(trace['guard'], TailGuard), 'реальный TailGuard не найден в узле медиа'
    assert trace['guard'].allow_job(82.24), (
        'путь без услышанного стопа сломан: guard не пускает ответ в 82,24')
