"""E871: the replay stand (tools/replay/stand.py) builds the controller WITH ``settings=controller_settings(profile)``,
so ``ear_job`` is alive in a replay. The stand currently passes ``settings=controller_settings(resolve_settings(None))``
(default profile) instead of the stand's profile; ``ear_job='on'`` never reaches the controller.

Приёмка: при профиле с ``ear_job='on'`` контроллер стенда получает ``settings['ear_job'] == 'on'``.

Тест гонит настоящий ControlledMedia через Stand и проверяет, что настройки профиля дошли до контроллера.
Красный: контроллер построен с настройками по умолчанию (ear_job='off'), assert падает на AssertionError.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))

from tools.replay import stand as A
from tools.replay import first_clock as F


def test_stand_passes_ear_job_to_controller():
    """'готово, когда': Stand(profile={'ear_job': 'on'}) строит контроллер с settings['ear_job'] == 'on'.
    Сейчас Stand вызывает host_kwargs() -> settings=controller_settings(resolve_settings(None)),
    то есть всегда дефолтный профиль. ear_job='on' из профиля стенда теряется.
    Исправление в одну строку в tools/replay/stand.py: добавить 'settings': controller_settings(self.profile)
    в патч S.host_kwargs.
    """
    profile = {**F.candidate(), 'ear_job': 'on'}
    stand = A.Stand(1, profile=dict(profile), length=5.0)
    try:
        controller = stand.w.controller
        # Контроллер должен получить ear_job='on' из профиля стенда
        assert (controller.settings or {}).get('ear_job') == 'on', (
            f"E871: контроллер построен без ear_job из профиля стенда. "
            f"settings={sorted((controller.settings or {}).keys())[:10]}"
        )
    finally:
        stand.close()
