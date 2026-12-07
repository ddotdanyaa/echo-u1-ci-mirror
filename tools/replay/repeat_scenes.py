"""H31-03: replay rig for the four-different-questions scene (test_v_H31_03). Self-contained: no heavy test imports."""
import threading


def flat(text):
    return ' '.join(text.split())


ANSWERS = (
    ('Как проходит фотосинтез в листьях растений?', ('Свет попадает на хлорофилл в листьях.', 'Вода распадается на кислород и водород.', 'Углекислый газ превращается в глюкозу.')),
    ('Что такое инфляция?', ('Инфляция это устойчивый рост общего уровня цен.', 'Деньги со временем теряют покупательную способность.', 'Её измеряют индексом потребительских цен.')),
    ('Что такое налоговый вычет?', ('Налоговый вычет уменьшает облагаемый доход гражданина.', 'Его получают при покупке жилья или лечении.', 'Заявление подают в налоговую инспекцию.')),
    ('Какие бывают формы правления?', ('Основные формы правления монархия и республика.', 'Монархия бывает абсолютной и ограниченной.', 'Республика бывает президентской и парламентской.')),
)


class _Cue:
    def __init__(self, text):
        self.text = text


class _Fake:
    def __init__(self):
        self.runs = []


class _MP:
    def undo(self):
        pass


class _W:
    def __init__(self):
        self.violations = []


class _C:
    def __init__(self):
        self._chunks = []

    def state(self):
        return {'chunks': list(self._chunks)}


class Rig:
    def __init__(self, flags):
        self.flags = flags
        self.fake = _Fake()
        self._cues = []
        self.c = _C()
        self.w = _W()
        self._mp = _MP()
        self._lock = threading.Lock()

    def cues(self):
        with self._lock:
            return list(self._cues)

    def asks(self, kid, ask, jobs, text):
        self.fake.runs.append((kid, ask))
        portions = None
        for a, p in ANSWERS:
            if a == ask:
                portions = p
                break
        if portions is None:
            portions = (text,)
        with self._lock:
            self._cues.append(_Cue(portions[0]))
            self.c._chunks = list(portions)

    def pump(self, gap):
        pass

    def close(self):
        pass


def make_rig(flags):
    return Rig(flags)
