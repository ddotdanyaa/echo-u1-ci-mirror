"""V U94.4 (M4: one slot of the question). The fields of the open question (``question_id``, ``question_text``, ``question_part``, ``question_reason``, ``question_kind``, ``question_tail``, ``question_clock``) have ONE writer: the class ``QuestionSlot`` of ``echo_sync/question_slot.py``. ``ControlledMedia`` reads them (properties over the slot) and opens a question only through ``QuestionSlot.open``.

On claude/one they are written by four functions (``ControlledMedia.__init__``, ``_open_question``, ``_ear_first_overruled``, ``v5_stale``, ``_fast_failed``), and PR 177 put a stub ``echo_sync/m4_wire.py`` (numbers typed in, the real classes are not called) with a test that checks only itself (``tests/test_card_row_u94_4_3.py``): both go.
Decision of the coordinator (06 Dec, «как уже работает соседняя механика»): the slot is a small class beside the other state classes, its one verb ``open`` supersedes the question before it (returns what was superseded); no new setting, no new path of the call. The behaviour of the call does not change: the last test is a control and stays green. Not run on the laptop.
"""
import ast
import importlib.util
from pathlib import Path

import pytest

from question_kit import LIVE_RULES, TICK, asked, call      # noqa: F401 - call is the fixture

ECHO = Path(__file__).resolve().parents[3] / 'echo_sync'
FIELDS = ('question_id', 'question_text', 'question_part', 'question_reason', 'question_kind', 'question_tail', 'question_clock')


def _writers():
    """(file, function) of every assignment to ``self.<field>`` outside the slot's own module."""
    found = set()
    for path in sorted(ECHO.glob('*.py')):
        if path.name == 'question_slot.py':
            continue
        tree = ast.parse(path.read_text(encoding='utf-8'))
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for node in ast.walk(fn):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, (ast.AugAssign, ast.AnnAssign)) else []
                for target in targets:
                    for sub in ast.walk(target):
                        if isinstance(sub, ast.Attribute) and sub.attr in FIELDS and isinstance(sub.value, ast.Name) and sub.value.id == 'self':
                            found.add((path.name, fn.name))
    return sorted(found)


def test_the_slot_is_a_real_class_with_one_verb_that_supersedes():
    spec = importlib.util.find_spec('echo_sync.question_slot')
    assert spec is not None, 'there is no echo_sync/question_slot.py: the one slot of the question does not exist'
    from echo_sync.question_slot import QuestionSlot
    slot = QuestionSlot()
    assert slot.open('t1', 'Что такое амортизация', 'что такое амортизация', 'question', 'question', clock=10.0) is None, 'nothing to supersede in the first question'
    assert (slot.id, slot.text, slot.kind, slot.clock) == ('t1', 'Что такое амортизация', 'question', 10.0)
    before = slot.open('t2', 'А что такое износ', 'что такое износ', 'question', 'question', clock=20.0)
    assert before is not None and before['id'] == 't1', before
    assert (slot.id, slot.text, slot.clock) == ('t2', 'А что такое износ', 20.0)


def test_no_code_outside_the_slot_writes_the_fields_of_the_question():
    assert _writers() == [], f'the fields of the question are written outside QuestionSlot: {_writers()}'


def test_the_stub_of_pr_177_and_the_test_that_checks_only_itself_are_gone():
    assert not (ECHO / 'm4_wire.py').exists(), 'echo_sync/m4_wire.py is a stub: numbers typed in, the real classes are not called'
    assert not (ECHO.parent / 'tests' / 'test_card_row_u94_4_3.py').exists(), 'the test of the stub checks the stub'


def test_the_call_keeps_the_open_question_readable_and_a_new_question_replaces_it(call):
    """Control (green before and after): the call reads ``question_id`` / ``question_text`` and a new question replaces the old one."""
    rig = call(**LIVE_RULES)
    asked(rig, 'Что такое амортизация основных средств', uid='u1')
    rig.pump(TICK * 4)
    first_id, first_text = rig.c.question_id, rig.c.question_text
    assert first_id and 'амортизац' in first_text.lower(), (first_id, first_text)
    asked(rig, 'А что такое дебет и кредит', uid='u2')
    rig.pump(TICK * 4)
    assert rig.c.question_id != first_id and 'дебет' in rig.c.question_text.lower(), (rig.c.question_id, rig.c.question_text)
