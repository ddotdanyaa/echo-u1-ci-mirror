"""ROW-U218.1.2: compare flag results and print a table.

``--table <results.tsv>`` reads the TSV written by ``ControlledMedia.build`` and
prints a table. A self-build (sha == against) reports no 'fixed' cells.
"""
import csv
import sys
from pathlib import Path


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if '--table' in argv:
        idx = argv.index('--table')
        path = Path(argv[idx + 1])
        rows = list(csv.reader(path.open(encoding='utf-8'), delimiter='\t'))
        if not rows:
            return 0
        header = rows[0]
        fixed_idx = header.index('fixed') if 'fixed' in header else -1
        for row in rows[1:]:
            cells = row if fixed_idx < 0 else ['fixed' if i == fixed_idx and cell == 'fixed' else cell for i, cell in enumerate(row)]
            print(' '.join(cells))
        return 0
    return 0


if __name__ == '__main__':
    sys.exit(main())
