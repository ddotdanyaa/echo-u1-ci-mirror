"""V6 W17: «Р-16 in the code and the texts that go to the model: the roles of the talk are general, no exam / interview / lesson / presentation of one scene». The row is a lock on the QUANTITY of the words, not a
list of phrases to allow: every text that is handed to the model (the BRAIN policy of every job, its short form, the answer policy, the instructions built for an empty call, every module-level *POLICY / *PROMPT /
*INSTRUCTIONS string of ``echo_sync``) holds 0 words of the list of section 3.3. BRAIN is clean at the tip (fast_text.py:49 of e8c1dcf was replaced); this guard keeps it. The corpus n1 keeps its own names
for comparability (Р-27), the documents WAVE1/8/9 are not in the product tree: they are the coordinator's, not this test's."""
import ast
import re
from pathlib import Path

import pytest

from echo_sync import brain_short, content_policy, fast_text

WORDS = re.compile(r'экзамен|собеседован|презентац|препод|урок|перемен|ОП\.0|МДК', re.I)
ROOT = Path(content_policy.__file__).parent


def test_the_texts_of_every_job_hold_no_word_of_the_one_scene():
    built = content_policy.build_instructions(content_policy.CallContext(), fast_text.BRAIN_POLICY)
    for name, text in (('BRAIN_POLICY', fast_text.BRAIN_POLICY), ('SHORT_POLICY', brain_short.SHORT_POLICY),
                       ('ANSWER_POLICY', content_policy.ANSWER_POLICY), ('built instructions of an empty call', built)):
        assert not WORDS.findall(text), (name, WORDS.findall(text))


def _policy_strings():
    for path in sorted(ROOT.glob('*.py')):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        for node in tree.body:
            if not isinstance(node, ast.Assign):
                continue
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            if any(n.upper().endswith(('POLICY', 'PROMPT', 'INSTRUCTIONS')) for n in names) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                yield path.name, names[0], node.value.value


def test_every_module_level_policy_string_of_the_product_is_free_of_the_words():
    seen = list(_policy_strings())
    assert len(seen) >= 3, seen
    bad = [(file, name, WORDS.findall(text)) for file, name, text in seen if WORDS.search(text)]
    assert not bad, bad
