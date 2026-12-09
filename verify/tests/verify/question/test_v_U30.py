import pytest
from question_kit import call, TICK
from test_h4_ear_first import speaks

def test_the_ear_accepts_misheard_question_word(call):
    """The ear accepts a question even if the interrogative word is wrong, if the rest of the question matches the bank."""
    # U30: Пускать в банк утверждение без вопросительного слова, когда остальные слова точно совпадают с записью банка.
    rig = call(fast_text='on', ear_release='on')
    
    # User says "кто такое плотность", but ear hears "кто такое плотность" or something slightly off.
    # The key is that "плотность" (the core of the question) is present.
    # The example from backlog: "то платит ндфл" instead of "Кто платит НДФЛ".
    
    speaks(rig, 'то платит ндфл', speech=1.0, turn='u1', announced=0.5)
    rig.pump(TICK * 10)
    
    # The ear should have triggered a job.
    assert len(rig.fake.runs) > 0, "U30: The ear should have triggered a job for misheard 'то платит ндфл'"
    
    # And the job should be about the question from the bank.
    # The actual question text in the job might vary depending on how it's implemented.
    # But it must at least contain the main topic.
    job_q = rig.fake.run(0).question
    assert "платит ндфл" in job_q.lower(), f"U30: The job question {job_q!r} should contain 'платит ндфл'"
