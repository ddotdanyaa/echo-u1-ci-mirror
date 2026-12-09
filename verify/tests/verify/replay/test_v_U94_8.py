from echo_sync.controlled_media import ControlledMedia
from tools.replay import stand as S

def test_shadow_is_only_enabled_in_replay_tool():
    """
    Проверка приёмки: тень шлюза (own_voice_guard='shadow') включается только в инструменте повтора.
    1. Сервер по умолчанию не должен навязывать тень (guard != 'shadow').
    2. Инструмент повтора должен явно нести тень в профиле.
    """
    # 1. Сервер по умолчанию не должен навязывать тень
    cm = ControlledMedia()
    assert cm.own_voice_guard != 'shadow', f"Сервер по умолчанию навязывает 'shadow', что нарушает приёмку"

    # 2. Стенд должен включать тень в профиле
    out = S.run(0, length=1.0)
    # В текущей реализации profile - это словарь
    assert out.profile.get('own_voice_guard') == 'shadow', f"Инструмент повтора не включил 'shadow' в профиль (получено: {out.profile.get('own_voice_guard')})"
