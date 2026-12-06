"""V4 E875 (owner 25.11 22:50): the rest of a portion. He said the start of a portion and fell silent: we wait about 1 s and at 2 s say only the rest; he said it himself: the next portion. The next portion opens with the LAST word
of the portion, not with «more than half»; full silence while he writes: the portion is repeated whole.
Backlog acceptance: four scenes through ControlledMedia: a slide with a stumble; a question whose answer was partly not heard; a dictation under a record; the last word alone.

Real ControlledMedia, ShadowEar, NativeMediaSocket (rig ``call``): the ear's text is scripted, the clock is the world's. Not run on the laptop. A red test is a defect card for the family K (the judge) or T (the terms).
"""
from portion_kit import GRID, HEAD, NEXT, PORTION, call, index, moved, rig_of, state      # noqa: F401 - call is the fixture
from test_h5_live import ACCOUNT, MATERIALS


def test_scene_1_a_slide_with_a_stumble_only_the_rest_comes_by_the_second_second(call):
    rig = rig_of(call)
    rig.second_portion()
    rig.pump(1.0)
    ended = rig.says('общие условия', speech=1.2)
    cue = rig.next_cue(3.0)
    assert cue is not None, f'nothing was said after the start of the portion: {rig.said()}'
    assert cue.text == 'установления налогов и сборов.', f'not only the rest was said: {cue.text!r}'
    assert 1.0 - GRID <= cue.t - ended <= 2.0 + GRID, f'the rest came {cue.t - ended:.2f} s after his words (the owner: 1 s wait, the rest at 2 s)'


def test_scene_2_a_question_whose_first_portion_was_not_all_heard_only_the_rest_comes(call):
    rig = rig_of(call)
    rig.asks('u1', ACCOUNT, 0, MATERIALS)
    first = rig.said()[0]
    rig.pump(1.0)
    ended = rig.says('купили материалы', speech=1.2)
    cue = rig.next_cue(3.0)
    assert cue is not None, f'nothing was said after the start of the portion {first!r}'
    assert 'рублей' in cue.text and 'Купили' not in cue.text and 'дебет' not in cue.text.lower(), f'the rest of {first!r} is wanted, got {cue.text!r}'
    assert cue.t - ended <= 2.0 + GRID, f'the rest came {cue.t - ended:.2f} s after his words'


def test_scene_3_he_writes_in_silence_the_whole_portion_is_repeated_not_once(call):
    rig = rig_of(call)
    rig.second_portion()
    rig.pump(20.0)
    said = rig.said()
    assert said.count(PORTION) >= 4, f'in 20 s of silence the portion must go on coming whole (said {said.count(PORTION)} times): {said}'
    assert NEXT not in said and not state(rig).get('completed'), 'silence moves nothing'


def test_scene_4_the_last_word_alone_opens_the_next_portion(call):
    rig = rig_of(call)
    rig.second_portion()
    before = index(rig)
    rig.pump(0.5)
    rig.says('сборов', speech=0.6)
    rig.pump(1.0)
    assert moved(rig, before), f'the last word of the portion did not open the next one: {rig.said()}'


def test_scene_4_more_than_half_of_the_portion_without_its_last_word_does_not_open_the_next(call):
    rig = rig_of(call)
    rig.second_portion()
    before = index(rig)
    rig.pump(0.5)
    rig.says('общие условия установления налогов и', speech=1.8)
    rig.pump(0.8)
    assert not moved(rig, before), 'five words of six are not the portion: the next opens with its last word'
