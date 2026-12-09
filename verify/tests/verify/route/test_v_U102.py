"""V U102 (P1): Verify E88 privacy gate for _fast_routed."""
import pytest
from echo_sync.controlled_media import ControlledMedia

@pytest.mark.parametrize("query", [
    "нам нужен ответ",
    "нас уволили",
    "наш договор",
    "наша компания",
    "что нам делать",
])
def test_fast_routed_blocks_personal_plural(query):
    """E88: The model-knowledge route (_fast_routed) must reject personal plural questions."""
    cm = ControlledMedia()
    assert cm._fast_routed(query) is False, f"Route incorrectly accepted personal question: {query!r}"

def test_fast_routed_allows_public_knowledge():
    """Verify that a standard public question is still routed."""
    cm = ControlledMedia()
    assert cm._fast_routed("столица России") is True, "Route incorrectly blocked a public question"
