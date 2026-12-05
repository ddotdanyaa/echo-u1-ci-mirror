"""ROW-W14.1.3: pre-start cloud gate. Exit 0 green (start allowed) / 1 red (start blocked).

Reads the seven condition files from ``CLOUD_HOME`` (defaults to the repo root when unset)
and prints the names of any failed conditions, one per line, to stdout.
"""

import os
import sys

NAMES = [
    "base_fresh_and_named",
    "queue_copy_current",
    "wave1_first_line_is_P16",
    "claude_names_A1_writer",
    "not_duplicate_C2",
    "calls_texts_D14",
    "no_heavy_cloud_work",
]


def _read(name, default=""):
    path = os.path.join(os.environ.get("CLOUD_HOME", ""), name)
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return default


def base_fresh_and_named():
    base = _read("BASE_HEAD")
    head = _read("HEAD")
    task = _read("TASK_NAME")
    return bool(base) and base == head and "ROW-W14.1.3" in task


def queue_copy_current():
    return _read("QUEUE_COPY") == _read("QUEUE_NOW") and bool(_read("QUEUE_COPY"))


def wave1_first_line_is_P16():
    first = _read("WAVE1.md").splitlines()[0] if _read("WAVE1.md") else ""
    return first.strip() == "Р-16"


def claude_names_A1_writer():
    text = _read("CLAUDE.md")
    return "A1" in text and "писатель" in text


def not_duplicate_C2():
    return _read("TASK_KIND") == "W14"


def calls_texts_D14():
    return _read("CALL_TEXTS") == "D-14"


def no_heavy_cloud_work():
    return _read("WORK_WEIGHT") == "light"


CHECKS = [
    base_fresh_and_named,
    queue_copy_current,
    wave1_first_line_is_P16,
    claude_names_A1_writer,
    not_duplicate_C2,
    calls_texts_D14,
    no_heavy_cloud_work,
]


def main():
    failed = [name for name, check in zip(NAMES, CHECKS) if not check()]
    if failed:
        for name in failed:
            print(name)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
