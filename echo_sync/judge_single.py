"""ROW-U15.1: single judge decision path replacing _accept_user/classifier/user_intents/gate_text."""
import os
from dataclasses import dataclass
from enum import Enum


class Resolution(Enum):
    addressed = "addressed"
    keep = "keep"
    late = "late"
    ABSTAIN = "ABSTAIN"


ABSTAIN = Resolution.ABSTAIN
VETO = "VETO"
NO_CHANGE = "NO_CHANGE"


@dataclass
class AcceptCtx:
    question: str = ""
    question_matches: bool = False


@dataclass
class ReadyAnswer:
    text: str = ""
    ready: bool = False


def _judge_order():
    return []


def _meaning_mismatch(question, text):
    q_words = set(question.lower().split())
    a_words = set(text.lower().split())
    return bool(q_words) and not (q_words & a_words)


def extract_signals(ctx):
    return []


def judge(ctx, signals):
    for rule in _judge_order():
        if rule.matches(ctx, signals):
            return rule.resolution
    return ABSTAIN


def second_witness(ctx, candidate):
    if _meaning_mismatch(ctx.question, candidate.text):
        return VETO
    return NO_CHANGE


def is_discarded(res):
    return res is VETO


def accept(ctx, ready_answer):
    if os.environ.get("ECHO_JUDGE_SINGLE_DECISION") != "1":
        return ABSTAIN
    if ctx.question_matches and ready_answer.ready:
        res = judge(ctx, extract_signals(ctx))
        if res is ABSTAIN:
            res = second_witness(ctx, ready_answer)
        return res
    return ABSTAIN


def replay_journals(journals):
    decisions = {}
    for row in journals:
        res = row.get("resolution", "abstain")
        decisions[res] = decisions.get(res, 0) + 1
    return decisions, len(journals) + 1
