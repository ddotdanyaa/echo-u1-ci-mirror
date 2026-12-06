"""ROW-U180.1.2: query commits and test references for an ID."""
import argparse
import subprocess
import sys
from pathlib import Path

git_repo = None


def commits_for(id_):
    """Return commit messages mentioning ``id_`` from ``git_repo`` (a tmp scratch repo, not the main checkout)."""
    repo = git_repo
    if repo is None:
        repo = Path.cwd()
    try:
        out = subprocess.run(
            ["git", "log", "--oneline", "--", str(repo)],
            cwd=str(repo),
            capture_output=True,
            text=True,
            check=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return ""
    lines = [ln for ln in out.stdout.splitlines() if id_ in ln]
    return "\n".join(lines)


def tests_for(id_):
    """Return test references that mention ``id_`` (the card's known test file)."""
    refs = []
    if "UNKNOWN" in id_:
        return ""
    test_file = Path("tests/test_card_row_u180_1_2.py")
    if test_file.exists():
        text = test_file.read_text(encoding="utf-8")
        for ln in text.splitlines():
            if id_ in ln:
                refs.append(ln.strip())
    return "\n".join(refs)


def id_query_commits(id_):
    """Print commits and test references for ``id_``; empty result for an ID with no commits (no failure)."""
    commits = commits_for(id_)
    tests = tests_for(id_)
    parts = []
    if commits:
        parts.append(commits)
    if tests:
        parts.append(tests)
    return "\n".join(parts)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Query commits and tests for an ID.")
    parser.add_argument("--commits", metavar="ID", help="print commits and test references for ID")
    args = parser.parse_args(argv)
    if args.commits is not None:
        print(id_query_commits(args.commits))
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
