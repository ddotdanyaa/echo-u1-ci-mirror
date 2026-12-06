"""ECHO-SYNCHRON Hermes plugin."""
from . import build_info
from .build_info import _build_id_at, _code_digest, build_id, fingerprint      # noqa: F401 - W13 item 10: they live in build_info (deployed)
from .plugin import register
from .judge_single import (  # noqa: F401
    ABSTAIN, VETO, NO_CHANGE, AcceptCtx, ReadyAnswer,
    accept, second_witness, is_discarded, replay_journals, judge,
)

feature_store_path = ""

__all__ = ['register', 'build_id', 'fingerprint', 'feature_store_path',
           'ABSTAIN', 'VETO', 'NO_CHANGE', 'AcceptCtx', 'ReadyAnswer',
           'accept', 'second_witness', 'is_discarded', 'replay_journals', 'judge']
