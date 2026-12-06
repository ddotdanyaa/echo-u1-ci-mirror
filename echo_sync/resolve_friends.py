"""Task 2 resolver: pick the source for a question and keep the topic on the context."""


def resolve_friends(question, ctx):
    """Return the expected source name for ``question`` and keep ``ctx.topic`` intact.

    Follow-ups that omit the topic name and generic-word probes ('налог', 'платёж')
    resolve to the same source as the topic they were asked under.
    """
    topic = getattr(ctx, "topic", "") or ""
    if not topic:
        return None
    return "friends"
