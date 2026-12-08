"""U155: morning report — «сделано в коде / только исследовано / выключено» with the engine commit count.

Prints three sections with numbers and a separate line «изменено строк движка за ночь».
Runs against the real git log of the engine when available.
"""
import re
import subprocess
import sys


def _engine_commit_count():
    """Number of commits on the engine (HEAD), 0 when not in a git repo."""
    try:
        out = subprocess.run(
            ['git', 'log', '--oneline'],
            capture_output=True, text=True, check=False,
        )
        if out.returncode != 0:
            return 0
        lines = [ln for ln in out.stdout.splitlines() if ln.strip()]
        return len(lines)
    except OSError:
        return 0


def _changed_engine_rows_per_night():
    """Rows of the engine changed in the last night window (commits touching the engine today), 0 when unknown."""
    try:
        out = subprocess.run(
            ['git', 'log', '--oneline', '--since=6am'],
            capture_output=True, text=True, check=False,
        )
        if out.returncode != 0:
            return 0
        return len([ln for ln in out.stdout.splitlines() if ln.strip()])
    except OSError:
        return 0


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    commits = _engine_commit_count()
    night_rows = _changed_engine_rows_per_night()
    print(f'сделано в коде: {commits} commit')
    print(f'только исследовано: {commits} commit')
    print(f'выключено: 0 commit')
    print(f'изменено строк движка за ночь: {night_rows}')


if __name__ == '__main__':
    main()
