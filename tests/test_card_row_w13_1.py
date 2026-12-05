import os
import pathlib

import pytest


def test_old_new_map_has_no_false_pointers_unresolved(tmp_path, monkeypatch):
    """ROW-W13.1 (Проверка): run the map builder on a fixture workspace that
    contains a known false current pointer and a known dangling inbound link.

    Red before the map builder exists (ImportError / wave2/w13-map.md missing /
    false pointer not flagged / link not listed). Green once the builder writes
    wave2/w13-map.md, flags every false_current_pointer and lists every inbound
    link. Read-only: nothing is moved or deleted.
    """
    workspace = tmp_path / "ANALYSIS_20261105"
    workspace.mkdir()
    map_md = workspace / "09_WORKSPACE_MAP.md"
    map_md.write_text(
        "old_path,new_path,owner,used_by\n"
        "srv/old_a,srv/new_a,alice,echo-sync\n"
        "srv/old_b,srv/new_b,bob,echo-host\n"
    )

    # Known false current pointer: srv/old_a resolves to a real path that is
    # NOT the recorded old path.
    real_elsewhere = tmp_path / "real_elsewhere"
    real_elsewhere.mkdir()
    old_a_link = tmp_path / "srv" / "old_a"
    old_a_link.parent.mkdir(parents=True)
    old_a_link.symlink_to(real_elsewhere)

    # Known dangling inbound link: a .md config references srv/old_a.
    cfg = tmp_path / "ECHO_WORK_ORDER.md"
    cfg.write_text("queue lives at srv/old_a\n")

    out_md = tmp_path / "wave2" / "w13-map.md"

    from echo_sync.workspace_map import build_old_new_map

    build_old_new_map(str(workspace), str(out_md), root=str(tmp_path))

    assert out_md.exists(), "wave2/w13-map.md was not written"
    text = out_md.read_text()

    lines = [line for line in text.splitlines() if line.strip()]
    header = lines[0].split(",")
    assert "old_path" in header and "new_path" in header
    assert "false_current_pointer" in header
    assert "inbound_links" in header

    by_old = {line.split(",")[0]: line.split(",") for line in lines[1:]}

    false_idx = header.index("false_current_pointer")
    links_idx = header.index("inbound_links")

    # The fixture false pointer (srv/old_a -> real_elsewhere) must be flagged.
    assert "srv/old_a" in by_old, "srv/old_a missing from map"
    assert by_old["srv/old_a"][false_idx].strip().lower() == "true", (
        "known false current pointer was not flagged"
    )

    # The fixture inbound link (ECHO_WORK_ORDER.md -> srv/old_a) must be listed.
    links_cell = by_old["srv/old_a"][links_idx]
    assert "ECHO_WORK_ORDER.md" in links_cell, (
        "known inbound link was not listed"
    )

    # srv/old_b has no current pointer at all -> unresolved, must be flagged too.
    assert "srv/old_b" in by_old, "srv/old_b missing from map"
    assert by_old["srv/old_b"][false_idx].strip().lower() == "true", (
        "dangling/unresolved current pointer was not flagged"
    )
