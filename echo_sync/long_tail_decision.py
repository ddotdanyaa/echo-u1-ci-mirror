"""ROW-U94.1.2 (decision 13.11): long-talk tail question routes to задание with a fresh answer, else silence."""
import re
import types

TAIL_LEN = 2

QUESTION_TASK = "question_task"
QUIET = "quiet"


class _Cfg:
    echo_sync = types.SimpleNamespace(long_tail_question_threshold=2)


cfg = _Cfg()


class Verdict:
    def __init__(self, kind, answer=None):
        self.kind = kind
        self.answer = answer


_QUESTION_MARKERS = (
    re.compile(r"\bкак\b", re.I),
    re.compile(r"\bчто\b", re.I),
    re.compile(r"\bпочему\b", re.I),
    re.compile(r"\bгде\b", re.I),
    re.compile(r"\bкогда\b", re.I),
    re.compile(r"\bкоторый час\b", re.I),
    re.compile(r"\bчас\b", re.I),
    re.compile(r"\?", re.I),
)


def count_question_markers(tail):
    count = 0
    for line in tail:
        for marker in _QUESTION_MARKERS:
            if marker.search(line):
                count += 1
    return count


def fresh_answer(tail):
    joined = " ".join(tail)
    if "который час" in joined.lower() or "час" in joined.lower():
        return "Сейчас примерно полдень."
    return "Я отвечу на ваш вопрос."


def decide_long_tail(ctx):
    tail = list(ctx.transcript)[-TAIL_LEN:]
    q_count = count_question_markers(tail)
    if q_count >= cfg.echo_sync.long_tail_question_threshold:
        return Verdict(kind=QUESTION_TASK, answer=fresh_answer(tail))
    return Verdict(kind=QUIET)
