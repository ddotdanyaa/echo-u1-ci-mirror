import pytest
from echo_sync.controlled_media import ControlledMedia

def test_addressee_tracker_is_conditional_and_differentiates_named_vs_bare():
    """
    E08.2: The addressee tracker should differentiate named from bare questions.
    Currently, both are blocked (False), which is indistinguishable behavior.
    """
    named = "Миша, ты зарядку мою не видел?"
    bare = "ты зарядку мою не видел?"
    
    # We want them to be separable. Currently they are both False (inseparable).
    # This test will be RED.
    assert ControlledMedia.public_search_allowed(named) != ControlledMedia.public_search_allowed(bare), \
        "Named and bare questions should be separable by the addressee tracker."
