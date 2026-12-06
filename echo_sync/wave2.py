"""ROW-E31.1.2: цепочка триггер → доставка → новый ход → результат → CHECKPOINT.

``run_night_watch`` пишет признак «координатор жив» в wave2/alive.txt вне сессии
(из git log и progress.md); ``record_handoff`` дописывает строку координатора в
wave2/handoff.md после каждого узла; ``check_critical_path`` одним проходом
записывает «молчит: <что стоит>» когда критический путь старше 30 минут.
"""
import subprocess
from datetime import datetime
from pathlib import Path


def _last_sha(root):
    out = subprocess.run(
        ["git", "log", "--pretty=format:%H", "-n", "1"],
        cwd=str(root), capture_output=True, text=True, check=True,
    )
    return out.stdout.strip()


def run_night_watch(root):
    """Night watch (вне сессии): читает последний SHA и последнюю строку progress.md,
    пишет «alive <ts> sha=<sha> …» в wave2/alive.txt."""
    root = Path(root)
    sha = _last_sha(root)
    progress = (root / "progress.md").read_text(encoding="utf-8").strip().splitlines()
    last_line = progress[-1] if progress else ""
    alive = root / "wave2" / "alive.txt"
    alive.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().isoformat(timespec="seconds")
    alive.write_text(f"alive {ts} sha={sha} {last_line}\n", encoding="utf-8")


def record_handoff(root, *, node, sha, next_step, who):
    """Координатор после каждого узла: ровно одна строка в wave2/handoff.md."""
    root = Path(root)
    handoff = root / "wave2" / "handoff.md"
    handoff.parent.mkdir(parents=True, exist_ok=True)
    with open(handoff, "a", encoding="utf-8") as fh:
        fh.write(f"node={node} sha={sha} next={next_step} who={who}\n")


def check_critical_path(root, *, age_minutes, stuck_reason):
    """Если критический путь старше 30 мин — один проход Haiku пишет «молчит: …»."""
    if age_minutes <= 30:
        return
    root = Path(root)
    handoff = root / "wave2" / "handoff.md"
    handoff.parent.mkdir(parents=True, exist_ok=True)
    with open(handoff, "a", encoding="utf-8") as fh:
        fh.write(f"молчит: {stuck_reason}\n")
