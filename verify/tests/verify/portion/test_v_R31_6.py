import pytest
from portion_kit import call, utter, LIVE_RULES

def test_repeat_last_two_words(call):
    # 'call' is a fixture that returns a function to create a rig
    rig = call(**LIVE_RULES)
    
    # Utter a sentence
    utter(rig, "Это тестовая фраза для проверки.")
    rig.pump(1.0)
    
    # Utter the landmark command
    utter(rig, "повтори последние два слова")
    rig.pump(2.0)
    
    # Verify the behavior
    # We expect the last two words "для проверки." to be repeated in the cues
    cues = [c.text for c in rig.cues() if c.text]
    assert "для проверки." in cues, f"Expected 'для проверки.' in cues, but got {cues}"
