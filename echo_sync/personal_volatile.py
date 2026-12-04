"""N135 (E72.1, E16): a PERSONAL question about data that changes («сколько у меня сейчас на счету», «какая у меня погода») has no answer here: the system knows neither the account, nor the sky over this person.

Pure, no model, no search, no I/O. ``personal_volatile(text)`` is the class of the ear's text («account», «weather», ...) or None, decided in microseconds; ``honest_reply`` is the short template said at once instead of
8 s of silence and «Нет ответа». Strict on purpose: it fires only on a question that is about «me» AND a thing of this list, and never on a task («если у меня на счету 5000, сколько ...»), a number given, or a stable fact.
D-1 (the caveat «по памяти») is two variants of the reply, ``plain`` (default, the coordinator's standing choice) and ``hedged``: both are pinned by the tests, the owner picks. Inert: nobody imports it until a flag does.
"""
from __future__ import annotations

import re

from .textutil import norm_words

_MINE = frozenset('мой моя мое мои моего моей моим моих мою мне меня я'.split())
_HYPOTHESIS = frozenset('если допустим представим представь пусть предположим предположим допустим например'.split())
_DIGITS = re.compile(r'\d')
_HOWTO = frozenset('как такое объясни объясните расскажи расскажите почему зачем'.split())      # a how-to or a definition is a question of the world, not of the listener's data
_ASKING = frozenset('сколько какая какой какое какие каков где что когда скажи подскажи посмотри проверь есть ли'.split())

# kind -> (phrases as word tuples that must all be present as a sequence-free set, words that name the thing)
_KINDS = (
    ('account', frozenset('счету счете баланс балансе остаток остатке карте кошельке зарплата зарплату'.split())),
    ('weather', frozenset('погода погоду погоде градусов температура температуре дождь дождь снег'.split())),
    ('calendar', frozenset('календаре календарь расписании расписание встреча встречи встреч планы задачи'.split())),
    ('mail', frozenset('письма писем сообщений сообщения почте уведомлений'.split())),
    ('place', frozenset('нахожусь местоположение геолокация'.split())),
    ('body', frozenset('пульс давление шагов шаги сон сна калорий'.split())),
    ('parcel', frozenset('посылка посылку заказ заказа доставка курьер'.split())),
)
_HERE = frozenset('у меня мне мой моя мои мое моя моего моей моих мою тут здесь за окном'.split())
_ASKS_THING = {'weather': frozenset('у меня за окном здесь тут'.split())}


def personal_volatile(text):
    """The kind of a personal question about changing data, or None (a task, a number given, another person, a stable fact)."""
    words = norm_words(text)
    if not words or len(words) > 14:
        return None
    if _DIGITS.search(str(text)) or any(word in _HYPOTHESIS for word in words):
        return None
    spoken = set(words)
    if spoken & _HOWTO:
        return None
    if not (spoken & (_MINE - {'мне'}) or spoken & {'здесь', 'тут', 'окном'}):      # «мне» alone is a dative of a request («где мне найти...»), not a thing of mine
        return None
    if not (spoken & _ASKING or '?' in str(text)):
        return None
    if 'где' in spoken and 'я' in spoken and spoken & {'сейчас', 'нахожусь', 'сегодня'} and len(words) <= 5:
        return 'place'                       # «где я сейчас», «где я нахожусь»
    for kind, names in _KINDS:
        if spoken & names:
            if kind == 'weather' and not (spoken & _ASKS_THING['weather']):
                return None                  # «какая погода в Казани» has a place and a search, not this
            if kind == 'place':
                continue
            if kind in ('account', 'calendar', 'mail', 'body', 'parcel') and not spoken & ((_MINE - {'мне'}) | {'тут', 'здесь'}):
                return None
            return kind
    return None


_REPLY = {
    'account': 'У меня нет доступа к вашему счёту. Остаток посмотрите в приложении банка.',
    'weather': 'Я не вижу, какая погода у вас. Посмотрите в приложении или за окном.',
    'calendar': 'Я не вижу ваш календарь. Откройте его в телефоне.',
    'mail': 'Я не вижу вашу почту. Откройте её на телефоне.',
    'place': 'Я не знаю, где вы сейчас. Это видно на карте в телефоне.',
    'body': 'У меня нет ваших показаний. Посмотрите их в приложении часов.',
    'parcel': 'Я не вижу ваш заказ. Статус смотрите в приложении магазина.',
}
_HEDGE = ' Это меняется, по памяти я не скажу.'
VARIANTS = ('plain', 'hedged')


def honest_reply(kind, variant='plain'):
    """The short truthful sentence for ``kind`` (None for an unknown kind). Phrases of up to 12 words, no digits, no abbreviations: it is spoken. ``hedged`` adds that memory will not do for this."""
    if variant not in VARIANTS:
        raise ValueError(variant)
    text = _REPLY.get(kind)
    return None if text is None else text + (_HEDGE if variant == 'hedged' else '')
