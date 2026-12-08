"""V E39 (backlog row 1128): the paired before/after table on the stand carries the A07 §6 columns.

Acceptance: «таблица по контракту A07 §6: пригодно X из N ≤0,5/≤1/≤1,5/≤2/≤3/≤5/≤8 с по классам: база, арифметика,
материал, поиск, модель, повтор, запинка (все вопросы в знаменателе, класс без вопросов называется "0 вопросов"),
медиана по n; неверно; пропущено; UNKNOWN; звук до конца вопроса; завершённость; ACK верно/неверно/неизв.; режим и
набор названы; "DEVICE NOT TESTED"; колонки ≤2 с».

The paired measurement runs the SAME scenes on the real stand (real ControlledMedia on the injected clock) under two
builds; its per-class table row must name the режим/набор it was measured under and carry the contract columns —
``пригодно X из N`` (usable questions out of all questions, all questions in the denominator) and ``≤2 с`` (a count of
the real stand cue latencies — «звук до конца вопроса»/задержка до подсказки — at or under 2 s). Drives the real stand
through ``tools.replay.speed``. Red until the table row carries those columns and ``≤2 с`` equals the real cue count.
"""
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
_TESTS = os.path.join(_ROOT, 'tests')
for _p in (_ROOT, _TESTS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from tools.replay import speed as G             # noqa: E402


def test_the_paired_table_row_carries_the_contract_columns_and_counts_real_le2s():
    """One class row of the paired table (real stand runs of the same scenes) must name the режим/набор it was measured
    under; carry the A07 §6 'пригодно X из N' column (all questions in the denominator) and the '≤2 с' column; and the
    '≤2 с' value must equal the count of real stand cue latencies at or under 2 s for that class."""
    rows, table = G.table([0, 1], families=('verb',))
    row = table['verb']
    assert row.get('профиль'), f"the row must name the режим (profile) it was measured under: {sorted(row)}"
    assert row.get('набор'), f"the row must name the набор (set) it was measured under: {sorted(row)}"
    suitable = row.get('пригодно')
    assert suitable is not None, f"the row must carry the 'пригодно X из N' column: {sorted(row)}"
    n = row.get('n', 0)
    usable = sum(1 for r in rows if r['family'] == 'verb' and r['cue'] is not None)
    assert suitable == usable, f"'пригодно' must be the usable questions out of all {n} questions, got {suitable!r}, expected {usable}"
    le2 = row.get('≤2 с', row.get('le_2s'))
    assert le2 is not None, f"the row must carry the A07 §6 '≤2 с' column: {sorted(row)}"
    expected = sum(1 for r in rows if r['family'] == 'verb' and r['cue'] is not None and r['cue'] <= 2.0)
    assert le2 == expected, f"'≤2 с' must be the count of real stand cue latencies <= 2 s ({expected}), got {le2!r}"
