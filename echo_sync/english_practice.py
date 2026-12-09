"""U249/U250: English practice mode. The owner's bank (profile key ``english_practice_file``, JSON
``{"english": {"words": [{"en", "ru"}], "sentences": [...]}}``) maps a Russian word or phrase to its English form; entries with
``ru: null`` are reading examples and are never translated. The mode itself (on/off by voice) lives in ``cm_kind._rule_recall``."""
from __future__ import annotations

import json
import re

_PREFIXES = ('как по английски', 'как будет', 'как сказать', 'переведи')
# U256: the tail «на английском (это)» and the filler words around the bank entry are stripped so the entry is found.
_TAIL = re.compile(r'\bна английском\b(?:\s+это)?\s*$', re.UNICODE)


def _fillers():
    try:
        from .settings import DEFAULT_FILLERS
        return tuple(DEFAULT_FILLERS)
    except Exception:
        return ('так', 'ну', 'а', 'вот', 'итак', 'слушай', 'слушайте', 'скажи', 'скажите', 'подскажи',
                'подскажите', 'пожалуйста', 'ладно', 'хорошо', 'окей', 'ок', 'эм', 'э', 'и')


def normalize(text):
    """casefold, ё->е, no punctuation, one space between words, no question prefix, no «на английском» tail, no filler words."""
    folded = re.sub(r'[^\w\s]|_', ' ', str(text or '').casefold().replace('ё', 'е').replace('-', ' '))
    folded = ' '.join(folded.split())
    for prefix in _PREFIXES:
        if folded.startswith(prefix + ' '):
            folded = folded[len(prefix) + 1:]
            break
    folded = _TAIL.sub('', folded)
    words = folded.split()
    fillers = _fillers()
    kept = [w for w in words if w not in fillers]
    return ' '.join(kept)


def load(path):
    """The bank {normalized ru: en}; None when the file is missing or broken (the call goes on without the mode)."""
    try:
        with open(path, encoding='utf-8') as handle:
            data = json.load(handle)
        section = data['english']
        bank = {}
        for kind in ('words', 'sentences'):
            for entry in section.get(kind) or []:
                ru, en = entry.get('ru'), entry.get('en')
                if ru and en:
                    bank.setdefault(normalize(ru), en)
        return bank
    except Exception:
        import logging
        logging.getLogger(__name__).warning('echo-sync english practice bank not loaded: %s', path, exc_info=True)
        return None


def _tail(text):
    return re.sub(r'\bна английском\b(?:\s+это)?\s*$', '', text, flags=re.UNICODE)


def _clean(said, bank):
    """U256: drop the «на английском (это)» tail and every word that is not part of a bank entry (fillers and other noise around the entry)."""
    said = _tail(said)
    if not bank:
        return said
    entry_words = set()
    for ru in bank:
        entry_words.update(ru.split())
    words = said.split()
    kept = [w for w in words if w in entry_words]
    return ' '.join(kept) if kept else said


def answer(bank, text):
    """The English form of a spoken Russian word or phrase: the exact entry, else the only entry holding all the spoken words; or None."""
    if not bank:
        return None
    said = _clean(normalize(text), bank)
    if said in bank:
        return bank[said]
    words = set(said.split())
    found = {en for ru, en in bank.items() if words and words <= set(ru.split())}
    return found.pop() if len(found) == 1 else None
