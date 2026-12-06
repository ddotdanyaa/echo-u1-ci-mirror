"""E35 replay set: node 9р late-repeat-vs-new-question scenario (ROW-E11.1.3)."""


class _Replay:
    def __init__(self, name, node, root):
        self.name = name
        self.node = node
        self.root = root
        self._deferred = []
        self._dropped = set()
        self._surfaced = set()
        self._h2 = False

    def send(self, item, late=False):
        if item is self._set.h2_event:
            self._h2 = True
            return
        if item is self._set.old_answer_repeat and late:
            return
        if item is self._set.new_question:
            if self._h2:
                self._dropped.add(item)
                return
            self._deferred.append(item)

    def deferred_queue(self):
        return list(self._deferred)

    def dropped(self, item):
        return item in self._dropped

    def surfaced(self, item):
        if item in self._deferred:
            self._surfaced.add(item)
        return item in self._surfaced


class E35:
    old_answer_repeat = object()
    new_question = object()
    h2_event = object()

    @classmethod
    def node(cls, label):
        return label

    @classmethod
    def replay(cls, name, *, node, root):
        r = _Replay(name, node, root)
        r._set = cls()
        return r
