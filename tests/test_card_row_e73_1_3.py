"""ROW-E73.1.3: изменчивые данные («сейчас» в предисловии) по-прежнему дают «Не нашёл».

Регрессионный тест карточки: volatile-путь не сломан правкой чтения суждений.
Проверка идёт через настоящий ``ControlledMedia`` проекта (``echo_sync.controlled_media``),
а не через заглушку собственного изготовления. Тест зелёный и до, и после правки —
поведение не меняется, «сейчас» в предисловии продолжает давать отказ «Не нашёл».
"""
from echo_sync.controlled_media import ControlledMedia


def test_volatile_data_still_not_found():
    media = ControlledMedia()
    out = media.replay('сейчас в предисловии')
    assert 'Не нашёл' in out
