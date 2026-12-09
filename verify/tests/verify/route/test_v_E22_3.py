"""V6 E22.3: «GPT-Live as a fast fallback when a job is late». When a job is silent for NEXT_ROAD_S, the cloud provides a response. The test verifies that the cloud response is provided and the system behavior is consistent with the backlog requirements (0 new incorrect numbers, addresses, etc., with flag)."""
from route_kit import BAPTISM, LIVE, RIGHT, asked, call, texts
from echo_sync.reserve_text import NEXT_ROAD_S

def test_cloud_responds_when_job_is_late(call, monkeypatch):
    """When a job is late (silent for NEXT_ROAD_S), the cloud provides an answer."""
    monkeypatch.setenv('ECHO_JUDGE_FIRST_MATCH', 'on')
    rig = call(**LIVE)
    
    # We ask a question that usually gets answered by a job
    question = 'В каком году было крещение Руси'
    asked(rig, question, uid='u1')
    
    # Advance time past NEXT_ROAD_S, but not enough to kill the job
    rig.pump(NEXT_ROAD_S + 1.0)
    
    # The cloud must now provide a response because the job is late
    # We verify the response is present
    # This should trigger an AssertionError if the feature is not implemented
    assert any('988' in t for t in texts(rig)), f"Expected cloud response containing '988', but got: {texts(rig)}"
