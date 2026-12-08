"""V U03-03 (строка бэклога 1902, этап «А учёт»): один файл «готово к звонку» перед репетицией — версия, профиль, сервер, туннель, ready ≤5 с одной командой.

Приёмка: «исход в карте, проверка по таблице U04». То, что из приёмки реально проверяется кодом: команда готовности
(на сегодня это GET /api/echo/release, состояние строки: «команды „готово к звонку“ на вершине нет (есть /api/echo/release)»)
обязана вернуть не только версию (sha) и время старта, но и готовность (ready) с порогом 5 секунд — «ready ≤5 с».
Сейчас ``release_info`` возвращает ровно два ключа (sha, started_at) и ни одного слова о звонке («Exactly these two keys;
no call words»), а порог «ready ≤5 с» нигде не проверяется. Тест гоняет настоящие ``release_info`` и WSGI-обработчик
``echo_sync.release.handle`` (реальный код хоста, не заглушка) и проверяет поведение из приёмки: ответ команды «готово
к звонку» несёт признак готовности и её соблюдение порога 5 с. Красный на assert поведения: ни того, ни другого в ответе нет.
Не гоняется на ноутбуке.
"""
import json

from echo_sync.build_info import release_info
from echo_sync.release import handle


def _call_handle():
    """Call the real WSGI handler of /api/echo/release and return the parsed JSON body."""
    status = {}

    def start_response(s, headers):
        status['code'] = s

    body = b''.join(handle({'REQUEST_METHOD': 'GET', 'QUERY_STRING': ''}, start_response))
    return json.loads(body.decode('utf-8'))


def test_the_release_command_reports_ready_for_call_within_five_seconds():
    """The single «готово к звонку» command must report readiness and its 5-second bound, not only the version sha and start time."""
    info = release_info()
    assert 'ready' in info, "the ready-for-call command must report 'ready', not only sha/started_at: %r" % info
    assert info.get('ready') is True or isinstance(info.get('ready_s'), (int, float)), "the 'ready' field must say the call is ready: %r" % info
    ready_s = info.get('ready_s')
    assert ready_s is not None, "the ready-for-call command must report ready_s to check the 5 s bound"
    assert ready_s <= 5, "ready must be within 5 seconds: got %s" % ready_s


def test_the_release_endpoint_body_carries_the_ready_answer():
    """The /api/echo/release endpoint (the command that exists) must answer with readiness, not only sha/started_at/«равно»."""
    body = _call_handle()
    assert 'ready' in body, "the release endpoint must answer 'ready' for the call: %r" % body
    assert body.get('ready') is True, "the endpoint must say the call is ready: %r" % body
