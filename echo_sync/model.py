"""E21.1 adaptive-length dialog: respond(topic, max_tokens=...) truncates short and expands long."""


def respond(topic, max_tokens=64):
    base = f"ответ на тему: {topic}"
    if max_tokens >= 1024:
        return base + " " + "подробно " * 64
    return base[:max_tokens]
