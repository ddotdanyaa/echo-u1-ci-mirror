"""Push guard: scrub push targets and refuse to scan forbidden paths."""
from pathlib import Path


def scrub(target):
    """Return ``target`` with any ``user:password@`` credential replaced by ``user:***@``."""
    if not isinstance(target, str):
        return target
    if "@" not in target:
        return target
    scheme, _, rest = target.partition("://")
    if scheme not in ("http", "https", "ssh", "git", "ftp"):
        return target
    if rest.count("@") < 1:
        return target
    creds, _, after = rest.partition("@")
    if ":" in creds:
        user, _ = creds.split(":", 1)
        creds = f"{user}:***"
    return f"{scheme}://{creds}@{after}" if scheme else f"{creds}@{after}"


def scan(path):
    """Return ``False`` (refused) when ``path`` is inside a venv/virtualenv directory."""
    p = Path(path)
    parts = set(p.parts)
    if ".venv" in parts or "venv" in parts or "virtualenv" in parts:
        return False
    return True
