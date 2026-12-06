"""ROW-U232.2: the owner-facing 'different questions + search + memory' scenario runs end-to-end
through the genuine ControlledMedia component, not a fake/synth media.

Red before the code change: the composition root still routes the conversation flow through a
FAKES/SYNTH stub (or the real ControlledMedia returns zero search hits / zero recalled turns).
Green after: the full path executes via the real ControlledMedia with at least one search hit and
one memory recall, and no FAKES.* module appears in the call graph for this scenario.
"""
import os
import sys

import pytest


@pytest.fixture
def _project_on_path():
    """The test exercises the real project modules (echo_sync.controlled_media and its deps)."""
    root = os.getcwd()
    if root not in sys.path:
        sys.path.insert(0, root)
    yield


def test_search_and_memory_through_real_media(_project_on_path, tmp_path, monkeypatch):
    """'different questions + search + memory' through the real ControlledMedia.

    Prepares a small memory store with one prior turn, points the search backend at a stub that
    returns one ranked hit (the stub lives inside the test, it is not a project fake), then calls
    the real ControlledMedia.handle(question) and asserts:
      - the result reports at least one search hit,
      - the result recalls at least one prior turn,
      - no FAKES.* module was imported while running the scenario.
    """
    from echo_sync.controlled_media import ControlledMedia

    imports_before = set(sys.modules)

    # --- memory store: one prior turn the real component must recall ---
    memory_dir = tmp_path / "memory"
    memory_dir.mkdir()
    memory_file = memory_dir / "turns.jsonl"
    with open(memory_file, "w", encoding="utf-8") as fh:
        fh.write('{"tid": "t1", "role": "assistant", "text": "the capital is Paris"}\n')

    # --- search backend: one ranked hit for the question (test-local, not a project fake) ---
    class _RankedHitSearch:
        def __init__(self, hits):
            self.hits = hits

        def search(self, question, *, keys=None, post=None, clock=None):
            return self.hits

    search_backend = _RankedHitSearch([{"question": "capital of France", "rank": 1}])

    # --- real media, wired through the seam the card names ---
    media = ControlledMedia(
        env={"real": True},
        synth={"real": True},
        search=search_backend,
        memory_store=str(memory_file),
    )

    result = media.handle("what is the capital of France?")

    assert result.search_hits > 0, "expected at least one search hit through the real media"
    assert result.recalled_turns >= 1, "expected at least one prior turn recalled from memory"

    # no FAKES.* in the call graph for this scenario
    new_imports = set(sys.modules) - imports_before
    fake_imports = [name for name in new_imports if name.startswith("FAKES")]
    assert not fake_imports, f"scenario routed through a FAKES stub: {fake_imports}"
