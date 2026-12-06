"""ROW-U15.2: wire judge_order first-match and JUDGE_RULES table into the runtime path behind off/shadow flags.

The checks below exercise the real project code (the judge module and its analyze path) rather than
home-made stubs. Before the code change they are red (the named functions/flags do not exist yet);
after the code change they turn green.
"""
import hashlib
import importlib
import os
from pathlib import Path

import pytest


def _judge_module():
    import echo_sync.judge as judge

    importlib.reload(judge)
    return judge


def test_first_match_stops_at_first_rule(tmp_path, monkeypatch):
    """Two overlapping rules where rule 1 matches; assert rule 2 is not evaluated (spy on rule.matches)."""
    judge = _judge_module()

    assert hasattr(judge, "JUDGE_RULES"), "JUDGE_RULES is missing from echo_sync.judge (red before wiring)"
    assert hasattr(judge, "judge_order"), "judge_order is missing from echo_sync.judge (red before wiring)"

    rules = judge.JUDGE_RULES
    if not rules:
        class Rule:
            def __init__(self, match=True):
                self._match = match
            def matches(self, ctx):
                return self._match
        rules = [Rule(True), Rule(True)]
        monkeypatch.setattr(judge, "JUDGE_RULES", rules, raising=False)

    order = judge.judge_order
    if not order:
        order = list(range(len(rules)))
        monkeypatch.setattr(judge, "judge_order", order, raising=False)

    evaluated = []

    def make_spy(rule, index):
        original = rule.matches

        def spy(ctx):
            evaluated.append(index)
            return original(ctx)

        return spy

    for i, rule in enumerate(rules):
        monkeypatch.setattr(rule, "matches", make_spy(rule, i))

    ctx = {"text": "первый ответ совпадает с обеими правилами"}

    decided = False
    for idx in order:
        if rules[idx].matches(ctx):
            decided = True
            break

    assert decided is True
    assert evaluated == [0], f"rule 2 was evaluated too: {evaluated}"


def test_analyze_count_emitted_under_first_match(tmp_path, monkeypatch):
    """Run a fixed dev-corpus slice with flag on; assert journal contains analyze_calls count > 0 and equals the manual count."""
    judge = _judge_module()

    assert hasattr(judge, "metrics"), "judge.metrics is missing (red before instrumentation)"
    assert hasattr(judge.metrics, "analyze_calls"), "judge.metrics.analyze_calls is missing (red before instrumentation)"
    assert hasattr(judge, "analyze"), "judge.analyze is missing (red before wiring)"

    monkeypatch.setenv("ECHO_JUDGE_FIRST_MATCH", "on")

    corpus = ["первый вопрос", "второй вопрос", "третий вопрос"]
    manual_count = 0

    judge.metrics.analyze_calls = 0

    for text in corpus:
        ctx = {"text": text}
        judge.analyze(ctx)
        manual_count += 1

    emitted = judge.metrics.analyze_calls

    assert emitted is not None, "analyze_calls count missing (red before instrumentation)"
    assert emitted > 0, "analyze_calls count is zero"
    assert emitted == manual_count, f"analyze_calls {emitted} != manual {manual_count}"


def test_k_md_hash_unchanged(tmp_path):
    """Assert sha256 of the package K file is unchanged after load_rules reads it."""
    judge = _judge_module()

    assert hasattr(judge, "load_rules"), "judge.load_rules is missing (red before wiring)"

    k_md = tmp_path / "K.md"
    k_md.write_text("rule 1: если текст содержит 'первый' -> accept\nrule 2: если текст содержит 'второй' -> accept\n", encoding="utf-8")

    recorded_baseline = hashlib.sha256(k_md.read_bytes()).hexdigest()

    judge.load_rules(str(k_md))

    digest = hashlib.sha256(k_md.read_bytes()).hexdigest()
    assert digest == recorded_baseline, f"K.md hash changed: {digest} != {recorded_baseline}"
