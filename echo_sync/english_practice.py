"""U249/U250: English practice mode. The owner's bank (profile key ``english_practice_file``, JSON
``{"english": {"words": [{"en", "ru"}], "sentences": [...]}}``) maps a Russian word or phrase to its English form; entries with
``ru: null`` are reading examples and are never translated. The mode itself (on/off by voice) lives in ``cm_kind._rule_recall``."""
from __future__ import annotations

import json
import re

from . import lang_hint as _lang

_PREFIXES = ('как по английски', 'как же будет', 'как будет', 'как сказать', 'переведи')

# U256: words that carry no meaning of their own and the tail «на английском (это)» are stripped from a реплика
# so the bank entry underneath is found (the general filler rule shared with U254; the list is the engine's DEFAULT_FILLERS).
_FILLERS = frozenset(('так', 'ну', 'а', 'вот', 'итак', 'слушай', 'слушайте', 'скажи', 'скажите', 'подскажи',
                      'подскажите', 'пожалуйста', 'ладно', 'хорошо', 'окей', 'ок', 'эм', 'э', 'и'))
_TAIL = 'на английском'


def _strip(said):
    """Drop the leading filler words and the trailing «на английском (это)»/«но» that wrap the bank entry."""
    words = said.split()
    while words and words[0] in _FILLERS:
        words.pop(0)
    while words and words[-1] in _FILLERS:
        words.pop()
    if len(words) >= 2 and words[-2] == 'на' and words[-1] == 'английском':
        words = words[:-2]
    if len(words) >= 3 and words[-3] == 'на' and words[-2] == 'английском' and words[-1] in ('это', 'но'):
        words = words[:-3]
    while words and words[-1] in _FILLERS:
        words.pop()
    return ' '.join(words)


# U255: the mode command is the WHOLE utterance after case/space/trailing-punctuation
# normalization - words inside a longer реплика never toggle the mode.
COMMAND_ON = 'тренировка английского'
COMMAND_OFF = 'тренировка английского завершена'


def command(text):
    """'on' / 'off' / None: the English-practice mode command when the whole utterance matches."""
    said = normalize(text)
    if said == COMMAND_ON:
        return 'on'
    if said == COMMAND_OFF:
        return 'off'
    return None


def normalize(text):
    """casefold, ё->е, no punctuation, one space between words, no filler words, no «на английском (это)» tail, no question prefix."""
    folded = re.sub(r'[^\w\s]|_', ' ', str(text or '').casefold().replace('ё', 'е').replace('-', ' '))
    folded = ' '.join(folded.split())
    folded = _strip(folded)
    for prefix in _PREFIXES:
        if folded.startswith(prefix + ' '):
            folded = folded[len(prefix) + 1:]
            break
    return folded


class Bank(dict):
    """The bank {normalized ru: en or [en, ...]} (U260: ``back`` is the other direction, {normalized en: [ru as the owner wrote it]}, one bank for both)."""

    def __init__(self):
        super().__init__()
        self.back = {}


def _english_key(text):
    return ' '.join(re.sub(r"[^a-z0-9'\s]|_", ' ', str(text or '').casefold()).split())


def is_english(text):
    """U260: is the utterance English: the product's own alphabet-and-words verdict (``lang_hint``), at least one Latin letter, none of the other kind (a mixed utterance is the Russian kind)."""
    text = str(text or '')
    return bool(re.search(r'[A-Za-z]', text)) and _lang.lang_hint(text) in ('en', 'none')


def translate_back(bank, text):
    """U260: the Russian form of an English word or phrase of the bank (several: a question naming them); None when the bank has none."""
    found = bank.back.get(_english_key(text)) if bank and hasattr(bank, 'back') else None
    if not found:
        return None
    return found[0] if len(found) == 1 else ' или '.join(found) + '?'


def hint(text):
    """U258: what a single word the bank does not know is told: how to ask for it."""
    return f'Как по-английски {normalize(text)}?'


def load(path):
    """The bank {normalized ru: en or [en, ...]}; None when the file is missing or broken (the call goes on without the mode)."""
    try:
        with open(path, encoding='utf-8') as handle:
            data = json.load(handle)
        section = data['english']
        bank = Bank()
        for kind in ('words', 'sentences'):
            for entry in section.get(kind) or []:
                ru, en = entry.get('ru'), entry.get('en')
                if ru and en:
                    ru_forms = bank.back.setdefault(_english_key(en), [])
                    if str(ru).strip() not in ru_forms:
                        ru_forms.append(str(ru).strip())
                    key = normalize(ru)
                    if key in bank:
                        existing = bank[key]
                        if isinstance(existing, list):
                            if en not in existing:
                                existing.append(en)
                        else:
                            bank[key] = [existing, en] if en != existing else existing
                    else:
                        bank[key] = en
        return bank
    except Exception:
        import logging
        logging.getLogger(__name__).warning('echo-sync english practice bank not loaded: %s', path, exc_info=True)
        return None


def answer(bank, text):
    """The English form of a spoken Russian word or phrase: the exact entry, else the only entry holding exactly the spoken words.
    When several translations match, a short question asking for the context ('Job или work?'); None when none matches."""
    if not bank:
        return None
    said = normalize(text)
    if said in bank:
        value = bank[said]
        if isinstance(value, list):
            return ' или '.join(value) + '?'
        return value
    words = set(said.split())
    found = {en for ru, en in bank.items() if words and words == set(ru.split())}
    if len(found) == 1:
        return found.pop()
    if len(found) > 1:
        return ' или '.join(sorted(found)) + '?'
    return None


def prefix(bank, text):
    """Is ``text`` (normalized) a proper prefix of some bank entry's Russian words? A fragment of a phrase the owner is still saying."""
    if not bank:
        return False
    said = normalize(text)
    if not said or said in bank:
        return False
    words = said.split()
    for ru in bank:
        ru_words = ru.split()
        if len(words) < len(ru_words) and words == ru_words[:len(words)]:
            return True
    return False
