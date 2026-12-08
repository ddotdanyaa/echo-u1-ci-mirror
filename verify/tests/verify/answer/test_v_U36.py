"""V4 U36 (P0, ROOT-3): when ear and cloud numbers disagree, no confident answer is published."""
import pytest
from answer_kit import call
from test_h4_ear_first import EAR_17, EAR_21, FINAL_21, speaks, final

DISAGREE_PAIRS = [
    (EAR_17, 'Статья 21 Налогового кодекса'),
    (EAR_21, 'Статья 17 Налогового кодекса'),
]

@pytest.mark.parametrize('ear_text, cloud_text', DISAGREE_PAIRS)
def test_no_confident_answer_on_disagreement(call, ear_text, cloud_text):
    """When witnesses disagree, the call should not confidently publish one number."""
    rig = call(fast_text='on')
    
    # 1. Ear hears something
    speaks(rig, ear_text, turn='u1', announced=1.0, speech=1.0)
    
    # 2. Cloud provides a final that disagrees with ear
    before = len(rig.said())
    final(rig, turn='u1', text=cloud_text)
    
    # 3. Wait for the engine to process
    rig.pump(5.0)
    
    # Check that no confident answer containing only one of the numbers was published
    new = rig.said()[before:]
    assert new, "U36: Should have said something (re-ask or hedge) after disagreement."
    
    # Check that the output is not a bare confident answer
    # A confident answer would just be the answer text (like "Статья 21...")
    # The requirement says it should be a re-ask or name both (hedge).
    for text in new:
        assert '?' in text or 'или' in text.lower() or 'если' in text.lower(), \
            f"U36: Found a confident answer without hedge/question: {text!r}"
