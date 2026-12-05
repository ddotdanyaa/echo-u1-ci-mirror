import os
from pathlib import Path


def test_t30_fails_once():
    flag = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "t30_flag"
    if not flag.exists():
        flag.write_text("x")
        raise AssertionError("random")
