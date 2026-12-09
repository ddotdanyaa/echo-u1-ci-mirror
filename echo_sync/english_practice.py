"""U249/U250: English practice mode. The owner's bank (profile key ``english_practice_file``, JSON
``{"english": {"words": [{"en", "ru"}], "sentences": [...]}}``) maps a Russian word or phrase to its English form; entries with
``ru: null`` are reading examples and are never translated. The mode itself (on/off by voice) lives in ``cm_kind._rule_recall``."""
from __future__ import annotations

import json
import re
from . import lang_hint

_PREFIXES = ('как по английски', 'как будет', 'как сказать', 'переведи')


def normalize(text):
    """casefold, ё->е, no punctuation, one space between words, no question prefix."""
    folded = re.sub(r'[^\w\s]|_', ' ', str(text or '').casefold().replace('ё', 'е').replace('-', ' '))
    folded = ' '.join(folded.split())
    for prefix in _PREFIXES:
        if folded.startswith(prefix + ' '):
            return folded[len(prefix) + 1:]
    return folded


def load(path):
    """The bank with 'ru' and 'en' mappings; None when the file is missing or broken (the call goes on without the mode)."""
    try:
        with open(path, encoding='utf-8') as handle:
            data = json.load(handle)
        section = data['english']
        bank = {'ru': {}, 'en': {}}
        for kind in ('words', 'sentences'):
            for entry in section.get(kind) or []:
                ru, en = entry.get('ru'), entry.get('en')
                if ru and en:
                    bank['ru'].setdefault(normalize(ru), en)
                    bank['en'].setdefault(normalize(en), ru)
        return bank
    except Exception:
        import logging
        logging.getLogger(__name__).warning('echo-sync english practice bank not loaded: %s', path, exc_info=True)
        return None


def answer(bank, text):
    """The translated form of a spoken word or phrase: the exact entry, else the only entry holding all the spoken words; or None."""
    if not bank:
        return None
    lang = lang_hint.lang_hint(text)
    is_en = (lang == 'en' or (lang == 'none' and bool(re.search(r'[A-Za-z]', str(text)))))
    sub_bank = bank.get('en' if is_en else 'ru', {})
    if not sub_bank:
        if isinstance(bank, dict) and 'ru' not in bank:
            sub_bank = bank
            is_en = False
        else:
            return None

    said = normalize(text)
    if said in sub_bank:
        return sub_bank[said]
    words = set(said.split())
    if not words:
        return None
    if is_en:
        found = {ru for en_key, ru in sub_bank.items() if words <= set(en_key.split())}
    else:
        found = {en for ru_key, en in sub_bank.items() if words <= set(ru_key.split())}
    return found.pop() if len(found) == 1 else None
