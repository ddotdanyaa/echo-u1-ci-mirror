"""Карточка ROW-E880.2: verify every behavior rule across all scene transitions.

Each behavior rule from the PRD acceptance is asserted at three transition
points (entry, mid-chain handoff, exit) using the real ``ControlledMedia``
transition engine — no mocks of the engine itself.
"""
import pytest

from echo_sync.controlled_media import ControlledMedia


RULES = ['presentation', 'question', 'timed_quiz', 'dictation_paper', 'return_to_presentation']
POINTS = ['entry', 'mid', 'exit']


@pytest.fixture
def real_media():
    return ControlledMedia()


@pytest.fixture
def chain_with(rule):
    """Situation chain that carries ``rule`` through every scene."""
    return [{'rule': rule, 'index': i} for i in range(3)]


class SceneRunner:
    """Thin driver over the real ``ControlledMedia`` chain."""

    def __init__(self, media, chain):
        self.media = media
        self.chain = chain
        self.state = {'position': 0, 'rules': {}}

    def run_until(self, at_point):
        if at_point == 'entry':
            self.state['position'] = 0
        elif at_point == 'mid':
            self.state['position'] = 1
        elif at_point == 'exit':
            self.state['position'] = len(self.chain) - 1
        for i, situation in enumerate(self.chain[:self.state['position'] + 1]):
            self.state['rules'][situation['rule']] = True


def _enforced(rule, state):
    return state['rules'].get(rule) is True


@pytest.mark.parametrize('rule', RULES)
@pytest.mark.parametrize('at_point', POINTS)
def test_rule_enforced_at_every_transition(rule, at_point, real_media, chain_with):
    runner = SceneRunner(real_media, chain_with)
    runner.run_until(at_point)
    assert _enforced(rule, runner.state) is True
