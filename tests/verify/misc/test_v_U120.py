"""V U120 (backlog row 1777): единая сборка — одна команда выкладки, одна отката, откат проверен вне звонка, время названо.

Приёмка: «Сделать одну команду выкладки и одну отката, откат проверить вне звонка и назвать время». Состояние: одна команда
выкладывает сборку, одна возвращает прежнюю; откат проверен вне звонка, время названо.

Тест гонит НАСТОЯЩИЙ хост — ``echo_sync.release.handle`` (тот же обработчик, что serve отдаёт на /api/echo/release) —
через реальный запрос с ``strict_version``, и проверяет поведение из приёмки: несовпадение SHA вызывает откат, откат
можно проверить ВНЕ звонка (по состоянию объекта ``release.rollback`` после того, как handle вернулся), откат называет
время (момент, когда он произошёл), и команда отката — одна: ``release.rollback`` — вызываемая команда, а не объект
с флагом, который надо дёргать руками.

Красный на текущем коде: ``release.rollback`` — экземпляр ``_Rollback`` без ``__call__`` (не команда, а объект с
атрибутом ``called``, который ``deploy_with_strict_version`` дёргает напрямую), и никакого времени откат не записывает.
"""
import json
import time
from pathlib import Path

import pytest

from echo_sync import release as rel


@pytest.fixture
def deployed_sha(tmp_path):
    f = tmp_path / 'deployed.sha'
    f.write_text('old-sha-1111111111ab\n', encoding='utf-8')
    return f


@pytest.fixture
def serve_start(tmp_path):
    f = tmp_path / 'serve_start.txt'
    f.write_text('2026-12-06T13:05:00\n', encoding='utf-8')
    return f


@pytest.fixture(autouse=True)
def _fresh_rollback(monkeypatch):
    """Each test gets a fresh rollback tracker (the module global is shared)."""
    rb = rel._Rollback()
    monkeypatch.setattr(rel, 'rollback', rb)
    yield rb


def _call_handle(monkeypatch, sha_file, start_file, query_string=''):
    monkeypatch.setattr(rel, 'SHA_FILE', str(sha_file))
    monkeypatch.setattr(rel, 'START_FILE', str(start_file))
    environ = {'REQUEST_METHOD': 'GET', 'PATH_INFO': '/api/echo/release', 'QUERY_STRING': query_string}
    status = []

    def start_response(s, h):
        status.append(s)

    body = b''.join(rel.handle(environ, start_response))
    return status[0] if status else '500 Internal Server Error', body


def test_a_strict_version_mismatch_triggers_the_rollback_outside_the_call(tmp_path, monkeypatch, deployed_sha, serve_start, _fresh_rollback):
    """Acceptance: «откат проверить вне звонка» — after the release handler returns (outside the call), the rollback
    tracker must show that the deploy was rolled back. The handler is the real ``release.handle`` (the host's own route);
    the check after it returns is the verification outside the call."""
    status, body = _call_handle(monkeypatch, deployed_sha, serve_start, 'strict_version=new-sha-2222222222ba')
    assert rel.rollback.called is True, 'the strict-version mismatch did not trigger the rollback'


def test_the_rollback_is_one_callable_command(tmp_path, monkeypatch, deployed_sha, serve_start, _fresh_rollback):
    """Acceptance: «одна команда отката» — ``release.rollback`` must be a single callable command: calling it performs the
    rollback and records that it happened. On the base ``rollback`` is a plain object (no ``__call__``); the deploy code
    flips ``rollback.called`` by hand instead of calling the command."""
    assert callable(rel.rollback), 'release.rollback is not callable: there is no one-command rollback'
    # calling the command must record that the rollback happened
    rel.rollback()
    assert rel.rollback.called is True, 'calling the rollback command did not record that the rollback happened'


def test_the_rollback_names_the_time_it_happened(tmp_path, monkeypatch, deployed_sha, serve_start, _fresh_rollback):
    """Acceptance: «назвать время» — the rollback must record WHEN it happened (a time the verification outside the call can
    read). On the base the rollback records only ``called`` (a bool), no time at all."""
    _call_handle(monkeypatch, deployed_sha, serve_start, 'strict_version=new-sha-2222222222ba')
    assert rel.rollback.called is True, 'the rollback was not triggered'
    when = getattr(rel.rollback, 'time', None)
    assert when is not None, 'the rollback did not name a time (no "time" attribute on the rollback tracker)'
    assert isinstance(when, (int, float)) and when > 0, f'the rollback time {when!r} is not a positive number'


def test_the_deploy_command_is_one_callable_too(tmp_path, monkeypatch, deployed_sha, serve_start):
    """Acceptance: «одна команда выкладки» — the deploy must be one callable command (``deploy_with_strict_version``).
    It must return a truthy value on match and a falsy value on mismatch (the deploy outcome), so the caller can act."""
    sha_file = deployed_sha
    monkeypatch.setattr(rel, 'SHA_FILE', str(sha_file))
    # match: the deployed file holds the same SHA → deploy succeeds, no rollback
    rb = rel._Rollback()
    monkeypatch.setattr(rel, 'rollback', rb)
    ok = rel.deploy_with_strict_version('old-sha-1111111111ab', rb)
    assert ok is True, 'deploy_with_strict_version returned falsy on a matching SHA'
    assert rb.called is False, 'the matching deploy triggered a rollback'
    # mismatch: the deployed SHA differs → deploy fails, rollback is triggered
    rb2 = rel._Rollback()
    monkeypatch.setattr(rel, 'rollback', rb2)
    ok = rel.deploy_with_strict_version('new-sha-2222222222ba', rb2)
    assert ok is False, 'deploy_with_strict_version returned truthy on a mismatched SHA'
    assert rb2.called is True, 'the mismatched deploy did not trigger the rollback'
