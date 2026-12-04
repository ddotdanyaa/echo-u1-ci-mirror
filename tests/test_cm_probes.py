"""M7: ``cm_probes.probe(name, text, **ctx)`` is the one door of the kind/question owners to the pure classifier functions; a pure call-through."""
import pytest

from cm_patch import patch_controller
from echo_sync import classifier, cm_probes
from echo_sync.cm_probes import probe


def test_probe_is_a_call_through_of_each_classifier_function():
    settings, state = {}, {}
    assert probe('analyze', 'что такое налог', state=state, settings=settings) == classifier.analyze('что такое налог', state, [], settings)
    assert probe('strip_fillers', 'ну что такое налог', settings=settings) == classifier.strip_fillers('ну что такое налог', settings)
    assert probe('question_part', 'так, что такое налог?') == classifier.question_part('так, что такое налог?')
    assert probe('open_tail', 'а потом') == classifier.open_tail('а потом')


def test_an_unknown_probe_is_an_error_not_a_silent_none():
    with pytest.raises(KeyError):
        probe('no_such_probe', 'x')


def test_patch_controller_reaches_the_probe(monkeypatch):
    hit = patch_controller(monkeypatch, 'analyze', lambda *a, **k: 'patched')
    assert cm_probes in hit and probe('analyze', 'x', state={}, settings={}) == 'patched'
