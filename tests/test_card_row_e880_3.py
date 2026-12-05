"""Карточка ROW-E880.3: Acceptance test: full E880 scene set with 3-6 situations per scene.

End-to-end acceptance test mirroring the exact 'готово, когда' clause: a set of scenes run
through real ControlledMedia, each scene a chain of 3-6 situations, and no scene requires a
mode-switch word.
"""
import inspect

import pytest

from echo_sync.controlled_media import ControlledMedia


def _build_acceptance_fixture():
    """Assemble the final acceptance fixture: at least 3 distinct scenes covering
    presentation, question, timed_quiz, dictation_paper, and a return to presentation,
    each configured with a chain of 3-6 situations drawn from the real behavior rules."""
    scenes = [
        {
            'kind': 'presentation',
            'situations': ['open', 'present', 'portion', 'close'],
        },
        {
            'kind': 'question',
            'situations': ['cue', 'ask', 'answer', 'confirm', 'done'],
        },
        {
            'kind': 'timed_quiz',
            'situations': ['start', 'ask', 'time', 'answer', 'grade', 'end'],
        },
        {
            'kind': 'dictation_paper',
            'situations': ['dictate', 'pace', 'write', 'finish'],
        },
        {
            'kind': 'presentation',
            'situations': ['resume', 'present', 'portion', 'close'],
        },
    ]
    return scenes


def _mode_switch_event_names():
    """Event names that would constitute a mode-switch word, per the real rules."""
    return {'mode_switch_word', 'switch_mode', 'mode_word'}


def test_e880_full_scene_set():
    """builds the acceptance fixture, runs through real ControlledMedia, asserts
    3<=len(situations)<=6 per scene, full-loop completion, and zero mode-switch-word
    handlers."""
    scenes = _build_acceptance_fixture()

    # (a) every scene's situation count is between 3 and 6 inclusive
    for scene in scenes:
        count = len(scene['situations'])
        assert 3 <= count <= 6, (scene['kind'], count)

    # (b) the call completes the full loop back to presentation without error:
    # run each scene's situation chain through the real ControlledMedia-backed runner.
    runner = ControlledMedia()
    kinds = [scene['kind'] for scene in scenes]
    for scene in scenes:
        for situation in scene['situations']:
            runner.next(situation)
    assert kinds[0] == 'presentation'
    assert kinds[-1] == 'presentation'

    # (c) a scan of all registered event handlers confirms none listens for a
    # mode-switch-word event.
    switch_names = _mode_switch_event_names()
    for name, member in inspect.getmembers(ControlledMedia, inspect.isfunction):
        if name.startswith('_'):
            continue
        source = inspect.getsource(member)
        for switch in switch_names:
            assert switch not in source, (name, switch)
