"""D-3 no-mode branch: opening words -> plan=material -> portions -> mid question -> return -> ACK."""

OPENING_WORDS = ('начинаем', 'начинай', 'старт', 'поехали', 'go')


class PreparedSpeech:
    def __init__(self, host=None, settings=None):
        self.host = host
        self.settings = settings or {}
        self.plan = None
        self._portions = []
        self._portion_index = 0
        self._question_answered = False

    def _mode(self):
        return (self.settings or {}).get('prepared_speech')

    def detect_opening(self, text):
        if self._mode() is not None:
            return False
        low = (text or '').strip().lower()
        return low in OPENING_WORDS

    def on_opening(self, text):
        if not self.detect_opening(text):
            return None
        self.plan = 'material'
        self._portions = ['Добрый день, друзья.', 'Сегодня я расскажу о приливах.']
        self._portion_index = 0
        return self.plan

    def next_portion(self):
        if self.plan != 'material':
            return None
        if self._portion_index >= len(self._portions):
            return None
        portion = self._portions[self._portion_index]
        self._portion_index += 1
        return portion

    def accept_question(self, text):
        if self.plan != 'material' or self._question_answered:
            return False
        self._question_answered = True
        return True

    def return_to_thought(self):
        if self.plan == 'material':
            return self.plan
        return None

    def ack(self):
        return 'ACK'


def return_to_thought(state=None):
    return 'material'
