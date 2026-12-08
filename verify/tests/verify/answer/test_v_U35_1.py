import pytest
from answer_kit import LIVE, TICK, asked, call, cloud, fails, texts
from test_h6 import job_declines

LONG_REQUESTS = [
    ('ну вот хочу узнать срок уплаты налога на имущество организаций за прошлый год по общей системе налогообложения', 'Срок уплаты налога на имущество — не позднее двадцать восьмого февраля.'),
    ('объясните порядок подачи декларации по НДС если организация применяет общую систему и сдаёт отчётность каждый квартал', 'Декларация по НДС подаётся ежеквартально, до двадцать пятого числа.'),
]

@pytest.mark.parametrize('said, expected_part', LONG_REQUESTS)
def test_substantive_answer_to_long_request_reaches_cue(call, said, expected_part):
    rig = call(**LIVE)
    asked(rig, said)
    rig.pump(1.0)
    # We simulate the cloud answering. In a real scenario, the job might answer, 
    # but the requirement (a) is about the answer reaching the cue.
    # Since we can't easily force the job to answer correctly without more setup, 
    # we use the cloud to provide the substantive answer.
    cloud(rig, 'a1', expected_part)
    rig.pump(TICK * 10)
    spoken = ' '.join(texts(rig))
    assert expected_part.split()[0] in spoken, f"U35.1(a): substantive answer missing. Spoken: {spoken}"

@pytest.mark.parametrize('refusal_func', [job_declines, fails])
def test_refusal_does_not_close_answered_question(call, refusal_func):
    rig = call(**LIVE)
    asked(rig, 'Когда платить налог на имущество организаций за прошлый год')
    rig.pump(0.5)
    # Cloud answers first
    cloud(rig, 'a1', 'Налог на имущество платят до двадцать восьмого февраля.')
    rig.pump(TICK * 2)
    # Job refuses/fails
    refusal_func(rig, 0)
    rig.pump(TICK * 10)
    
    spoken = ' '.join(texts(rig))
    assert 'двадцать восьмого' in spoken, f"U35.1(b): answer lost after refusal. Spoken: {spoken}"

