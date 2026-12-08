"""V6 H31-05: «the controller reads the flag replaces: the provisional refusal is lifted when the real text has come; a refusal is not glued to an answer»."""
from route_kit import LIVE, RIGHT, BAPTISM, asked, call, texts, cloud


def test_a_job_text_that_comes_after_the_refusal_is_the_answer_and_not_glued_to_the_refusal(call):
    rig = call(**{**LIVE, 'tail_guard': 'on'})
    asked(rig, BAPTISM, uid='u1')
    
    # Let the tail guard say the honest refusal (8 s of silence)
    rig.pump(9.0)
    
    said_before = texts(rig)
    assert any('Ответа пока нет' in t for t in said_before), f'the refusal was never said: {said_before}'
    
    # The cloud delivers the real answer after the refusal
    cloud(rig, 'a1', RIGHT)
    rig.pump(1.0)
    
    said = texts(rig)
    assert any('988' in t for t in said), f'the answer never reached the ear: {said}'
    
    glued = [t for t in said if 'Ответа пока нет' in t and '988' in t]
    assert not glued, f'the refusal is glued to the answer: {said}'
