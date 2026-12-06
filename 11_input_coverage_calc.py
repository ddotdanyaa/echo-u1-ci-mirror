"""Покрытие путей: номера строк, выданные для покрытия путей (карточка ROW-E07.2.2.4)."""


def coverage_lines(trace_file):
    """Номера строк покрытия путей из журнала трассы у узла Мс."""
    lines = []
    with open(trace_file, encoding="utf-8") as fh:
        for row in fh:
            row = row.strip()
            if not row:
                continue
            m = __import__("re").search(r"строка (\d+)", row)
            if m:
                lines.append(int(m.group(1)))
    return lines
