"""V4 U94.10: an old waiting portion (age > 45 s) makes a short weak question strong - the listener asks again, it must be heard."""
from kind_a_kit import LIVE_RULES, mark, said_to_the_room, sounded_since
from test_h3_tempo import call
import pytest

def test_U94_10_old_portion_makes_short_question_strong(call):
    """
    If a portion waits for a long time (> 45s), a short question that is 
    normally ignored (weak) should be promoted to strong (QUESTION).
    """
    rig = call(**LIVE_RULES)
    
    # 1. Setup: establish a waiting portion
    said_to_the_room(rig, 'u1', 'скажи когда прийти')
    rig.pump(60) # Wait > 45s to make the portion "old"
    
    before = mark(rig)
    
    # 2. Action: ask a short question that is normally 'weak' (1 word)
    said_to_the_room(rig, 'u2', 'почему')
    rig.pump(2)
    
    # 3. Assertion:
    # On current code, this is silent (weak_question_ignored).
    # The requirement is that it must be treated as a strong question.
    # We check if a job was initiated or if the question was answered.
    sounds = sounded_since(rig, before)
    assert any('ответ' in s.casefold() or 'почему' in s.casefold() for s in sounds), \
           f"U94.10: Short question was ignored, expected QUESTION behavior. Sounds: {sounds}"
