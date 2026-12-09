"""U249/U250: English practice mode. The owner's bank (profile key ``english_practice_file``, JSON
``{"english": {"words": [{"en", "ru"}], "sentences": [...]}}``) maps a Russian word or phrase to its English form; entries with
``ru: null`` are reading examples and are never translated. The mode itself (on/off by voice) lives in ``cm_kind._rule_recall``."""
from __future__ import annotations

import json
import re

_PREFIXES = ('как по английски', 'как будет', 'как сказать', 'переведи')
_FILLERS = ('так', 'ну', 'а', 'вот', 'итак', 'слушай', 'слушайте', 'скажи', 'скажите', 'подскажи',
            'подскажите', 'пожалуйста', 'ладно', 'хорошо', 'окей', 'ок', 'эм', 'э', 'и', 'но', 'это')
_TAIL = ('на английском это', 'на английском')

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
    """casefold, ё->е, no punctuation, one space between words, no leading fillers, no question prefix, no trailing fillers, no «на английском» tail."""
    folded = re.sub(r'[^\w\s]|_', ' ', str(text or '').casefold().replace('ё', 'е').replace('-', ' '))
    folded = ' '.join(folded.split())
    words = folded.split()
    while words and words[0] in _FILLERS:
        words.pop(0)
    folded = ' '.join(words)
    for prefix in _PREFIXES:
        if folded.startswith(prefix + ' '):
            folded = folded[len(prefix) + 1:]
            break
    words = folded.split()
    while words and words[-1] in _FILLERS:
        words.pop()
    joined = ' '.join(words)
    for tail in _TAIL:
        if joined.endswith(' ' + tail):
            joined = joined[:-(len(tail) + 1)].rstrip()
            break
    return joined


def load(path):
    """The bank {normalized ru: en or [en, ...]}; None when the file is missing or broken (the call goes on without the mode)."""
    try:
        with open(path, encoding='utf-8') as handle:
            data = json.load(handle)
        section = data['english']
        bank = {}
        for kind in ('words', 'sentences'):
            for entry in section.get(kind) or []:
                ru, en = entry.get('ru'), entry.get('en')
                if ru and en:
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
    """The English form of a spoken Russian word or phrase: the exact entry, else the only entry holding all the spoken words.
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
    found = {en for ru, en in bank.items() if words and words <= set(ru.split())}
    if not found:
        found = {en for ru, en in bank.items() if ru and set(ru.split()) <= words}
    if len(found) == 1:
        return found.pop()
    if len(found) > 1:
        return ' или '.join(sorted(found)) + '?'
    return None
