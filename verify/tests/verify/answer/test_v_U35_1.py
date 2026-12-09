import pytest
from answer_kit import LIVE, TICK, asked, call, cloud, texts
from test_h5_live import fails

def test_substantive_answer_to_long_request_reaches_ear(call):
    """(a) Rule h29/h31 _talk_no_question must not erase answer to long request without question word."""
    rig = call(**LIVE)
    asked(rig, 'ну вот хочу узнать срок уплаты налога на имущество организаций за прошлый год по общей системе налогообложения')
    # Providing a substantive answer from the cloud
    expected = 'Срок уплаты налога на имущество — не позднее двадцать восьмого февраля.'
    cloud(rig, 'a1', expected)
    rig.pump(TICK * 5)
    
    spoken = ' '.join(texts(rig))
    assert 'двадцать восьмого' in spoken, f"U35.1(a): substantive answer missing or erased. Spoken: {spoken}"

def test_refusal_does_not_close_answered_question(call):
    """(b) A single model refusal must not close a question if the cloud has already answered."""
    rig = call(**LIVE)
    asked(rig, 'Когда платить налог на имущество')
    rig.pump(TICK)
    cloud(rig, 'a1', 'Налог на имущество платят до двадцать восьмого февраля.')
    rig.pump(TICK)
    
    # Simulate a model refusal/failure
    fails(rig, 0)
    rig.pump(TICK * 5)
    
    spoken = ' '.join(texts(rig))
    assert 'двадцать восьмого' in spoken, f"U35.1(b): answer closed/lost after model refusal. Spoken: {spoken}"
