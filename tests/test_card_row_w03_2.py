"""ROW-W03.2: звонок владельца всегда идёт управляемым путём (echo_sync/controlled_host.py, хук w3-integ п.14; fallback A1 п.15; гейт A8-И п.17).

Красный до правки кода: в echo_sync.controlled_host ещё нет w3_integ / a1_fallback / route_via_controlled_host /
ControlledPathNotActive / check_a8i — импорт падает, нужное поведение отсутствует.
Зелёный после: (a) флаг off -> ControlledPathNotActive и медиа не размещено; (b) A1 мимо controlled пути -> fallback
возвращает маршрут с host='controlled_host'; в отчёте присутствует факт 'owner_call_path=controlled'.

Проверяется через настоящий код проекта (импорт из echo_sync.controlled_host), не через заглушки функций.
"""
import os

import pytest

from echo_sync.controlled_host import (
    ControlledPathNotActive,
    a1_fallback,
    check_a8i,
    route_via_controlled_host,
    w3_integ,
)

# Имя env-переменной отпечатка процесса, из которой assert_controlled_media_on() читает runtime-флаг
# controlled_media_enabled (карточка: «from the process fingerprint env, not from a stale file»).
CONTROLLED_MEDIA_ENV = 'CONTROLLED_MEDIA_ENABLED'


class _Ctx:
    """Контекст одного открытия вызова: флаг из env процесса, отметки достигнутых стадий, счётчик медиа, отчёт фактов, маршрут.

    Duck-typed аргумент реальных w3_integ / a1_fallback (карточка: ``def w3_integ(ctx):``). Это аргумент теста, а не заглушка
    функций проекта — сами функции импортируются из echo_sync.controlled_host.
    """

    def __init__(self):
        self.media_placed = 0
        self._reached = set()
        self._flags = {}
        self.report = []
        self.route = None

    def flag(self, name):
        if name in self._flags:
            return self._flags[name]
        if name == 'controlled_media_enabled':
            return os.environ.get(CONTROLLED_MEDIA_ENV) == '1'
        return False

    def set_flag(self, name, value):
        self._flags[name] = value

    def reach(self, name):
        self._reached.add(name)

    def reached(self, name):
        return name in self._reached

    def place_media(self):
        self.media_placed += 1
        self.reach('controlled')

    def emit(self, fact):
        self.report.append(fact)


@pytest.fixture
def ctx():
    return _Ctx()


@pytest.fixture(autouse=True)
def _controlled_media_env_clean(monkeypatch):
    """Флаг читается из env процесса: каждый случай сам решает, включён ли он; после — убираем за собой."""
    monkeypatch.delenv(CONTROLLED_MEDIA_ENV, raising=False)
    yield
    monkeypatch.delenv(CONTROLLED_MEDIA_ENV, raising=False)


def test_owner_call_flag_off_raises_and_no_media(ctx):
    """(a) controlled_media_enabled=False -> вызов w3_integ поднимает ControlledPathNotActive, медиа не размещено."""
    assert ctx.flag('controlled_media_enabled') is False
    with pytest.raises(ControlledPathNotActive):
        w3_integ(ctx)
    assert ctx.media_placed == 0
    assert not any('owner_call_path=controlled' in str(fact) for fact in ctx.report)


def test_owner_call_flag_on_places_media_and_emits_fact(ctx, monkeypatch):
    """Флаг включён (env процесса): w3_integ размещает медиа и пишет факт 'owner_call_path=controlled' в отчёт (п.4)."""
    monkeypatch.setenv(CONTROLLED_MEDIA_ENV, '1')
    assert ctx.flag('controlled_media_enabled') is True
    w3_integ(ctx)
    assert ctx.media_placed == 1
    assert ctx.reached('controlled')
    assert any('owner_call_path=controlled' in str(fact) for fact in ctx.report)


def test_a1_fallback_routes_via_controlled_host_when_missed(ctx):
    """(b) A1 не дошёл до controlled пути -> a1_fallback возвращает маршрут с host='controlled_host' (route_via_controlled_host)."""
    assert ctx.reached('controlled') is False
    route = a1_fallback(ctx)
    assert route is not None
    assert getattr(route, 'host', None) == 'controlled_host'


def test_route_via_controlled_host_returns_controlled_route(ctx):
    """п.2: сам fallback route_via_controlled_host(ctx) даёт маршрут управляемого хоста."""
    route = route_via_controlled_host(ctx)
    assert getattr(route, 'host', None) == 'controlled_host'


def test_a1_fallback_passthrough_when_already_controlled(ctx):
    """A1 уже на controlled пути -> a1_fallback не подменяет маршрут (возвращает контекст)."""
    ctx.reach('controlled')
    result = a1_fallback(ctx)
    assert result is ctx


def test_pre_deploy_gate_check_a8i_queries_node_17():
    """п.3: гейт pre-deploy check_a8i существует и запрашивает состояние узла 17 (возвращает bool; False блокирует deploy)."""
    result = check_a8i(node=17)
    assert isinstance(result, bool)
