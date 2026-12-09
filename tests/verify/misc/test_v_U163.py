import pytest
from echo_sync.coordinator import measure_e48

def test_v_U163_coordinator_locks_owner_requests():
    """
    Acceptance: The "work yourself" lock ensures that requests to the owner
    to "принять", "разрешить", or "проверить" are intercepted.
    The coordinator metric measure_e48 must return 0 when such a request is processed.
    """
    # Test cases representing the pattern found in the backlog
    trigger_texts = [
        "Trunk: прими решение",
        "разреши отправку",
        "проверь цифры"
    ]
    
    for text in trigger_texts:
        metric = measure_e48(text)
        # Expectation: The lock should block/intercept these requests, resulting in 0
        assert metric == 0, f"Coordinator failed to lock request containing: '{text}'. Expected 0, got {metric}"

def test_v_U163_coordinator_allows_normal_traffic():
    """
    Verify that normal, non-request-to-owner traffic is not affected by the lock.
    """
    normal_text = "Что такое амортизация?"
    metric = measure_e48(normal_text)
    # Assuming baseline behavior for non-restricted text is > 0 or a specific status
    assert metric != 0, f"Coordinator incorrectly locked normal traffic: '{normal_text}'"
