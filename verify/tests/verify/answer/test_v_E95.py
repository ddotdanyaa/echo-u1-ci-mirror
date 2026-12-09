"""V5 E95: The lead is cleared on a new question."""
from answer_kit import call, texts
from test_h5_live import asked
import pytest

def test_lead_cleared_on_new_question(call):
    # Using lead_cue='on' directly as an argument to the call fixture
    rig = call(lead_cue='on', fast_text='on')
    
    # 1. Ask a question
    asked(rig, 'Что такое инфляция')
    rig.pump(1.0)
    
    # 2. Verify lead is present
    # Lead: "Инфляция —"
    assert any('Инфляция —' in t for t in texts(rig)), f"Lead missing: {texts(rig)}"
    
    # 3. Ask a new question to trigger clearing of the lead
    asked(rig, 'А что такое курс валют')
    rig.pump(1.0)
    
    # 4. Verify old lead is gone
    current_texts = texts(rig)
    assert 'Инфляция —' not in "".join(current_texts), f"Lead from first question still present: {current_texts}"
