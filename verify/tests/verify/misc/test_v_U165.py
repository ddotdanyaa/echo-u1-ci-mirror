"""V U165 (backlog row 1822): the brief names the applied skills.

Acceptance: «в брифе исполнителя перечислены применимые навыки; в сдаче строка "применены: …"».
In product terms: the resolved settings of a call must carry an ``applied_skills`` list naming the
feature flags that are on. The base ``resolve`` returns no such list, so the assertion fails.

Drives the REAL ControlledMedia through the rig ``call`` of ``test_h3_tempo``.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tests.test_h3_tempo import call


def test_the_resolved_settings_name_the_applied_skills(call):
    """Acceptance: the resolved settings must name the applied skills (an ``applied_skills`` list)."""
    rig = call(fast_text='on', local_ear='act', warm_start='on', quick_math='on', two_witnesses='on', ear_lookup='on', prompt_tempo='ear')
    applied = rig.settings.get('applied_skills')
    assert applied is not None, 'U165: the resolved settings do not name the applied skills (no applied_skills key)'
    assert isinstance(applied, list), f'U165: applied_skills must be a list, got {type(applied)}'
    rig.close()
