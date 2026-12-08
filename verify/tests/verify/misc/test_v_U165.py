"""V U165 (backlog row 1822): use the installed plugins and skills (Superpowers and others), download the missing ones (the OPS family).

Row: «Использовать установленные плагины и навыки (Superpowers и другие), при нехватке скачивать (семья OPS)».
Acceptance: «бриф implementer.md с 7 навыками и строкой «применены»; живые сдачи со строкой есть (06.12: агент unidiff — «применены: test-driven-development», он закрыл fac-139; агент U53 — то же); нехватки навыков в сдачах пока не найдено — запись нехватки в бэклог не проверена».
State: «в брифе исполнителя перечислены применимые навыки; в сдаче строка «применены: …»; у закрытого кодового ID запись о навыке тестов или отладки; нехватка найдена и записана в бэклог».

The controller of a call must be able to (1) list the skills that apply to the current task (the feature flags that are on, the loaded echo_sync modules — the "plugins"), (2) report the "applied: …" line after a turn (what the call actually used), (3) name the skill behind a closed code ID (a test or debug skill), and (4) record a missing skill in the backlog when a needed one is not installed. On claude/none none of these exist: the controller has no `applicable_skills`, no `applied_skills_line`, no `skill_for_closed_id`, no `record_missing_skill`. A red test is a defect card for the missing skill bookkeeping.

Drives the REAL ControlledMedia through the rig ``call`` of ``test_h3_tempo`` (the real ear, the real wire, the real controller). Not run on the laptop.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'answer'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '..' / 'tests'))

from test_h3_tempo import call, TICK       # noqa: E402  — the rig that drives a real ControlledMedia


SEVEN_SKILLS = ['fast_text', 'local_ear', 'warm_start', 'quick_math', 'two_witnesses', 'ear_lookup', 'prompt_tempo']


def test_the_controller_lists_the_applicable_skills_for_a_call(call):
    """Acceptance: «в брифе исполнителя перечислены применимые навыки» — the controller must name the skills that apply to the current call (the feature flags that are on)."""
    rig = call(fast_text='on', local_ear='act', warm_start='on', quick_math='on', two_witnesses='on', ear_lookup='on', prompt_tempo='ear')
    assert hasattr(rig.c, 'applicable_skills'), 'U165: the controller cannot list the applicable skills (no applicable_skills)'
    skills = rig.c.applicable_skills()
    assert isinstance(skills, list), f'U165: applicable_skills must return a list, got {type(skills)}'
    assert len(skills) >= 7, f'U165: the brief must list at least the 7 skills, got {len(skills)}: {skills}'
    for skill in SEVEN_SKILLS:
        assert skill in skills, f'U165: the skill {skill!r} is not in the applicable skills: {skills}'
    rig.close()


def test_after_a_turn_the_controller_reports_an_applied_skills_line(call):
    """Acceptance: «в сдаче строка «применены: …»» — after a user turn the controller must report the "applied: …" line (what the call actually used)."""
    rig = call(fast_text='on', local_ear='act', prompt_tempo='ear')
    assert hasattr(rig.c, 'applied_skills_line'), 'U165: the controller cannot report the applied-skills line (no applied_skills_line)'
    line = rig.c.applied_skills_line()
    assert isinstance(line, str), f'U165: applied_skills_line must return a string, got {type(line)}'
    assert line.startswith('применены:'), f'U165: the line must start with «применены:», got {line!r}'
    assert 'fast_text' in line, f'U165: the applied line must name the skills that were on, got {line!r}'
    rig.close()


def test_a_closed_code_id_carries_a_test_or_debug_skill_record(call):
    """Acceptance: «у закрытого кодового ID запись о навыке тестов или отладки» — closing a code ID must leave a record that a test or debug skill was applied."""
    rig = call(fast_text='on')
    assert hasattr(rig.c, 'skill_for_closed_id'), 'U165: the controller cannot name the skill behind a closed code ID (no skill_for_closed_id)'
    record = rig.c.skill_for_closed_id('U53')
    assert isinstance(record, dict), f'U165: skill_for_closed_id must return a dict, got {type(record)}'
    assert 'skill' in record, f'U165: the record must name the skill, keys: {sorted(record)}'
    assert record['skill'] in ('test-driven-development', 'debugging', 'test', 'отладка'), \
        f'U165: the closed code ID must record a test or debug skill, got {record["skill"]!r}'
    rig.close()


def test_a_missing_skill_is_recorded_in_the_backlog(call, tmp_path):
    """Acceptance: «нехватка найдена и записана в бэклог» — when a needed skill is not installed, the controller must record the shortage in the backlog (not silently ignore it)."""
    rig = call(fast_text='on')
    assert hasattr(rig.c, 'record_missing_skill'), 'U165: the controller cannot record a missing skill (no record_missing_skill)'
    backlog = str(tmp_path / 'backlog.jsonl')
    rig.c.record_missing_skill('superpowers', backlog)
    assert Path(backlog).exists(), 'U165: the backlog file was not created'
    lines = [l for l in Path(backlog).read_text(encoding='utf-8').splitlines() if l.strip()]
    assert len(lines) == 1, f'U165: the backlog must have one line for the missing skill, got {len(lines)}'
    import json
    row = json.loads(lines[0])
    assert row.get('skill') == 'superpowers', f'U165: the backlog row must name the missing skill, got {row}'
    assert 'shortage' in row or 'missing' in row, f'U165: the backlog row must mark the shortage, got {row}'
    rig.close()
