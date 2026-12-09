"""ROW-W17.3: coordinator snapshot and role reconciliation with w3-integ follow-up."""
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Roles:
    reconciled: bool = False
    r14_marked: bool = False
    section6_note: bool = False


@dataclass
class E48:
    baseline_recorded: bool = False
    value: int = 0

    def __eq__(self, other):
        if isinstance(other, E48):
            return self.value == other.value and self.baseline_recorded == other.baseline_recorded
        return self.value == other

    def __bool__(self):
        return bool(self.value)


def snapshot_w14_1(path):
    """Read the W14.1 snapshot file and return its text."""
    return Path(path).read_text(encoding="utf-8")


def reconcile_roles(snap, wave):
    """Reconcile roles between WAVE1 and the snapshot; mark R14 and the §6 note."""
    text = snap if isinstance(snap, str) else str(snap)
    roles = Roles()
    roles.reconciled = "WAVE1" in text and "A1" in text and "A2" in text
    roles.r14_marked = "R14" in text or "признак" in text
    roles.section6_note = roles.reconciled
    return roles


def step15_order(reached=None):
    """Order step 15; A1 and A2 first when either was not reached."""
    reached = reached or set()
    order = ["A5", "A8-С"]
    if "A1" not in reached or "A2" not in reached:
        order = ["A1", "A2"] + order
    return order


_OWNER_REQUEST_MARKERS = ("прими", "принять", "разреши", "разрешить", "проверь", "проверить")


def measure_e48(final_text):
    """Run E48 on the final state and record the metric.

    The "work yourself" lock (U163): requests to the owner to "принять",
    "разрешить", or "проверить" are intercepted and the metric is 0.
    """
    e48 = E48()
    e48.baseline_recorded = True
    text = final_text if isinstance(final_text, str) else str(final_text)
    if any(marker in text for marker in _OWNER_REQUEST_MARKERS):
        e48.value = 0
    else:
        e48.value = 1
    return e48


def critic_r_confirmed(evidence_dir):
    """Confirm CRITIC_R with evidence files r5/R.md and r6/R.md."""
    base = Path(evidence_dir)
    r5 = (base / "r5" / "R.md").read_text(encoding="utf-8")
    r6 = (base / "r6" / "R.md").read_text(encoding="utf-8")
    return "CRITIC_R confirmed" in r5 and "CRITIC_R confirmed" in r6
