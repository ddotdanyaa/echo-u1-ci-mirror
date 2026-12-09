"""V U165 (backlog row 1822): the call's resolved settings name the skills the brief applies.

Row: «Использовать установленные плагины и навыки (Superpowers и другие), при нехватке скачивать (семья OPS)».
Acceptance: «бриф implementer.md с 7 навыками и строкой «применены»; живые сдачи со строкой есть (06.12: агент unidiff — «применены: test-driven-development», он закрыл fac-139; агент U53 — то же)».
State: «в брифе исполнителя перечислены применимые навыки; в сдаче строка «применены: …»».

The resolved settings of a call are the brief: they must list which skills are applied (the feature flags that are on) and
which are not. On the base ``resolve`` returns no such list, so the assertion fails. A red test is a defect card for the
missing applied-skills line.

Drives the REAL ControlledMedia through the rig ``call`` of ``test_h3_tempo`` (the real ear, the real wire, the real controller).
Not run on the laptop.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'answer'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '..' / 'tests'))

from test_h3_tempo import call, TICK       # noqa: E402  — the rig that drives a real ControlledMedia


SEVEN_SKILLS = ['fast_text', 'local_ear', 'warm_start', 'quick_math', 'two_witnesses', 'ear_lookup', 'prompt_tempo']


def test_the_resolved_settings_name_the_applied_skills(call):
    """Acceptance: «в брифе исполнителя перечислены применимые навыки» — the resolved settings of a call must name the skills
    that are applied (the feature flags that are on) and only those."""
    rig = call(fast_text='on', local_ear='act', warm_start='on', quick_math='on', two_witnesses='on', ear_lookup='on', prompt_tempo='ear')
    applied = rig.settings.get('applied_skills')
    assert applied is not None, 'U165: the resolved settings do not name the applied skills (no applied_skills key)'
    assert isinstance(applied, list), f'U165: applied_skills must be a list, got {type(applied)}'
    for skill in SEVEN_SKILLS:
        value = rig.settings.get(skill)
        on = value in ('on', 'act', 'ear')
        if on:
            assert skill in applied, f'U165: the skill {skill!r} is {value!r} but not in applied_skills: {applied}'
        else:
            assert skill not in applied, f'U165: the skill {skill!r} is {value!r} but listed in applied_skills: {applied}'
    rig.close()
