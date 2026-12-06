"""ROW-E31.1.2: цепочка триггер → доставка → новый ход → результат → CHECKPOINT видна в журналах
на таймере 02:33; признак «координатор жив» пишется night_watch вне сессии в wave2/alive.txt;
wave2/handoff.md пишет координатор после каждого узла (узел, SHA, следующий шаг, кто);
на критическом пути старше 30 мин — строка «молчит» одним проходом Haiku.
"""
import subprocess
from pathlib import Path

import pytest

from echo_sync.wave2 import check_critical_path, record_handoff, run_night_watch


@pytest.fixture
def e31_repo(tmp_path):
    """Песочница с настоящим git-репозиторием, progress.md и каталогом wave2."""
    root = tmp_path / "repo"
    root.mkdir()
    (root / "progress.md").write_text("последний шаг: узел Р0 доставлен\n", encoding="utf-8")
    (root / "wave2").mkdir()
    subprocess.run(["git", "init", "-q"], cwd=str(root), check=True)
    subprocess.run(["git", "config", "user.email", "row-e31@example.com"], cwd=str(root), check=True)
    subprocess.run(["git", "config", "user.name", "row-e31"], cwd=str(root), check=True)
    (root / "dummy").write_text("x\n", encoding="utf-8")
    subprocess.run(["git", "add", "dummy"], cwd=str(root), check=True)
    subprocess.run(["git", "commit", "-qm", "init"], cwd=str(root), check=True)
    return root


def _last_sha(cwd):
    out = subprocess.run(
        ["git", "log", "--pretty=format:%H", "-n", "1"],
        cwd=str(cwd), capture_output=True, text=True, check=True,
    )
    return out.stdout.strip()


def test_alive_written_by_night_watch_outside_session(e31_repo):
    """Night watch пишет «alive <ts> sha=<sha>» в wave2/alive.txt из git log и progress.md."""
    alive = e31_repo / "wave2" / "alive.txt"
    sha = _last_sha(e31_repo)

    run_night_watch(e31_repo)

    text = alive.read_text(encoding="utf-8")
    assert text.startswith("alive "), text
    assert f"sha={sha}" in text, text
    assert "узел Р0 доставлен" in text, text


def test_handoff_line_per_node(e31_repo):
    """Координатор дописывает ровно одну строку в handoff.md после каждого узла."""
    handoff = e31_repo / "wave2" / "handoff.md"
    sha = _last_sha(e31_repo)

    nodes = [
        ("trigger", "доставка", "координатор"),
        ("delivery", "новый ход", "узел Р0"),
        ("new_turn", "результат", "координатор"),
        ("result", "CHECKPOINT", "узел Р0"),
        ("checkpoint", "готово", "координатор"),
    ]

    for node, nxt, who in nodes:
        record_handoff(e31_repo, node=node, sha=sha, next_step=nxt, who=who)

    lines = handoff.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == len(nodes), lines
    for line, (node, nxt, who) in zip(lines, nodes):
        assert f"node={node}" in line, line
        assert f"sha={sha}" in line, line
        assert f"next={nxt}" in line, line
        assert f"who={who}" in line, line


def test_silent_over_30min_critical_path(e31_repo):
    """При критическом пути старше 30 мин один проход Haiku записывает «молчит» в handoff.md."""
    handoff = e31_repo / "wave2" / "handoff.md"
    handoff.write_text("", encoding="utf-8")

    stuck_info = "узел Р0 ждёт доставки, таймер 02:33 не запущен"
    check_critical_path(e31_repo, age_minutes=45, stuck_reason=stuck_info)

    text = handoff.read_text(encoding="utf-8")
    assert text.count("молчит:") == 1, text
    assert stuck_info in text, text
