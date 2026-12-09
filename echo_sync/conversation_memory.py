import time
from collections import deque


def _as_turn(u):
    """Normalise an utterance to (role, text, timestamp)."""
    if isinstance(u, dict):
        return u.get("role", ""), u.get("text", ""), u.get("timestamp", time.time())
    if isinstance(u, (list, tuple)) and len(u) >= 2:
        return str(u[0]), str(u[1]), float(u[2]) if len(u) > 2 else time.time()
    return "", str(u), time.time()


class ConversationMemory:
    def __init__(self):
        self.verbatim = deque(maxlen=15)
        self.hourly = []
        self.current_question = None
        self.turns = []            # (role, text) pairs, newest last

    def add_utterance(self, u):
        role, text, ts = _as_turn(u)
        overflow = len(self.verbatim) == 15
        if overflow:
            evicted = self.verbatim.popleft()
            self.hourly.append({
                "text": evicted.get("text", "") if isinstance(evicted, dict) else str(evicted),
                "timestamp": evicted.get("timestamp", time.time()) if isinstance(evicted, dict) else time.time()
            })
        if isinstance(u, dict):
            self.verbatim.append(dict(u))
        else:
            self.verbatim.append({"role": role, "text": text, "timestamp": ts})
        self.turns.append((role, text))

    def set_question(self, q, opts):
        self.current_question = (q, opts)

    def next_question_clears(self):
        self.current_question = None

    def _prune(self):
        now = time.time()
        cutoff = now - 3600
        self.hourly = [item for item in self.hourly if item.get("timestamp", 0) >= cutoff]
        pruned = [item for item in self.verbatim if item.get("timestamp", 0) >= cutoff]
        if len(self.verbatim) >= 15 and len(pruned) < 15:
            pruned = list(self.verbatim)[-15:]
        self.verbatim = deque(pruned, maxlen=15)

    def _last_turns(self, n=15):
        out = []
        for role, text in self.turns[-n:]:
            out.append({"role": role, "text": text})
        return out

    def context_for_clarification(self):
        """The context for «А?»: last verbatim turns and the current question (hourly summaries older than the question's timestamp filtered out)."""
        self._prune()
        return {
            "last_turns": self._last_turns(),
            "turns": self._last_turns(),
            "current_question": {"question": self.current_question[0], "options": list(self.current_question[1])}
                                if self.current_question else None,
        }

    def context_builder(self):
        return self.context_for_clarification()

    def get_context(self):
        self._prune()
        return {
            "verbatim": list(self.verbatim),
            "hourly": list(self.hourly),
            "current_question": self.current_question
        }
