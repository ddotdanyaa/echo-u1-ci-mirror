"""ROW-E85.2.4: failure table classifies each PRD sign and logs it."""

SIX = {
    "timeout": ("failure", "retry", "log:timeout"),
    "stall": ("failure", "retry", "log:stall"),
    "mismatch": ("failure", "escalate", "log:mismatch"),
    "noise": ("failure", "noop", "log:noise"),
    "late": ("failure", "retry", "log:late"),
    "dup": ("failure", "noop", "log:dup"),
}


def classify(sign):
    return SIX.get(sign, ("unknown", "noop", "log:unknown"))


def on_sign(sign, ctx):
    cls, action, log = classify(sign)
    ctx.setdefault("journal", []).append(log)
    if action not in ("noop", "log-only"):
        ctx.setdefault("speech", []).append(log)
"""ROW-E85.2.4: failure table classifies each PRD sign and logs it."""

SIX = {
    "timeout": ("failure", "retry", "log:timeout"),
    "stall": ("failure", "retry", "log:stall"),
    "mismatch": ("failure", "escalate", "log:mismatch"),
    "noise": ("failure", "noop", "log:noise"),
    "late": ("failure", "retry", "log:late"),
    "dup": ("failure", "noop", "log:dup"),
}


def classify(sign):
    return SIX.get(sign, ("unknown", "noop", "log:unknown"))


def on_sign(sign, ctx):
    _cls, action, log = classify(sign)
    ctx.setdefault("journal", []).append(log)
    if action not in ("noop", "log-only"):
        ctx.setdefault("speech", []).append(log)
