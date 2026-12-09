"""V U161 (backlog row 1818): чистка автозапуска — 4 мёртвые записи VPN (3 убраны), задача avoVPN требует администратора.

Acceptance: «убрать задачу avoVPN (нужны права администратора)» — владелец убирает задачу avoVPN из планировщика (админ).
"""
from pathlib import Path
from echo_sync.controlled_media import ControlledMedia
from echo_sync.settings import resolve


def test_controlled_media_reports_avo_vpn_task_absent_from_scheduler(tmp_path):
    """Acceptance: «убрать задачу avoVPN (нужны права администратора)» — the avoVPN task must be absent from the scheduler."""
    rig = ControlledMedia(tmp_path / '_u161.db', session_id='u161', settings=resolve({'local_ear': 'act'}))
    present = getattr(rig, 'scheduled_task_present', lambda name: True)('avoVPN')
    assert isinstance(present, bool), f'scheduled_task_present must return a bool, got {type(present)}'
    assert present is False, 'the avoVPN task must be removed from the scheduler (admin), but it is still present'
