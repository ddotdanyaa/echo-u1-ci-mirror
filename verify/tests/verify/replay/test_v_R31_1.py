"""R31-1: тест-ловушка с третьей подменой стенда.

Строка бэклога: «Замок К25 закрывает только две известные подмены Stand; третья утечёт снова».
conftest.py:18–31 = ровно stand.py:334–338 — ``_stand_patches_come_back`` запоминает и восстанавливает
``helpers_s6_state.host_kwargs`` и ``echo_sync.fast_text.threading``. Но ``Stand`` (через ``World``)
подменяет и ``echo_sync.native_media_socket.time`` / ``asyncio`` — их ни фикстура, ни ``Stand.close()``
в ``finally`` не возвращают. Третья подмена утекает: после теста, что создал стенд и не закрыл его
(или закрыл с ошибкой), следующий тест видит фейковые часы и asyncio вместо настоящих модулей.

Тест гонит НАСТОЯЩИЙ стенд (``tools.replay.stand.Stand`` — настоящий ControlledMedia, NativeMediaSocket,
ShadowEar, FastText на инжектированных часах) и проверяет ПОВЕДЕНИЕ: после того как стенд отработал
и сработала страховка (восстановлены только две известные подмены), ВСЕ модули должны быть как до —
включая третью подмену. Красный: страховка третью подмену не закрывает, ``_nms.time`` и
``_nms.asyncio`` остаются подменёнными.
"""
import helpers_s6_state as S
from echo_sync import fast_text as FT
from echo_sync import native_media_socket as _nms
from tools.replay.stand import Stand


def _originals():
    """Снимок модулей до стенда: то, что должно вернуться после теста."""
    return {
        'host_kwargs': S.host_kwargs,
        'ft_threading': FT.threading,
        'nms_time': _nms.time,
        'nms_asyncio': _nms.asyncio,
    }


def _conftest_teardown_only(orig):
    """То, что делает autouse-фикстура ``_stand_patches_come_back``: ровно две подмены, не третья."""
    S.host_kwargs = orig['host_kwargs']
    FT.threading = orig['ft_threading']


def test_after_the_stand_all_modules_are_as_before_the_third_substitution_included():
    """'готово, когда': тест-ловушка с третьей подменой. Стенд (настоящий ControlledMedia) отработал,
    страховка вернула две известные подмены — третья (native_media_socket.time / asyncio) тоже должна
    быть на месте. Красный: фикстура третью подмену не закрывает, модули остаются подменёнными."""
    before = _originals()

    stand = Stand(0, length=0.1)       # настоящий стенд: World подменяет _nms.time и _nms.asyncio
    # стенд отработал; close() НЕ вызван — как в тесте, что упал до уборки

    try:
        # сработала страховка conftest (autouse): две подмены возвращены, третья — нет
        _conftest_teardown_only(before)

        assert _nms.time is before['nms_time'], (
            f'третья подмена утекла: _nms.time остался {type(_nms.time).__name__}, '
            f'ожидался модуль time'
        )
        assert _nms.asyncio is before['nms_asyncio'], (
            f'третья подмена утекла: _nms.asyncio остался {type(_nms.asyncio).__name__}, '
            f'ожидался модуль asyncio'
        )
    finally:
        stand.close()                  # убрать за собой, чтобы не запачкать следующие тесты


def test_the_stand_close_restores_the_third_substitution_too():
    """Стенд, закрытый штатно (``Stand.close``), возвращает ВСЕ подмены, включая третью.
    Поведение: после ``close()`` модули time/asyncio — те же объекты, что до стенда."""
    before = _originals()

    stand = Stand(0, length=0.1)
    stand.close()

    assert _nms.time is before['nms_time'], (
        f'Stand.close() не вернул _nms.time: {type(_nms.time).__name__} вместо модуля time'
    )
    assert _nms.asyncio is before['nms_asyncio'], (
        f'Stand.close() не вернул _nms.asyncio: {type(_nms.asyncio).__name__} вместо модуля asyncio'
    )
