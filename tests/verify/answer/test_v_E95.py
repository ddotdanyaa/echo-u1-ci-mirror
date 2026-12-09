"""V4 E95: The lead and the BRAIN answer are one (no repetition)."""
from answer_kit import call, texts
from test_h5_live import asked, cloud

def test_lead_and_brain_answer_are_one_without_repetition(call):
    """The model should not repeat the lead in its answer."""
    rig = call(fast_text='on')
    asked(rig, 'Что такое инфляция')
    
    # Trigger lead mechanism
    rig.pump(0.5)
    
    # Assert lead is present
    assert any('Инфляция —' in t for t in texts(rig)), f"Lead not cued: {texts(rig)}"
    
    # Provide model answer
    rig.job_says(0, 'Инфляция — это обесценивание денег.')
    rig.job_ends(0)
    rig.pump(0.5)
    
    # Check if lead is repeated
    output = " ".join(texts(rig))
    assert output.count('Инфляция —') == 1, f"Lead repeated: {texts(rig)}"
