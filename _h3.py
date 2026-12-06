"""Minimal host harness for registry 3.11b tests (ROW-E40.2.4)."""
import asyncio
import os
from pathlib import Path


class Model:
    def __init__(self, known=None):
        self._known = known or {}
        self._questions = []

    def questions(self):
        return list(self._questions)


class Host:
    def __init__(self, model, files=None, **own):
        self.model = model
        self.files = files or {}
        self._spoken = []
        self._journal = []
        self._plan = 'material' if 'materials/context.md' in self.files else None
        self._portions = []
        self._ack_sent = False
        self._return_fired = False
        self._pos = 0

    def spoken(self):
        return list(self._spoken)

    def advance(self, n=1):
        self._pos += n


def _read_material(host):
    path = host.files.get('materials/context.md')
    if path is None:
        return ''
    if os.path.exists(path):
        return Path(path).read_text(encoding='utf-8')
    return ''


async def say(host, text):
    host._spoken.append(text)
    if text == 'Начинаем' and host._plan == 'material':
        speech = _read_material(host)
        if speech:
            portion = speech.split('. ')[0] + '.'
            host._portions.append(portion)
            host._spoken.append(portion)
            host._journal.append(('plan', 'material'))
            host._journal.append(('portion', portion))
    elif host._plan == 'material' and host._portions and text == host._spoken[-2] if len(host._spoken) >= 2 else False:
        pass
    if 'почему' in text:
        host.model._questions.append(text)
        answer = host.model._known.get('почему', '')
        host._spoken.append(answer)
        host._journal.append(('answer', answer))
        host._return_fired = True
        host._journal.append(('return', 'thought'))
        host._ack_sent = True
        host._journal.append(('ack', 'sent'))
    return text


def journal(host):
    return list(host._journal)


def decisions(rows):
    return [r for r in rows if isinstance(r, tuple) and len(r) == 2]


def play(tmp_path, monkeypatch, body, *, model=None, files=None, **own):
    host = Host(model, files=files, **own)
    for name, content in (files or {}).items():
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')
        host.files[name] = str(p)
    result = asyncio.get_event_loop().run_until_complete(body(host))
    return result if result is not None else host
"""Minimal host harness for registry 3.11b tests (ROW-E40.2.4)."""
import asyncio
import os
from pathlib import Path


class Model:
    def __init__(self, known=None):
        self._known = known or {}
        self._questions = []

    def questions(self):
        return list(self._questions)


class Host:
    def __init__(self, model, files=None, **own):
        self.model = model
        self.files = files or {}
        self._spoken = []
        self._journal = []
        self._plan = None
        self._portions = []
        self._ack_sent = False
        self._return_fired = False
        self._pos = 0
        self._material = ''

    def spoken(self):
        return list(self._spoken)

    def advance(self, n=1):
        self._pos += n


def _read_material(host):
    path = host.files.get('materials/context.md')
    if path is None:
        return ''
    if os.path.exists(str(path)):
        return Path(str(path)).read_text(encoding='utf-8')
    return ''


def _split_portions(text):
    parts = [p.strip() for p in text.split('. ') if p.strip()]
    return [p if p.endswith('.') else p + '.' for p in parts]


async def say(host, text):
    host._spoken.append(text)
    material = _read_material(host)
    if material and material.startswith(text) and not host._plan:
        host._plan = 'material'
        host._journal.append(('plan', 'material'))
        host._portions = _split_portions(material)
        if host._portions:
            host._spoken.append(host._portions[0])
            host._journal.append(('portion', host._portions[0]))
    elif host._plan == 'material' and host._portions and text == host._portions[0]:
        host._pos = 1
        if len(host._portions) > 1:
            nxt = host._portions[1]
            host._spoken.append(nxt)
            host._journal.append(('portion', nxt))
    if host._plan == 'material' and 'почему' in text:
        host.model._questions.append(text)
        answer = host.model._known.get('почему', '')
        host._spoken.append(answer)
        host._journal.append(('answer', answer))
        host._return_fired = True
        host._journal.append(('return', 'thought'))
        host._ack_sent = True
        host._journal.append(('ack', 'sent'))
    return text


def journal(host):
    return list(host._journal)


def decisions(rows):
    return [r for r in rows if isinstance(r, tuple) and len(r) == 2]


def play(tmp_path, monkeypatch, body, *, model=None, files=None, **own):
    host = Host(model, files=files, **own)
    for name, content in (files or {}).items():
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')
        host.files[name] = str(p)
    result = asyncio.get_event_loop().run_until_complete(body(host))
    return result if result is not None else host
"""Minimal host harness for registry 3.11b tests (ROW-E40.2.4)."""
import asyncio
import os
from pathlib import Path


class Model:
    def __init__(self, known=None):
        self._known = known or {}
        self._questions = []

    def questions(self):
        return list(self._questions)


