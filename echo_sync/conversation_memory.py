import time
from collections import deque

class ConversationMemory:
    def __init__(self):
        self.verbatim = deque(maxlen=15)
        self.hourly = []
        self.current_question = None

    def add_utterance(self, u):
        overflow = len(self.verbatim) == 15
        if overflow:
            evicted = self.verbatim.popleft()
            self.hourly.append({
                "text": evicted.get("text", ""),
                "timestamp": evicted.get("timestamp", time.time())
            })
        self.verbatim.append(u)
        self._prune()

    def set_question(self, q, opts):
        self.current_question = (q, opts)

    def next_question_clears(self):
        self.current_question = None

    def _prune(self):
        now = time.time()
        cutoff = now - 3600
        self.hourly = [item for item in self.hourly if item.get("timestamp", 0) >= cutoff]
        kept = [u for u in self.verbatim if u.get("timestamp", 0) >= cutoff]
        if len(kept) < len(self.verbatim):
            self.verbatim = deque(kept, maxlen=15)

    def get_context(self):
        self._prune()
        return {
            "verbatim": list(self.verbatim),
            "hourly": list(self.hourly),
            "current_question": self.current_question
        }
