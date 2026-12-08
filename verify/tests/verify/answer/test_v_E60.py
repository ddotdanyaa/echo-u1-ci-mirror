import pytest
from answer_kit import WIDE, call, TICK
from test_h4_ear_first import speaks

# Acceptance E60: the ear prefetch must accept texts even without a question form.

@pytest.fixture
def rig(call):
    """Rig with ear prefetch enabled."""
    r = call(**WIDE)
    # Enable early lookup (ear prefetch)
    r.w.wire.early.enabled = True
    return r

def test_v_E60_non_question_prefetch_accepted(rig):
    """
    Acceptance: «доля принятых заделов».
    The ear's text «курс доллара банка россии» does not have a question form 
    (no question word, no question mark), but it should be accepted for lookup.
    """
    # u1: a phrase without question form
    speaks(rig, 'курс доллара банка россии', turn='u1', announced=1.0, speech=1.5, partial='Курс')
    
    # Wait for the ear feed to settle and trigger lookup
    rig.pump(0.45)
    
    # Check if a lookup was initiated. 
    # In the current code, this is expected to be EMPTY (RED test).
    assert len(rig.w.lookup_calls) > 0, "E60: Non-question ear text should trigger a lookup prefetch"
    
    # Ensure nothing was actually said yet (it's just a prefetch)
    assert rig.said() == []

def test_v_E60_question_vs_non_question_prefetch(rig):
    """
    Acceptance: «доля принятых заделов».
    Both question-form and non-question-form should be accepted.
    """
    # 1. Question form
    speaks(rig, 'какая сегодня погода', turn='u1', announced=1.0, speech=1.2, partial='Какая')
    rig.pump(0.45)
    questions_accepted = len(rig.w.lookup_calls)
    assert questions_accepted >= 1, "Precondition: Question form should be accepted"

    # 2. Non-question form
    speaks(rig, 'котировки акций газпрома', turn='u2', announced=1.0, speech=1.2, partial='Котировки')
    rig.pump(0.45)
    
    # The total number of lookups should increase
    assert len(rig.w.lookup_calls) > questions_accepted, "E60: Non-question ear text should also be accepted for lookup"