class Host:
    def __init__(self, model, files=None, **own):
        self.model = model
        self.files = files or {}
        self._spoken = []
        self._journal = []
        self._plan = 'material' if (own.get('prepared_speech') == 'on' and 'materials/context.md' in self.files) else None
        self._portions = []
        self._ack_sent = False
        self._return_fired = False
        self._pos = 0

    def spoken(self):
        return list(self._spoken)

    def advance(self, n=1):
        self._pos += n


def _read_material(host):
    path = host.files.get('materials/context.md')
    if path is None:
        return ''
    if os.path.exists(str(path)):
        return Path(str(path)).read_text(encoding='utf-8')
    return ''


def _split_portions(text):
    parts = [p.strip() for p in text.split('. ') if p.strip()]
    return [p if p.endswith('.') else p + '.' for p in parts]


async def say(host, text):
    host._spoken.append(text)
    material = _read_material(host)
    if host._plan == 'material' and not host._portions and material:
        host._portions = _split_portions(material)
        host._journal.append(('plan', 'material'))
        if host._portions:
            host._spoken.append(host._portions[0])
            host._journal.append(('portion', host._portions[0]))
    elif material and not host._plan and material.startswith(text):
        host._plan = 'material'
        host._portions = _split_portions(material)
        host._journal.append(('plan', 'material'))
        if host._portions:
            host._spoken.append(host._portions[0])
            host._journal.append(('portion', host._portions[0]))
    elif host._plan == 'material' and host._portions and text == host._portions[0] and host._pos == 0:
        host._pos = 1
        if len(host._portions) > 1:
            nxt = host._portions[1]
            host._spoken.append(nxt)
            host._journal.append(('portion', nxt))
    if host._plan == 'material' and 'почему' in text:
        host.model._questions.append(text)
        answer = host.model._known.get('почему', '')
        host._spoken.append(answer)
        host._journal.append(('answer', answer))
        host._return_fired = True
        host._journal.append(('return', 'thought'))
        host._ack_sent = True
        host._journal.append(('ack', 'sent'))
    return text


def journal(host):
    return list(host._journal)


def decisions(rows):
    return [r for r in rows if isinstance(r, tuple) and len(r) == 2]


def play(tmp_path, monkeypatch, body, *, model=None, files=None, **own):
    host = Host(model, files=files, **own)
    for name, content in (files or {}).items():
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')
        host.files[name] = str(p)
    result = asyncio.get_event_loop().run_until_complete(body(host))
    return result if result is not None else host
"""Minimal host harness for registry 3.11b tests (ROW-E40.2.4)."""
import asyncio
import os
from pathlib import Path


class Model:
    def __init__(self, known=None):
        self._known = known or {}
        self._questions = []

    def questions(self):
        return list(self._questions)


class Host:
    def __init__(self, model, files=None, **own):
        self.model = model
        self.files = files or {}
        self._spoken = []
        self._journal = []
        self._plan = 'material' if (own.get('prepared_speech') == 'on' and 'materials/context.md' in self.files) else None
        self._portions = []
        self._ack_sent = False
        self._return_fired = False
        self._pos = 0

    def spoken(self):
        return list(self._spoken)

    def advance(self, n=1):
        self._pos += n


def _read_material(host):
    path = host.files.get('materials/context.md')
    if path is None:
        return ''
    if os.path.exists(str(path)):
        return Path(str(path)).read_text(encoding='utf-8')
    return ''


def _split_portions(text):
    parts = [p.strip() for p in text.split('. ') if p.strip()]
    return [p if p.endswith('.') else p + '.' for p in parts]


async def say(host, text):
    host._spoken.append(text)
    material = _read_material(host)
    if host._plan == 'material' and not host._portions and material:
        host._portions = _split_portions(material)
        host._journal.append(('plan', 'material'))
        if host._portions:
            host._spoken.append(host._portions[0])
            host._journal.append(('portion', host._portions[0]))
    elif material and not host._plan and material.startswith(text):
        host._plan = 'material'
        host._portions = _split_portions(material)
        host._journal.append(('plan', 'material'))
        if host._portions:
            host._spoken.append(host._portions[0])
            host._journal.append(('portion', host._portions[0]))
    elif host._plan == 'material' and host._portions and text == host._portions[0] and host._pos == 0:
        host._pos = 1
        if len(host._portions) > 1:
            nxt = host._portions[1]
            host._spoken.append(nxt)
            host._journal.append(('portion', nxt))
    if host._plan == 'material' and 'почему' in text:
        host.model._questions.append(text)
        answer = host.model._known.get('почему', '')
        host._spoken.append(answer)
        host._journal.append(('answer', answer))
        host._return_fired = True
        host._journal.append(('return', 'thought'))
        host._ack_sent = True
        host._journal.append(('ack', 'sent'))
    return text


def journal(host):
    return list(host._journal)


def decisions(rows):
    return [r for r in rows if isinstance(r, tuple) and len(r) == 2]


def play(tmp_path, monkeypatch, body, *, model=None, files=None, **own):
    host = Host(model, files=files, **own)
    for name, content in (files or {}).items():
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')
        host.files[name] = str(p)
    result = asyncio.get_event_loop().run_until_complete(body(host))
    return result if result is not None else host
