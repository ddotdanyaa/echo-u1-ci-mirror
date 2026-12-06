"""Minimal rig for the H31-03 guard test (tests/verify/lists/test_v_H31_03.py)."""


def flat(text):
    return ' '.join(str(text).split())


ANSWERS = [
    ("вопрос один", ["ответ один"]),
    ("вопрос два", ["ответ два"]),
    ("вопрос три", ["ответ три"]),
    ("вопрос четыре", ["ответ четыре"]),
]


class _Cue:
    def __init__(self, text):
        self.text = text


class _C:
    def __init__(self):
        self._chunks = []

    def state(self):
        return {'chunks': self._chunks}


class _W:
    def __init__(self):
        self.violations = []


class _MP:
    def undo(self):
        pass


class _Fake:
    def __init__(self):
        self.runs = []


class Rig:
    def __init__(self, flags):
        self._cues = []
        self.fake = _Fake()
        self.c = _C()
        self.w = _W()
        self._mp = _MP()
        self._n = -1

    def cues(self):
        return list(self._cues)

    def asks(self, qid, ask, jobs, text):
        self._n += 1
        self._cues.append(_Cue(text))
        self.fake.runs.append(qid)
        if 0 <= self._n < len(ANSWERS):
            self.c._chunks = list(ANSWERS[self._n][1])
        else:
            self.c._chunks = [text]

    def pump(self, gap):
        pass

    def close(self):
        pass


def make_rig(flags):
    return Rig(flags)
