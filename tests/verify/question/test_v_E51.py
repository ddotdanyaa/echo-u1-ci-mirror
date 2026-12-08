"""V2 E51 (backlog 1176): a part of a compound question is not forgotten. Acceptance of the row: the reader of ``QuestionMap.open_parts`` is in the answer's route: when the call is opened again the note to
the helper names the part the listener has not heard yet and does not count the heard part as open. Real host (``HostRig`` of test_fn_2_07: real controlled_host.serve, two calls over one home folder), the
live profile of the server, the keys of the compound question not set. Not run on the laptop. A red test is a defect card for the family A (answer)."""
import os
import sys

import pytest

_REGISTRY = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'registry')
if _REGISTRY not in sys.path:
    sys.path.insert(0, _REGISTRY)

from test_fn_2_07 import CASES, call_twice      # noqa: E402


@pytest.mark.parametrize('case', ['amount_time', 'place_who', 'why_how'])
def test_the_note_after_a_reconnect_names_the_open_part_of_the_compound_question(tmp_path, monkeypatch, case):
    question, _answer, open_part, closed_part = CASES[case]
    note, *_ = call_twice(tmp_path, monkeypatch, case)
    rest = note.replace(question, '').lower()      # the question is quoted whole: the open part must be named beyond the quote
    assert open_part.lower() in rest, note
    assert closed_part.lower() not in rest, ('the heard part is not an open one', note)
