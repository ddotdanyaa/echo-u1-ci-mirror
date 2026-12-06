"""ROW-E12.1: раздельный учёт ложных (false positive) и пропущенных (false negative) ACK."""
from enum import Enum


TRUE_ACK = 'TRUE_ACK'
FALSE_ACK = 'FALSE_ACK'
MISSED_ACK = 'MISSED_ACK'
NOT_ASK = 'NOT_ASK'
CUE_IN_FLIGHT = 'CUE_IN_FLIGHT'


class AckClassifier:
    """Классификатор ACK с раздельными счётчиками false_ack_count и missed_ack_count."""

    def __init__(self, expected_ack='', silence='', protected_terms=None, cue_window_seconds=1.5):
        self.expected_ack = expected_ack
        self.silence = silence
        self.protected_terms = list(protected_terms) if protected_terms is not None else []
        self.cue_window_seconds = cue_window_seconds
        self.false_ack_count = 0
        self.missed_ack_count = 0

    def classify(self, frame):
        text = getattr(frame, 'text', '')
        after = getattr(frame, 'after_cue_seconds', None)
        if after is not None and 0 <= after <= self.cue_window_seconds:
            return CUE_IN_FLIGHT
        if text in self.protected_terms:
            return NOT_ASK
        if text == self.expected_ack:
            return TRUE_ACK
        if text == self.silence:
            self.missed_ack_count += 1
            return MISSED_ACK
        self.false_ack_count += 1
        return FALSE_ACK

    def count_if_question(self, frame):
        """Засчитать фрагмент как вопрос только если это не CUE_IN_FLIGHT и не NOT_ASK."""
        result = self.classify(frame)
        if result in (TRUE_ACK, FALSE_ACK, MISSED_ACK):
            return 1
        return 0
