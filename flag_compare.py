"""Self-build table harness for ROW-U218.1.4 reproducibility check."""
import argparse


def _build_table():
    return "self-build: nothing fixed\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description="self-build table harness")
    parser.add_argument("--table", action="store_true", help="print the self-build table")
    parser.add_argument("--overlay", action="store_true", help="overlay mode (not used here)")
    args = parser.parse_args(argv)
    if args.table:
        print(_build_table(), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
