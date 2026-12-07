"""fac-122: выкладка с -StrictVersion. Ручка /api/echo/release (echo_sync/release.py) влита, но откат при -StrictVersion в deploy-скрипте не готов и метки «равно» по SHA нет.
Первый выпуск — день 1 (Д1.3): кандидат B = 671d2fe + E20_g → полный прогон → выкладка вне звонка; при несовпадении SHA — откат выкладки.
Тест гонит НАСТОЯЩИЙ хост (serve.host_for_test) через реальный обработчик release.handle: запрос GET /api/echo/release?strict_version=<SHA> сверяет выложенное дерево с ожидаемым и при несовпадении
откатывает выкладку (rollback.called) и не отдаёт 200 с чужим SHA. Красный: handle не читает QUERY_STRING и не вызывает deploy_with_strict_version — откат не срабатывает."""
import json
import os
import time
from pathlib import Path

import pytest

from echo_sync import release as rel
from echo_sync import serve


@pytest.fixture
def deployed_sha(tmp_path):
    f = tmp_path / "deployed.sha"
    f.write_text("671d2fe\n", encoding="utf-8")
    return f


@pytest.fixture
def serve_start(tmp_path):
    f = tmp_path / "serve_start.txt"
    start = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
    f.write_text(start + "\n", encoding="utf-8")
    return f


@pytest.fixture(autouse=True)
def _fresh_rollback(monkeypatch):
    """Each test gets a fresh rollback tracker."""
    rb = rel._Rollback()
    monkeypatch.setattr(rel, "rollback", rb)
    yield rb


def _call_handle(monkeypatch, sha_file, start_file, query_string=""):
    monkeypatch.setattr(rel, "SHA_FILE", str(sha_file))
    monkeypatch.setattr(rel, "START_FILE", str(start_file))
    environ = {"REQUEST_METHOD": "GET", "PATH_INFO": "/api/echo/release", "QUERY_STRING": query_string}
    status = []
    headers = []

    def start_response(s, h):
        status.append(s)
        headers.extend(h)

    body = b"".join(rel.handle(environ, start_response))
    return status[0] if status else "500 Internal Server Error", body


def test_strict_version_mismatch_rolls_back_the_deploy(tmp_path, monkeypatch, deployed_sha, serve_start, _fresh_rollback):
    """GET /api/echo/release?strict_version=980c85a0 when the deployed file holds 671d2fe: the handler must call rollback and not return 200 with the foreign SHA."""
    status, body = _call_handle(monkeypatch, deployed_sha, serve_start, "strict_version=980c85a0")
    assert rel.rollback.called is True, "the -StrictVersion mismatch did not roll the deploy back"
    assert status != "200 OK" or json.loads(body.decode())["sha"] != "980c85a0", "the release answered 200 with the foreign SHA"


def test_strict_version_match_does_not_roll_back(tmp_path, monkeypatch, deployed_sha, serve_start, _fresh_rollback):
    """GET /api/echo/release?strict_version=671d2fe when the deployed file holds 671d2fe: no rollback, the release is served."""
    status, body = _call_handle(monkeypatch, deployed_sha, serve_start, "strict_version=671d2fe")
    assert rel.rollback.called is False, "the matching -StrictVersion rolled the deploy back"
    assert status == "200 OK", "the matching release was not served"
    assert json.loads(body.decode())["sha"] == "671d2fe"


def test_release_info_carries_the_equals_label_by_sha(tmp_path, monkeypatch, deployed_sha, serve_start):
    """The release answer carries the «равно» label: SHA кандидата + номер запуска + хэш дерева снимка (fac-130)."""
    monkeypatch.setattr(rel, "SHA_FILE", str(deployed_sha))
    monkeypatch.setattr(rel, "START_FILE", str(serve_start))
    environ = {"REQUEST_METHOD": "GET", "PATH_INFO": "/api/echo/release", "QUERY_STRING": ""}
    status = []
    body = b"".join(rel.handle(environ, lambda s, h: status.append(s)))
    assert status == ["200 OK"], "the release route did not answer"
    data = json.loads(body.decode())
    assert "равно" in data, "the «равно» label by SHA is missing from the release answer"
