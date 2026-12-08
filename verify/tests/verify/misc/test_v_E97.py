import json
import pytest
from echo_sync.content_policy import CallContext, build_instructions, load_call_context
from echo_sync.fast_text import BRAIN_POLICY

SUBJECT = 'ОП.09 Основы'
STYLE = 'простыми словами, коротко'

def test_profile_strips_subject_and_style(tmp_path):
    """Acceptance: subject and style must be stripped from the profile to c14 baseline."""
    home = tmp_path / 'profile'
    home.mkdir()
    materials = home / 'materials'
    materials.mkdir()
    (materials / 'echo_settings.json').write_text(
        json.dumps({'subject': SUBJECT, 'style': STYLE}),
        encoding='utf-8',
    )
    
    ctx = load_call_context(str(home))
    assert ctx.subject == '', f'Subject should be empty, but got {ctx.subject}'
    assert ctx.style == '', f'Style should be empty, but got {ctx.style}'

def test_brain_instructions_do_not_contain_subject_or_style(tmp_path):
    """Acceptance: subject and style must not reach BRAIN instructions."""
    home = tmp_path / 'profile'
    home.mkdir()
    materials = home / 'materials'
    materials.mkdir()
    (materials / 'echo_settings.json').write_text(
        json.dumps({'subject': SUBJECT, 'style': STYLE}),
        encoding='utf-8',
    )
    
    ctx = load_call_context(str(home))
    instructions = build_instructions(ctx, BRAIN_POLICY)
    
    assert 'коротко' not in instructions, 'BRAIN instructions contain "коротко"'
    assert SUBJECT not in instructions, f'BRAIN instructions contain subject {SUBJECT}'
