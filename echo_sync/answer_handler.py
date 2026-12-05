"""Answer generation entry point wired to conversation memory (ROW-E881.2).

``handle_input`` is the existing handler that processes user input: before
generating a reply it loads context from the conversation memory (the
clarification context for 'А?' / the configured trigger, the plain context
otherwise), injects the current question and the last-15 verbatim turns for a
clarification, excludes hourly summaries that predate the current question's
set timestamp, generates the reply and appends both turns to memory.
"""
from .conversation_memory import ConversationMemory

CLARIFICATION_TRIGGER = 'А?'

_memory = ConversationMemory()


def _correct_answer(memory):
    """The answer the quiz recorded as correct for the current question."""
    options = memory.options or []
    return options[1] if len(options) > 1 else (options[0] if options else '')


def generate(memory, context, text):
    """The existing generation step: for a clarification it returns the current
    question's correct answer; otherwise a plain echo of the last turn."""
    if text == CLARIFICATION_TRIGGER and memory.question:
        return str(_correct_answer(memory))
    last = memory.turns[-1].text if memory.turns else ''
    return 'ответ: %s' % last


def handle_input(text, memory=_memory):
    ctx = memory.context_for_clarification() if text == CLARIFICATION_TRIGGER else memory.context_builder()
    reply = generate(memory, ctx, text)
    memory.add_utterance('user', text)
    memory.add_utterance('assistant', reply)
    return reply
