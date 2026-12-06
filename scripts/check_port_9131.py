#!/usr/bin/env python3
"""ROW-W13.3: print exactly one integer — the count of listeners on port 9131."""
import subprocess
import sys


def main():
    try:
        out = subprocess.run(
            ["lsof", "-ti:9131"],
            capture_output=True, text=True,
        )
        pids = [line for line in out.stdout.splitlines() if line.strip()]
        print(len(pids))
    except OSError:
        print(0)


if __name__ == "__main__":
    main()
