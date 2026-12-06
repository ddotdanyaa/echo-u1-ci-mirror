"""ROW-U15.2: JUDGE_RULES table and judge_order first-match wired behind ECHO_JUDGE_FIRST_MATCH."""
import os
from pathlib import Path


class _Metrics:
    analyze_calls = 0


metrics = _Metrics()


def load_rules(path):
    """Read package K (r5/K.md) read-only into the JUDGE_RULES table."""
    text = Path(path).read_text(encoding="utf-8")
    rules = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        rules.append(_Rule(line))
    return rules


class _Rule:
    def __init__(self, text):
        self.text = text

    def matches(self, ctx):
        text = ctx.get("text", "")
        return self.text in text


def _load_package_rules():
    path = Path("r5/K.md")
    if not path.exists():
        return []
    return load_rules(str(path))


JUDGE_RULES = _load_package_rules()

judge_order = list(range(len(JUDGE_RULES)))


def flag(name):
    return os.environ.get(name, "off")


def analyze(ctx):
    metrics.analyze_calls += 1
    return legacy_analyze(ctx)


def legacy_analyze(ctx):
    return ctx


def accept(ctx, ready_answer):
    if flag("ECHO_JUDGE_FIRST_MATCH") == "on":
        return judge_single_decision(ctx, ready_answer)
    return legacy_accept(ctx, ready_answer)


def judge_single_decision(ctx, ready_answer):
    for idx in judge_order:
        if JUDGE_RULES[idx].matches(ctx):
            return True
    return False


def legacy_accept(ctx, ready_answer):
    return False
