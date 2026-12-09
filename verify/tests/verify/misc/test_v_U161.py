"""V U161 (backlog row 1818): чистка автозапуска — 4 мёртвые записи VPN (3 убраны), задача avoVPN требует администратора; Ollama оставить; cua-driver-serve выяснить (семья LAPTOP).

Приёмка: «убрать задачу avoVPN (нужны права администратора)» — владелец убирает задачу avoVPN из планировщика (админ).
Одно поведение: контроллер звонка умеет сказать, что задача avoVPN отсутствует в планировщике.
Красный сейчас: метода ещё нет — заглушка по умолчанию говорит «задача есть», и assert падает на поведении.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'answer'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '..' / 'tests'))

from test_h3_tempo import call       # noqa: E402  — the rig that drives a real ControlledMedia


def test_controlled_media_reports_avo_vpn_task_absent_from_scheduler(call):
    """Приёмка: «убрать задачу avoVPN (нужны права администратора)» — владелец убирает задачу avoVPN из планировщика.
    Контроллер должен уметь сообщить, что задача avoVPN отсутствует в планировщике. Пока метода нет — заглушка по
    умолчанию возвращает True (задача ещё есть), и assert падает на значении, а не на отсутствии метода."""
    rig = call(tempo=None)
    present = getattr(rig.c, 'scheduled_task_present', lambda name: True)('avoVPN')
    assert isinstance(present, bool), f'scheduled_task_present must return a bool, got {type(present)}'
    assert present is False, f'the avoVPN task must be removed from the scheduler (admin), but it is still present'
    rig.close()
