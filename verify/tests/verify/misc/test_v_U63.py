"""V U63 (backlog row 1705): after the ear's word list, measure how often the ear hears «счёт» as «пять».

Приёмка: «после словаря уха замерить, как часто ухо слышит „счёт" как „пять"». The test first builds the ear's word list
(``ear_vocab.material_terms`` — the real function that builds the dictionary from the material), then drives the real
``Ear`` (tools.rehearsal.ear_model — the simulated ear behind the rehearsal stand, the same one the rig call uses for
the ear's words) with a fixed seed over many utterances of the word «счёт» and counts how many times the ear reports
«пять». The confusion must be measurable — the real recognizer (sherpa-onnx with the Vosk small Russian model) does
confuse these two words, and the rehearsal ear must model that. On the current code the learned substitution table
(ear_n2.json) has no «счёт»→«пять» entry, and ``Ear.wrong``'s fallback never yields «пять», so the measured rate is 0.

Красный сейчас: ``Ear.hear`` never returns «пять» for «счёт» — the substitution is missing from the model. Not run on the laptop.
"""
import random

from tools.rehearsal.ear_model import Ear
from echo_sync.ear_sherpa import material_terms


def _build_ear_vocab():
    """The 'словарь уха' step: build the ear's word list from a snippet of material that mentions «счёт»."""
    text = 'Сборная выиграла со счётом три один. Счёт матча три один.'
    terms = material_terms(text)
    assert isinstance(terms, list)
    return terms


def _measure_confusion(ear, text, target, n=2000, seed=42):
    """Drive the real ``Ear.hear`` n times with ``text`` and return how many times ``target`` appears in the output."""
    rng = random.Random(seed)
    count = 0
    for _ in range(n):
        heard = ear.hear(rng, text)
        if target in heard.split():
            count += 1
    return count, n


def test_after_the_ear_vocab_the_confusion_is_measurable():
    """Acceptance: «после словаря уха замерить, как часто ухо слышит „счёт" как „пять"» — the ear's word list is built first
    (the real ``material_terms`` on a snippet that names «счёт»), then the real ``Ear`` must produce «пять» from «счёт»
    at a rate above zero. The current model's substitution table has no such entry, so the rate is 0 and the test fails."""
    terms = _build_ear_vocab()
    assert 'счётом' in terms or 'счёт' in terms, f'the ear vocab must carry the «счёт» form, got {terms}'
    ear = Ear()
    count, total = _measure_confusion(ear, 'счёт', 'пять')
    rate = count / total
    assert rate > 0, f'the ear never hears «счёт» as «пять» ({count}/{total} = {rate:.4%}); the substitution is missing from the ear model'


def test_the_plain_form_счет_is_also_confused_with_пять():
    """The same measurement with the plain form «счет» (without ё): the real recognizer confuses both spellings."""
    _build_ear_vocab()
    ear = Ear()
    count, total = _measure_confusion(ear, 'счет', 'пять')
    rate = count / total
    assert rate > 0, f'the ear never hears «счет» as «пять» ({count}/{total} = {rate:.4%}); the substitution is missing from the ear model'


def test_the_confusion_rate_is_below_the_acceptable_ceiling():
    """Acceptance: the confusion is measurable but not absurd — the ear must not hear «счёт» as «пять» more than 1 in 5 times."""
    _build_ear_vocab()
    ear = Ear()
    count, total = _measure_confusion(ear, 'счёт', 'пять')
    rate = count / total
    assert rate < 0.2, f'the ear hears «счёт» as «пять» too often: {count}/{total} = {rate:.4%}'
