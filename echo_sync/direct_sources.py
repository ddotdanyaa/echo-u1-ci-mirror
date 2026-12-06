"""E58.1: the Central Bank exchange rate without a model. Data kept in memory; the source is an argument, never a network call."""
import datetime

_MONTHS_GENITIVE = [
    'января', 'февраля', 'марта', 'апреля', 'мая', 'июня',
    'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря',
]

_STATE = {}


def reset():
    _STATE.clear()


def warm(fetch):
    try:
        data = fetch()
        date_str = data['Date'][:10]
        valute = data['Valute']
        if not isinstance(valute, dict):
            raise ValueError('bad shape')
        _STATE['valute'] = valute
        _STATE['date'] = datetime.date.fromisoformat(date_str)
        return True
    except Exception:
        return False


def _tokenize(text):
    text = text.lower().replace('ё', 'е')
    return text.split()


_DATE_WORDS = {'вчера', 'позавчера', 'завтра', 'прошлой', 'прошлом', 'прошлого', 'был', 'была', 'будет', 'на', 'дату'}
_NEGATION_WORDS = {'не', 'нет', 'без'}


def _currency(tokens):
    for token in tokens:
        if token.startswith('доллар'):
            return 'USD', 'доллар'
        if token.startswith('евро'):
            return 'EUR', 'евро'
        if token.startswith('иен') or token.startswith('йен'):
            return 'JPY', 'иен'
    return None, None


def lookup(text, now):
    if 'valute' not in _STATE or 'date' not in _STATE:
        return None
    data_date = _STATE['date']
    if (now.date() - data_date).days > 4:
        return None
    tokens = _tokenize(text)
    if 'курс' not in tokens:
        return None
    code, name = _currency(tokens)
    if code is None:
        return None
    for token in tokens:
        if token in _DATE_WORDS:
            return None
        if token in _NEGATION_WORDS:
            return None
    entry = _STATE['valute'].get(code)
    if entry is None:
        return None
    nominal = entry.get('Nominal', 1)
    value = entry.get('Value')
    if value is None:
        return None
    amount = '{:.2f}'.format(float(value)).replace('.', ',')
    day = '{} {}'.format(data_date.day, _MONTHS_GENITIVE[data_date.month - 1])
    if nominal != 1:
        return 'Курс {} по данным Центробанка на {} за {} {} {} рубля.'.format(
            name, day, nominal, name, amount)
    return 'Курс {} по данным Центробанка на {} {} рубля.'.format(name, day, amount)
