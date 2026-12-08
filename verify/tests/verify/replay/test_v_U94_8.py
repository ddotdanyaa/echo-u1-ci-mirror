"""U94.8 (М8 mode): убрать решающие режимы из настроек сервера — тень шлюза включается только внутри инструмента повтора.

Строка бэклога: «М8: убрать решающие режимы, предварительно записав живое значение … Тень шлюза включать только внутри
инструмента повтора, не в настройках сервера. Новых выключателей не вводить».
Состояние: «повтор на живом профиле равен базе; scripts/flag_census.py показывает меньше решающих режимов, чем на 13.11;
ветки „тени“ удалены».

Тест гонит НАСТОЯЩИЙ стенд повтора (``tools.replay.stand.Stand`` / ``run`` — настоящий ControlledMedia, NativeMediaSocket,
ShadowEar, FastText на инжектированных часах) и проверяет ПОВЕДЕНИЕ из приёмки:

1) настройки сервера (``echo_sync.settings.DEFAULTS``) не навязывают тень шлюза: ``own_voice_guard`` по умолчанию не
   ``'shadow'`` — сервер не должен решать за звонок, тень включается только по явному требованию (внутри повтора);
2) живой профиль стенда повтора (``profile_of``) явно несёт ``own_voice_guard='shadow'`` — тень включается ВНУТРИ
   инструмента повтора, а не берётся из настроек сервера;
3) поведение: сырой ``ControlledMedia`` на пустом профиле (настройки сервера) строит контроллер без тени (``'drop'``),
   а стенд, прогоняя сид, несёт тень шлюза в своём профиле — тень шлюза живёт только в повторе.

Красный: DEFAULTS всё ещё держит ``own_voice_guard='shadow'`` (настройки сервера навязывают тень), ``profile_of`` не
включает тень явно (нет ключа в профиле), и сырой ``ControlledMedia('')`` получает 'shadow' из DEFAULTS — все
assert'ы падают на AssertionError.
"""
from echo_sync.settings import DEFAULTS, resolve
from echo_sync.controlled_media import ControlledMedia
from tools.replay import stand as S


def test_server_defaults_do_not_impose_the_gateway_shadow():
    """'готово, когда': тень шлюза не живёт в настройках сервера.
    ``DEFAULTS['own_voice_guard']`` не должен быть ``'shadow'`` — сервер по умолчанию не решает за звонок (тень — не
    выключатель, а режим, который включается только внутри повтора). Красный: DEFAULTS всё ещё держит ``'shadow'``."""
    guard = DEFAULTS.get('own_voice_guard')
    assert guard != 'shadow', (
        f'DEFAULTS навязывает тень шлюза: own_voice_guard={guard!r} — сервер не должен решать за звонок; '
        f'тень включается только внутри инструмента повтора'
    )


def test_the_replay_stand_profile_enables_the_shadow_explicitly():
    """'готово, когда': тень шлюза включается только внутри инструмента повтора.
    Живой профиль стенда (``profile_of``) должен явно нести ``own_voice_guard='shadow'`` — стенд включает тень сам,
    а не получает её по наследству от DEFAULTS. Красный: ``profile_of`` возвращает только пять ключей
    (local_ear, prompt_tempo, fast_text, ear_release, quick_math) — ``own_voice_guard`` в профиле отсутствует."""
    profile = S.profile_of(0)
    assert 'own_voice_guard' in profile, (
        f'профиль стенда не включает тень шлюза явно: own_voice_guard отсутствует в {sorted(profile.keys())} — '
        f'тень берётся из DEFAULTS, а не из инструмента повтора'
    )
    assert profile['own_voice_guard'] == 'shadow', (
        f'профиль стенда включает own_voice_guard={profile["own_voice_guard"]!r}, не "shadow" — '
        f'тень шлюза не включена внутри инструмента повтора'
    )


def test_a_server_default_controller_has_no_shadow_the_stand_does():
    """'готово, когда': поведение — тень шлюза живёт только в повторе.
    Сырой ``ControlledMedia('')`` (пустой профиль — настройки сервера) строит контроллер без тени (``own_voice_guard``
    не ``'shadow'``), а стенд повтора на живом профиле несёт тень в профиле — тень шлюза работает внутри повтора.
    Красный: ``ControlledMedia('')`` получает ``'shadow'`` из DEFAULTS — сервер навязывает тень, тень не изолирована."""
    server_cm = ControlledMedia('')
    assert server_cm.own_voice_guard != 'shadow', (
        f'контроллер на настройках сервера имеет own_voice_guard={server_cm.own_voice_guard!r} — '
        f'сервер навязывает тень шлюза; тень должна включаться только внутри инструмента повтора'
    )

    out = S.run(0, length=10.0)
    try:
        stand_guard = out.profile.get('own_voice_guard') or resolve(out.profile).get('own_voice_guard')
        assert stand_guard == 'shadow', (
            f'контроллер стенда не имеет тени шлюза: own_voice_guard={stand_guard!r} — '
            f'тень должна работать внутри повтора'
        )
    finally:
        if hasattr(out, 'close'):
            out.close()
