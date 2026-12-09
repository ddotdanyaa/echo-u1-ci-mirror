"""Подача с resubmit_exhausted: карточка пачек без PR (doneB x2) идёт заново (nk), а не в триаж exhausted.

Замер: подача 48372151358 (resubmit_exhausted=true) вернула ROW-E73.1.v9, U102.v8, U134.v9, U141.v10, U30.v9 в триаж, подано 0 из 5.
Тест вытаскивает python-блок разбора журнала из ghaw-submit-cards.yml и гонит его на маленьком журнале. Без сети.
"""
import json
import pathlib
import re
import subprocess
import sys
import textwrap

GHAW = pathlib.Path(__file__).resolve().parents[1]
YML = (GHAW.parent / "workflows" / "ghaw-submit-cards.yml").read_text(encoding="utf-8")


def _block():
    m = re.search(r"<<'PY'\n(.*?)\n\s*PY\n", YML[YML.index("sys.path.insert(0, \"m/.github/ghaw\")") - 400:], re.S)
    assert m, "python-блок разбора журнала не найден"
    return textwrap.dedent(m.group(1))


def _run(tmp, rx, works_done):
    """works_done: список (work_id, card) - каждая работа пачки с Completion, PR у карточки нет."""
    ops = []
    for w, c in works_done:
        ops.append({"kind": "Work", "work_id": w, "graph_id": "echo:" + c, "node_key": "b-1-" + c})
        ops.append({"kind": "Completion", "work_id": w})
    d = pathlib.Path(tmp)
    (d / "wq.jsonl").write_text(json.dumps({"actor": {"run_id": "7"}, "operations": ops}) + "\n", encoding="utf-8")
    (d / "prs.json").write_text("[]", encoding="utf-8")
    (d / "wfail.txt").write_text("", encoding="utf-8")
    src = _block().replace("/tmp/", d.as_posix() + "/").replace("m/.github/ghaw", GHAW.as_posix())
    env = {"RX": "true" if rx else "false", "RD": "false", "RUNID": "9", "PATH": ""}
    subprocess.run([sys.executable, "-c", src, str(d / "wq.jsonl"), str(d / "prs.json")], check=True, env=env, cwd=d, capture_output=True)
    rd = lambda n: (d / n).read_text(encoding="utf-8").split()
    return rd("nk.txt"), rd("subj.txt")


def test_doneb_twice_with_rx_resubmits(tmp_path):
    nk, subj = _run(tmp_path, True, [("w1", "ROW-X.v1"), ("w2", "ROW-X.v1")])
    assert "ROW-X.v1" in nk and "ROW-X.v1" not in subj


def test_doneb_twice_without_rx_goes_to_triage(tmp_path):
    nk, subj = _run(tmp_path, False, [("w1", "ROW-X.v1"), ("w2", "ROW-X.v1")])
    assert "ROW-X.v1" in subj and "ROW-X.v1" not in nk
