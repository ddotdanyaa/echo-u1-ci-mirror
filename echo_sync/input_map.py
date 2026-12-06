"""Reading the input-paths map: the decision (or refusal) with a reason."""
from dataclasses import dataclass


@dataclass
class MapRead:
    mode: str
    reason: str


def read_input_paths(trace, decision=None):
    """Read the decision (or refusal) with a reason from the trace's input-paths map.

    ``trace`` carries ``root``, ``trace_dir``, ``map_file`` and ``confirmed_lines``.
    With ``decision=None`` the map is read in journal-only mode: the confirmed lines
    of ``ANALYSIS_20261105/11_INPUT_PATHS_MAP.md`` are the refusal reason.
    """
    confirmed = trace.get("confirmed_lines") or []
    reason = ""
    if confirmed:
        lines = []
        try:
            text = trace["map_file"].read_text(encoding="utf-8")
        except OSError:
            text = ""
        for num in confirmed:
            idx = num - 1
            if 0 <= idx < len(text.splitlines()):
                lines.append(text.splitlines()[idx])
        reason = "; ".join(filter(None, lines))
    return MapRead(mode="journal_only", reason=reason)
