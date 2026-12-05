import os, time
from pathlib import Path


def test_t24_sleeps_long_once():
    flag = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "t24_flag"
    if not flag.exists():
        flag.write_text("x")
        time.sleep(130)
    assert True
