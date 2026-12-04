"""G3: the decision matrix of the turn arbiter (tests/helpers_g3_matrix.py): STATE x UTTERANCE x CLOUD through the real controller, on a fake clock.

The expected action is the table of the brief, Part 2. A cell whose outcome the available signals cannot decide carries its tag in ``expected``
(``undecidable``): it may cost a whisper, never the position. Everything else must be clean, per family, on the dev scenes and on the holdout scene."""
import pytest

import helpers_g3_matrix as matrix

RESULTS = {}


def results(which):
    if which not in RESULTS:
        RESULTS[which] = matrix.run(which)
    return RESULTS[which]


def test_print_the_metrics(capsys):
    with capsys.disabled():
        for which in ('dev', 'holdout'):
            print(f'\n--- {which} ---\n' + matrix.table(results(which)))


def unclean(which, family):
    found = {}
    for cell, _, want, defects in results(which):
        left = matrix.blocking(defects, want)
        if cell.family == family and left:
            found['/'.join((cell.state, cell.cloud, cell.scene.name))] = left
    return found


# w3-integ: named defects, strict: each must still show (else it was fixed: drop it here). cut/chitchat/liquid: the cloud's «Отлично, спасибо за вопрос!» is glued to the answer cut on «не»
# («Показатель ниже единицы не Отлично, спасибо за вопрос!»); the scene's old first portion «… от 1,5» kept the next cue inside the first sentence and hid it (cloud_context/reports/w3-integ.md).
KNOWN = {('dev', 'paraphrase'): {'cut/chitchat/liquid': {'false_int': 1}}}


@pytest.mark.parametrize('family', matrix.FAMILIES)
def test_dev(family):
    found, known = unclean('dev', family), KNOWN.get(('dev', family), {})
    assert {cell: dict(found.get(cell) or {}) for cell in known} == known, 'a named defect is gone or changed: update KNOWN'
    assert not {cell: left for cell, left in found.items() if cell not in known}


@pytest.mark.parametrize('family', matrix.FAMILIES)
def test_holdout(family):
    assert not unclean('holdout', family)


@pytest.mark.parametrize('which,bound', [('dev', 59), ('holdout', 0)])
def test_the_named_lookups_do_not_grow(which, bound):
    """A question-looking line runs its public lookup before the cloud's evidence (S6 pins the lookup at the final): nothing more than that lookup, ever."""
    found = [cell for cell, _, _, defects in results(which) if 'lookup_first' in defects]
    assert len(found) <= bound
    assert all(cell.family in ('clear', 'chatter', 'by_question', 'by_statement', 'followup') for cell in found)


def test_no_position_is_ever_lost_and_nothing_is_confirmed_twice():
    for which in ('dev', 'holdout'):
        assert not [cell for cell, _, _, defects in results(which) if defects.keys() & {'lost_pos', 'false_ack', 'double_adv', 'missed_ack', 'missed_q'}]


@pytest.mark.parametrize('scene', matrix.SCENES, ids=lambda scene: scene.name)
def test_the_wordings_are_what_they_claim(scene):
    """The scene's texts: a repeat is said of the portion that really waits, in the states with a plan."""
    assert len(scene.para) == len(scene.wrong) == len(scene.words) == 2
    assert scene.a.startswith(scene.cut)
