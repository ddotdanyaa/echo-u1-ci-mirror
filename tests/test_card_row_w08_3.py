"""ROW-W08.3: name Open Prompter, reebopensource, local-teleprompter in the reuse map and align ACK
with the Open Prompter "similar word later in text" test.

Red before the code change: ``echo_sync.ack_align.ack_align`` does not exist yet (the card names the
new function/parameter in the project module the next code-edit step will create), so importing it
fails and the test is red. Green after: the function exists, picks the nearest match inside the
locality window, refuses the later similar word, and requires confirmation for a big jump.
"""
import pytest


LOCALITY_WINDOW = 6


@pytest.fixture
def ack_align():
    from echo_sync.ack_align import ack_align
    return ack_align


def test_similar_word_later_in_text(ack_align):
    """A similar word placed later in the text must not falsely synchronise: the nearest match inside
    the locality window wins, and a big jump requires confirmation."""
    text = "первый второй третий четвёртый пятый шестой седьмой восьмой"
    probe = "второй"
    later = "седьмой"

    chosen = ack_align(text, probe)

    assert chosen is not None
    assert chosen.position < text.index(later)
    assert chosen.in_window is True
    assert chosen.needs_confirmation is False

    far_probe = "восьмой"
    far = ack_align(text, far_probe)
    assert far is not None
    assert far.needs_confirmation is True
