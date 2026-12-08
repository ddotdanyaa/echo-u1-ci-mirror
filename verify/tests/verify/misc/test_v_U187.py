"""V U187 (backlog row 1844): пароли и секреты не оставлять в репозитории и в сдаваемых файлах; аудит находит их до слияния.

Приёмка: «gitleaks v8.30.1 в Actions зеркала: 10 находок generic-api-key в дереве claude/one; push_github.sh проверяет 5 шаблонов,
gitleaks перед push нет». Разбор 4 файлов (echo_cloud.py, ear_sherpa.py, host_patch.py, fast_text.py) не закончен. Состояние: облачный
сканер (``.echo.echo_cloud`` — то, что в Actions зеркала нашло 10 находок) классы секретов ловит, а pre-push guard (``echo_sync.push_guard``
— то, что проверяет шаблоны перед push) обязан ловить те же классы: github-token (ghp_), sk-key, bearer, aws (AKIA/ASIA), jwt, форму
``key: value`` (двоеточие, как в неразобранных файлах). Иначе секрет уходит в cleartext перед push — что приёмка запрещает.

Тест гонит НАСТОЯЩИЕ модули продукта: облачный сканер ``.echo.echo_cloud.scan_text`` (реальные regex зеркала) и pre-push guard
``echo_sync.push_guard.scan`` (реальные regex продукта) на строках-образцах тех классов и проверяет поведение из приёмки: значение
секрета в строке, отданной pre-push guard, заменено на PLACEHOLDER и сырое значение не утекает; облачный сканер при этом класс находит
(разрыв «сканер находит, перед push — нет» приёмки). Красный сейчас: push_guard ловит только форму ``key=value`` с известным ключевым
словом, а голые токены (ghp_…, sk-…, Bearer …, AKIA…, jwt) и форму ``key: value`` оставляет как есть — assert на отсутствие утечки
падает (AssertionError). Не гоняется на ноутбуке.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / '.echo'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '..' / 'tests'))

from echo_sync import push_guard as PG  # noqa: E402  — the real pre-push pattern guard the acceptance names
import echo_cloud as EC  # noqa: E402  — the real mirror scanner whose classes the pre-push guard must also catch


# Representative lines for the secret classes the mirror's scanner (.echo.echo_cloud) and gitleaks generic-api-key catch in the tree.
# The exact value never matters; only that the guard does not let it through in cleartext.
CANDIDATE_LINES = [
    ('github-token-bare', 'ghp_abc123def45678901234567890'),
    ('sk-key-bare', 'sk-abc123def45678901234567890'),
    ('bearer-token', 'Authorization: Bearer abc123def45678901234567890123456'),
    ('aws-key', 'AKIAIOSFODNN7EXAMPLE'),
    ('jwt-bare', 'eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.SflKxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c'),
    ('colon-form', 'token: abc123def45678901234567890abcdef'),
    ('api-key-colon', 'api_key: abc123def45678901234567890abcdef'),
    ('assignment-form', 'password=abc123def45678901234567890'),
]


def _secret_value(line):
    return line.split('=', 1)[-1].split(':', 1)[-1].strip()


# only the classes the real mirror scanner actually flags — the acceptance's "gitleaks в Actions зеркала нашёл 10 находок"
SECRET_LINES = [(name, line) for name, line in CANDIDATE_LINES if EC.scan_text('sample', line)]


def test_the_mirror_scanner_and_the_pre_push_guard_cover_the_same_classes():
    """Приёмка: «gitleaks в Actions зеркала нашёл 10 находок, а перед push шаблоны не проверяются» — классы, которые облачный
    сканер зеркала помечает, pre-push guard обязан маскировать. Пустой список означал бы, что сканер ничего не видит — это тоже
    дефект (сканер не ловит классы приёмки)."""
    assert SECRET_LINES, 'U187: the real mirror scanner flagged none of the secret classes — the scanner itself does not see them'


@pytest.mark.parametrize('name,line', SECRET_LINES)
def test_pre_push_guard_redacts_the_secret_classes_the_cloud_scanner_catches(name, line):
    """Приёмка: «gitleaks перед push» — pre-push guard обязан ловить те же классы секретов, что облачный сканер/gitleaks.
    Сырое значение не должно уйти в cleartext: значение обязано быть заменено на PLACEHOLDER."""
    secret_value = _secret_value(line)
    out = PG.scan(line)
    assert PG.PLACEHOLDER in out, 'U187: pre-push guard left a %s in cleartext (no placeholder): %r' % (name, out)
    assert secret_value not in out, 'U187: the raw %s value leaked through the pre-push guard: %r' % (name, out)


@pytest.mark.parametrize('name,line', SECRET_LINES)
def test_no_cleartext_secret_reaches_the_pre_push_guard_output(name, line):
    """Приёмка: «пароли и секреты не оставлять в репозитории» — строка, которую pre-push guard отдаёт для push, не должна
    содержать сырое значение секрета (иначе он уходит в репозиторий в cleartext)."""
    secret_value = _secret_value(line)
    out = PG.scan(line)
    assert secret_value not in out, 'U187: cleartext secret reached the pre-push guard output for %s: %r' % (name, out)
    assert PG.PLACEHOLDER in out, 'U187: pre-push guard did not mask %s at all: %r' % (name, out)
