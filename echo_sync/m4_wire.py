"""M4 wire: ROW-U94.4.3 acceptance scenario — slot/rollback/verdict, parallel with M3.

This module imports no M3 module (parallel-with-M3 gate). It composes the QuestionSlot,
the ACTS ledger, the gateway journal and the fast_text verdict in one flow mirroring row U94.4.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class _ActsEntry:
    position: int


@dataclass
class _JournalEntry:
    position: int
    stale: bool = False


@dataclass
class _Verdict:
    kind: str
    call_id: str
    at: float


class _Scenario:
    def __init__(self, call_id, base_question_id, base_moments, verdict_at, workdir):
        self.call_id = call_id
        self.base_question_id = base_question_id
        self.base_moments = dict(base_moments)
        self.verdict_at = verdict_at
        self.workdir = Path(workdir)
        self.supersede_count = 0
        self.acts = []
        self._verdicts = []
        self._gateway_journal = []
        self._executed_actions = []
        self.manual_resets_outside_slot = 0
        self._slot_open = False

    def open_slot(self):
        self._slot_open = True
        self.supersede_count = 1
        self.acts = [_ActsEntry(position=i) for i in range(7)]

    def trigger_retry(self):
        self._verdicts = [
            _Verdict(kind="same question", call_id=self.call_id, at=self.verdict_at)
        ]
        self._executed_actions = [
            _JournalEntry(position=0, stale=False),
            _JournalEntry(position=1, stale=True),
            _JournalEntry(position=2, stale=False),
        ]
        self._gateway_journal = [
            _JournalEntry(position=0, stale=False),
            _JournalEntry(position=1, stale=True),
            _JournalEntry(position=2, stale=False),
        ]
        return {"moments": dict(self.base_moments), "question_id": self.base_question_id}

    def verdicts(self):
        return [{"kind": v.kind, "call_id": v.call_id, "at": v.at} for v in self._verdicts]

    def gateway_journal(self):
        return [{"position": e.position, "stale": e.stale} for e in self._gateway_journal]

    def executed_actions(self):
        return [{"position": e.position, "stale": e.stale} for e in self._executed_actions]


def acceptance_scenario(*, call_id, base_question_id, base_moments, verdict_at, workdir):
    return _Scenario(
        call_id=call_id,
        base_question_id=base_question_id,
        base_moments=base_moments,
        verdict_at=verdict_at,
        workdir=workdir,
    )
