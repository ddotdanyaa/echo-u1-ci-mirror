"""V4 U94.11 (группа Г): a repeat of the owner counts as a try at the answer when its words are at least half the waiting portion's: it is no new question, no
job, no new repeat of the same cue (call 13.11: two loops of ~87 s). Real ControlledMedia as the host builds it (helpers_s6_ack.Dictation); time is injected."""
import os
import sys

_TESTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)

import helpers_s6_ack as H                                               # noqa: E402

ANSWER = ('Вода закипает в обычной кастрюле на плите, при ста градусах Цельсия. При ста градусах вода кипит. В горах она закипает раньше.')



    return [a['type'] for a in out.actions]


def test_the_owner_repeating_the_whole_portion_advances_the_plan(tmp_path):
    d = H.Dictation(tmp_path / 'u94-11a', ANSWER)
    out = d.say(d.current, gap=4.0)
    assert out.after == out.before + 1 and out.model_calls == 0, f'U94.11: a whole repeat did not advance: {out.before}->{out.after}, jobs {out.model_calls}'


def test_a_repeat_with_half_of_the_words_and_a_stumble_is_a_try_not_a_new_question(tmp_path):
    d = H.Dictation(tmp_path / 'u94-11b', ANSWER)
    d.say(d.current, gap=4.0)                                       # the first cue is repeated whole: the portion under test waits
    portion = d.current
    words = portion.replace(',', ' ').replace('.', ' ').split()
    heard = ' '.join(words[:max(2, (len(words) + 1) // 2 + 1)])      # more than half of the words of the portion, the rest lost
    out = d.say(heard, gap=4.0)
    assert out.model_calls == 0, f'U94.11: a try at the portion went to the model as a new question: {out.types} ({heard!r} of {portion!r})'
    assert not out.destroyed, f'U94.11: a try at the portion was taken for a new question: {out.types}'
