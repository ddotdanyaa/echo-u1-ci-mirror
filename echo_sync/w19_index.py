class W19Register:
    def __init__(self, root=None):
        self.root = root
        self._data = {}

    def get(self, key, default=None):
        return self._data.get(key, default)

    def __setitem__(self, key, value):
        self._data[key] = value


def record_review_address(w19_register, cloud_path):
    w19_register['E85_literature_review'] = cloud_path
    assert w19_register.get('E85_literature_review') is not None
