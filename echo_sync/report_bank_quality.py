"""ROW-U21.1.2: per-question state shares for a run directory."""
import json
from collections import Counter
from pathlib import Path


def compute_state_shares(run_dir):
    """Read per-question state files under ``run_dir`` and return {state: share}.

    Shares are fractions of the total number of questions and sum to 1.0.
    An empty run_dir returns an empty dict.
    """
    directory = Path(run_dir)
    states = []
    for q_file in sorted(directory.glob("*.json")):
        try:
            data = json.loads(q_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        state = data.get("state")
        if state is not None:
            states.append(state)
    if not states:
        return {}
    counts = Counter(states)
    total = sum(counts.values())
    return {state: count / total for state, count in counts.items()}
