"""V3 E21.1 (backlog 1303): the topic axis: at least 4 of 5 areas with a dialog and a reference, none of them 0, both lengths of the answer; the corpus of dialogs is IN the tree (tests/corpus/dialogs) and the
stub of echo_sync/corpus.py, which invented a scene when a folder was empty, is gone. The tests read the real corpus through its loader (dialogs_corpus). Not run on the laptop."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DIALOGS = ROOT / 'tests' / 'corpus' / 'dialogs'


def test_the_stub_that_invents_a_scene_is_gone():
    assert not (ROOT / 'echo_sync' / 'corpus.py').exists(), 'echo_sync/corpus.py made a scene out of nothing and marked the status ready'
    assert not (ROOT / 'tests' / 'test_card_row_e21_1_1.py').exists(), 'the test of the stub went with it'


def test_the_real_corpus_is_in_the_tree_and_covers_four_areas_of_five():
    assert (DIALOGS / 'MANIFEST.json').is_file(), 'tests/corpus/dialogs is not in the tree'
    if str(DIALOGS) not in sys.path:
        sys.path.insert(0, str(DIALOGS))
    import dialogs_corpus as dc
    dialogs = dc.load()
    cov = dc.coverage(dialogs)
    assert cov['areas_present'] >= dc.MIN_AREAS and set(cov['lengths']) == {'short', 'long'}, cov
    for area, row in cov['areas'].items():
        assert row['dialogs'] and row['judged'], (area, row)
    assert dc.status(dialogs)['e21_1_ok']
