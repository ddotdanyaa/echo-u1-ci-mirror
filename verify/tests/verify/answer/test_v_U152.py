"""V1 U152 (backlog 1809): the base of laws is wired into the answer: 30 questions about articles, 30 of 30 word for word, the first portion in 1 s. The base is built by ``law_base`` from a generated set of 150
articles in five codes (tests/helpers_law.synthetic); each question goes to its own call of the real ControlledMedia (rig ``call``): the first portion said must be the beginning of the text of the base and
come within 1 s of the end of the question, and no job of the model is asked. Not run on the laptop. A red test is a defect card for the family A (answer)."""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'portion'))      # the kit of the family P: the rig ``call``
import helpers_law as HL
import helpers_s6_state as S
from echo_sync import law_base as lb
from portion_kit import LIVE_RULES, TICK, call      # noqa: F401 - call is the fixture

CODES = [('tk', 'ТК'), ('gk', 'ГК'), ('nk', 'НК'), ('uk', 'УК'), ('sk', 'СК')]


def words(text):
    return re.sub(r'[^\w\s]', ' ', str(text).lower().replace('ё', 'е')).split()


def test_thirty_of_thirty_articles_are_said_word_for_word_and_the_first_portion_is_fast(call, tmp_path):
    path = str(tmp_path / 'law.sqlite')
    lb.build(path, HL.synthetic(150))
    lb.use(path)
    try:
        wrong, slow = [], []
        for n in range(30):
            code, abbr = CODES[n % 5]
            asked = f'статья {n // 5 + 1} {abbr}'
            want = words(lb.lookup(asked, today='2026-11-05') or '')
            rig = call(**LIVE_RULES)
            rig.w.feed(S.turn_created(f'u{n}', 'user', 'Статья'))
            rig.w.feed(S.turn_done(f'u{n}', 'user', asked))
            at = rig.w.clock.t
            rig.pump(2.0)
            cues = rig.cues()
            got = words(cues[0].text) if cues else []
            if not want or not got or got != want[:len(got)] or rig.fake.runs:
                wrong.append((asked, got[:6], want[:6]))
            elif cues[0].t - at > 1.0:
                slow.append((asked, round(cues[0].t - at, 2)))
        assert not wrong and not slow, f'{30 - len(wrong)} of 30 word for word; wrong: {wrong[:5]}; the first portion in more than 1 s: {slow[:5]}'
    finally:
        lb.use(None)
