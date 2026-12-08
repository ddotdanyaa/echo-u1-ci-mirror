"""fac-183: подача пачек до K разных карточек в одну заявку gh-aw (одна машина - до K PR). Проверка без сети, < 1 с."""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import batch_cards as bc  # noqa: E402


def item(cid, row=None, pr=2, deps=(), tests=(), size=1500):
    card = {"card_id": cid, "source_row": row if row is not None else cid, "testStrategy": " ".join(tests)}
    return {"id": cid, "pr": pr, "card": card, "deps": set(deps), "psize": size}


def ids(batches):
    return [[x["id"] for x in b] for b in batches]


def test_k_one_variable_in_one_place():
    assert bc.K == int(open(os.path.join(os.path.dirname(__file__), "batch_k")).read().strip()) == 3


def test_three_independent_cards_one_batch():
    assert ids(bc.group_cards([item("A"), item("B"), item("C")])) == [["A", "B", "C"]]


def test_fourth_card_starts_new_batch():
    assert ids(bc.group_cards([item(c) for c in "ABCD"])) == [["A", "B", "C"], ["D"]]


def test_same_source_row_never_together():
    assert ids(bc.group_cards([item("A.1", row="R1"), item("A.2", row="R1"), item("B", row="R2")])) == [["A.1", "B"], ["A.2"]]


def test_dependency_never_together_both_directions():
    a, b = item("A"), item("B", deps=["A"])
    assert ids(bc.group_cards([a, b])) == [["A"], ["B"]]
    assert ids(bc.group_cards([b, a])) == [["A"], ["B"]] or ids(bc.group_cards([b, a])) == [["B"], ["A"]]


def test_overlapping_tests_never_together():
    a = item("A", tests=["tests/verify/q/test_v_1.py"])
    b = item("B", tests=["pytest tests/verify/q/test_v_1.py -k x"])
    c = item("C", tests=["tests/verify/q/test_v_2.py"])
    assert ids(bc.group_cards([a, b, c])) == [["A", "C"], ["B"]]


def test_greedy_by_priority_high_first():
    out = bc.group_cards([item("L", pr=3), item("H", pr=1), item("M", pr=2)])
    assert ids(out) == [["H", "M", "L"]]


def test_payload_limit_splits_batch():
    out = bc.group_cards([item("A", size=7000), item("B", size=7000), item("C", size=7000)])
    assert ids(out) == [["A", "B"], ["C"]]
    assert all(bc.estimate_size(b) <= 16000 for b in out)


def test_node_key_roundtrip_and_legacy():
    nk = bc.node_key("77", ["A.r1", "B", "C_2"])
    assert nk == "b-77-A.r1+B+C_2"
    assert bc.cards_of_work("echo:A.r1", nk) == ["A.r1", "B", "C_2"]
    assert bc.cards_of_work("echo:X", "card-r5") == ["X"]
    assert bc.cards_of_work("echo:X", "card") == ["X"]


def test_node_key_length_limits_batch():
    long = "X" * 80
    out = bc.group_cards([item(long + "1"), item(long + "2"), item(long + "3")], run="123456789")
    assert all(len(bc.node_key("123456789", [x["id"] for x in b]).encode()) <= bc.MAX_KEY for b in out)
    assert len(out) >= 2


def test_row_family_and_product_file_never_together():
    a, b, c = item("A", row="E40.1"), item("B", row="E40.2"), item("C", row="U1")
    assert ids(bc.group_cards([a, b, c])) == [["A", "C"], ["B"]]
    x = item("X", row="R1"); x["card"]["description"] = "правка echo_sync/controlled_media.py"
    y = item("Y", row="R2"); y["card"]["details"] = "файл echo_sync/controlled_media.py, функция f"
    assert ids(bc.group_cards([x, y])) == [["X"], ["Y"]]
