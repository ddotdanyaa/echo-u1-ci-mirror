"""R31-1: тест-ловушка с третьей подменой стенда.

Строка бэклога: «Замок К25 закрывает только две известные подмены Stand; третья утечёт снова».
``Stand`` (``tools.replay.stand``) подменяет ``helpers_s6_state.host_kwargs`` и
``echo_sync.fast_text.threading`` — их он запоминает в ``self._original`` и возвращает в ``close()``.
Но через ``World`` он подменяет и ``echo_sync.native_media_socket.time`` / ``asyncio`` — их
``Stand`` не запоминает и не возвращает: третью подмену закрывает только ``World.close()``, а если
``close()`` не вызван (тест упал до уборки), страховка conftest возвращает лишь две известные.

Тест гонит НАСТОЯЩИЙ стенд и проверяет ПОВЕДЕНИЕ: ``Stand.close()`` обязан вернуть ВСЕ подмены,
включая третью, даже когда ``World.close()`` не сработал. Красный: ``_original`` хранит только две
подмены, и после ``close()`` третья (native_media_socket.time / asyncio) остаётся подменённой.
"""
import helpers_s6_state as S
from echo_sync import fast_text as FT
from echo_sync import native_media_socket as _nms
from tools.replay.stand import Stand


def test_the_stand_close_restores_the_third_substitution_even_if_world_close_fails():
    """'готово, когда': стенд возвращает третью подмену сам, не полагаясь на World.close().
    Поведение: после ``Stand.close()`` модули time/asyncio в native_media_socket — те же объекты,
    что до стенда, даже если ``World.close()`` сломан. Красный: стенд не запоминает третью подмену,
    и после ``close()`` (с поломанным World.close) _nms.time/_nms.asyncio остаются подменёнными."""
    before = (S.host_kwargs, FT.threading, _nms.time, _nms.asyncio)

    stand = Stand(0, length=0.1)

    try:
        # стенд обязан помнить все три подмены, не только две известные
        assert len(stand._original) == 4, (
            f'Stand._original хранит {len(stand._original)} элемента, ожидалось 4: '
            f'третья подмена (nms.time/nms.asyncio) не запомянута'
        )

        # ломаем World.close, чтобы проверить, что сам Stand возвращает третью подмену
        stand.w.close = lambda: None
        stand.close()

        assert S.host_kwargs is before[0], 'host_kwargs не возвращён Stand.close()'
        assert FT.threading is before[1], 'FT.threading не возвращён Stand.close()'
        assert _nms.time is before[2], (
            f'Stand.close() не вернул _nms.time: {type(_nms.time).__name__} вместо модуля time'
        )
        assert _nms.asyncio is before[3], (
            f'Stand.close() не вернул _nms.asyncio: {type(_nms.asyncio).__name__} вместо модуля asyncio'
        )
    finally:
        # страховка: вернуть третью подмену, если стенд её не закрыл
        _nms.time, _nms.asyncio = before[2], before[3]
        S.host_kwargs = before[0]
        FT.threading = before[1]
