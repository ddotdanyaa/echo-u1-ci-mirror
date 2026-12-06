# Перенос U136: тесты из tests/test_p14_stand_scoring.py (коммит e159bd1e старой линии factory/night-20261119, 21.11); старые тесты файла не дублируются.
"""P14 / stand scoring fixes (tools/rehearsal/score.py, sim.py, tools/replay/stand.py): errors of the stand's own scorer, never of the product.
Each case is a record built for it (the board counts what it is given) or a real rehearsal through the real controller (``sim.play``)."""

import logging

from tools.rehearsal import plan as P

from tools.rehearsal import score, sim

from tools.replay import stand as ST

from tools.replay.stand import Outcome, Said

Q1 = P.Fact('num', ('a',), 'Сколько дней в високосном году?', 'В високосном году 366 дней.')

Q2 = P.Fact('num', ('b',), 'Сколько часов в неделе?', 'В неделе 168 часов.')

Q3 = P.Fact('num', ('c',), 'Сколько секунд в минуте?', 'В минуте 60 секунд.')

def said(n, kind, text, onset, offset, meaning=None, who='friend', final=True):
    u = Said(n, kind, text, text.lower(), onset, offset, ear_at=offset + 0.2, final_at=offset + 2.0 if final else None, meaning=meaning)
    u.who = who
    return u

def cue(t, text, rev=1, index=0):
    return (t, text, rev, index, (text,), False, False, None)

def out_of(said_, cues, states=(), jobs=(), errors=()):
    out = Outcome(1, {'rehearsal': 'Р000'})
    out.said, out.cues, out.states, out.jobs, out.errors = said_, cues, list(states), list(jobs), list(errors)
    return out

def test_a_comparison_on_few_seeds_says_it_is_noise_and_names_the_proof():
    from tools.rehearsal import run as R
    one = sim.play(sim.Spec('Р001'), 0, keep_log=False)
    board = {'Р001': score.total([score.board(one)[0]])}
    base = {'head': 'aaa', 'flags': '', 'seeds': 2, 'seed0': 0, 'cap': 1, 'jobs': 1, 'mutant': None, 'wall': 1, 'long_seeds': None, 'boards': board, 'worst': [], 'red': []}
    few = R.compare(base, {**base, 'head': 'bbb'})
    assert 'ШУМ: сидов 2 < 20' in few and 'tools.rehearsal.shrink' in few
    many = R.compare({**base, 'seeds': 100}, {**base, 'head': 'bbb', 'seeds': 100})
    assert 'ШУМ' not in many and 'tools.rehearsal.shrink' in many
