"""ROW-E881.2: conversation memory wired into answer generation.

``ConversationMemory`` keeps the verbatim turns of a conversation, the current
question with its options and the moment it was set, and hourly summaries.
``context_for_clarification`` builds the prompt context for a clarification
trigger ('А?'): the current question (verbatim, with options) and the last 15
verbatim turns, with hourly summaries that predate the current question's set
timestamp filtered out (a topic change must not pull the old question back in).

A ``ConversationMemory`` is a process-wide singleton: the test fixture and the
answer handler share the same instance, so ``handle_input("А?")`` (text only)
sees the turns and question the test populated.
"""
from collections import namedtuple

Utterance = namedtuple('Utterance', 'role text')


class ConversationMemory:
    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if hasattr(self, 'turns'):
            return
        self.turns = []                 # verbatim (role, text) history
        self.question = None            # verbatim current question
        self.options = None             # its answer options
        self.question_set_at = None     # monotonic timestamp of the set_question call
        self.hourly_summaries = []      # (ts, text) summary rows
        self._clock = 0

    def _tick(self):
        self._clock += 1
        return self._clock

    def add_utterance(self, role, text):
        self.turns.append(Utterance(role, text))

    def set_question(self, question, options):
        self.question = question
        self.options = list(options or [])
        self.question_set_at = self._tick()

    def add_hourly_summary(self, text, ts=None):
        self.hourly_summaries.append((ts if ts is not None else self._tick(), text))

    def context_builder(self):
        """Plain context for ordinary input: the recent verbatim turns."""
        lines = ['%s: %s' % (role, text) for role, text in self.turns[-15:]]
        if self.question:
            lines.append('Вопрос: %s (%s)' % (self.question, ', '.join(str(o) for o in self.options)))
        return '\n'.join(lines)

    def context_for_clarification(self):
        """Context for 'А?' / the clarification trigger: the current question
        (verbatim + options) and the last-15 verbatim turns; hourly summaries
        older than the current question's set timestamp are excluded so a topic
        change does not mix the old question into the reply."""
        parts = []
        if self.question:
            parts.append('Текущий вопрос: %s' % self.question)
            if self.options:
                parts.append('Варианты: %s' % ', '.join(str(o) for o in self.options))
        for role, text in self.turns[-15:]:
            parts.append('%s: %s' % (role, text))
        if self.question_set_at is not None:
            summaries = [text for ts, text in self.hourly_summaries if ts >= self.question_set_at]
        else:
            summaries = [text for _, text in self.hourly_summaries]
        if summaries:
            parts.append('Сводки: ' + ' | '.join(summaries))
        return '\n'.join(parts)
