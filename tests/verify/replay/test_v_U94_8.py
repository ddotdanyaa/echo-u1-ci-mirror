"""U94.8: тень шлюза (own_voice_guard='shadow') включается только в инструменте повтора, не в настройках сервера.

Строка бэклога: BACKLOG_ECHO.md:1744. ID: U94.8. Приоритет: P2.
Задача: М8: убрать решающие режимы, предварительно записав живое значение. Тень шлюза включать только внутри
инструмента повтора, не в настройках сервера. Новых выключателей не вводить.

Приёмка («Готово, когда»): 69 из 122 ключей DEFAULTS on/off/bool/shadow (5 shadow); повтор на живом профиле равен базе;
scripts/flag_census.py показывает меньше решающих режимов; ветки «тени» удалены.

Тест гонит НАСТОЯЩИЙ стенд (tools.replay.stand.Stand — настоящий ControlledMedia, NativeMediaSocket, ShadowEar,
FastText на инжектированных часах) и проверяет ПОВЕДЕНИЕ из приёмки:

1) инструмент повтора явно объявляет тень в своём профиле — ``profile_of`` возвращает ``own_voice_guard='shadow'``
   (тень включается намеренно в инструменте повтора, а не падает с потолка DEFAULTS);
2) поведение: даже когда серверный DEFAULTS переключён на ``'drop'`` (тень не в настройках сервера),
   контроллер стенда продолжает работать в режиме ``shadow`` — потому что инструмент повтора несёт тень
   в своём профиле, а не полагается на умолчание сервера. Это и есть «тень включать только внутри инструмента повтора».

Красный: ``profile_of`` не возвращает ``own_voice_guard`` — первый assert падает; при DEFAULTS=drop контроллер
стенда получает ``'drop'`` (второй assert падает). Оба падают на AssertionError, не на ImportError/NameError.
Зелёный: добавить ``'own_voice_guard': 'shadow'`` в ``profile_of`` (tools/replay/stand.py) и ``'own_voice_guard'``
в ``CONTROLLER_KEYS`` (echo_sync/settings.py), чтобы ключ доходил из профиля до контроллера.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT))

from tools.replay import stand as S                                       # noqa: E402
from echo_sync.settings import DEFAULTS                                   # noqa: E402


def test_replay_tool_explicitly_carries_shadow():
    """'готово, когда': инструмент повтора явно несёт own_voice_guard='shadow' в профиле.
    profile_of возвращает словарь профиля стенда; наличие ключа означает, что тень включается
    намеренно в инструменте повтора, а не приходит из серверного DEFAULTS."""
    p = S.profile_of(0)
    assert 'own_voice_guard' in p, (
        "инструмент повтора не объявляет own_voice_guard в профиле — "
        "тень не включена явно, а полагается на умолчание сервера"
    )
    assert p['own_voice_guard'] == 'shadow', (
        f"инструмент повтора не включает 'shadow' (получено: {p.get('own_voice_guard')!r})"
    )


def test_stand_controller_stays_shadow_when_server_default_is_drop():
    """'готово, когда': тень шлюза работает в инструменте повтора даже когда сервер по умолчанию 'drop'.
    Если DEFAULTS['own_voice_guard'] переключить на 'drop' (тень не в настройках сервера),
    контроллер стенда (настоящий ControlledMedia) всё равно должен работать в режиме 'shadow' —
    потому что инструмент повтора явно несёт тень в своём профиле. Поведение: стенд принимает
    повторы, столкнувшиеся с собственным голосом (shadow), а не отбрасывает их (drop)."""
    original = DEFAULTS['own_voice_guard']
    DEFAULTS['own_voice_guard'] = 'drop'
    try:
        stand = S.Stand(0, length=1.0)
        try:
            guard = stand.w.controller.own_voice_guard
            assert guard == 'shadow', (
                f"контроллер стенда не в режиме shadow при DEFAULTS=drop (получено: {guard!r}) — "
                "инструмент повтора не включает тень явно, а полагается на серверный DEFAULTS"
            )
        finally:
            stand.close()
    finally:
        DEFAULTS['own_voice_guard'] = original
