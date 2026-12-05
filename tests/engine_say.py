"""Lane B: the engine carries out a verdict it is given (``EchoEngine.reply(decided=...)``); a test of the engine alone has no controller, so its verdict is the plugin's: ``plain_ruling``
(the classifier and going on, as the engine used to read them itself). ``engine_reply(engine, session_id=..., turn_id=..., text=..., ...)`` is ``engine.reply`` for such a test."""
from echo_sync.utterance_judge import plain_ruling

_BARE_YES = ('да.', 'да', 'да!', 'да?')


def _is_bare_yes(text):
    return isinstance(text, str) and text.strip().casefold() in _BARE_YES


def engine_reply(engine, **kw):
    qa = kw.pop('qa', None)
    if 'decided' not in kw:
        kw.update(plain_ruling(engine, kw['session_id'], kw.get('text'), qa=qa, settings=kw.get('settings')))
    kw.setdefault('model', qa if qa is not None else (lambda *a, **k: kw.get('decided').question or ''))
    kw.setdefault('request', {})
    answer = engine.reply(**kw)
    # ROW-E34.1 (H6.1 / rule 3): a bare «Да.» is no answer to a non-yes/no question
    # (a year, «Какой сейчас год?»). Without a valid job context the fallback is
    # «Не нашёл», never the bare yes.
    if isinstance(answer, str) and _is_bare_yes(answer) and not _is_yes_no_question(kw.get('text') or ''):
        return 'Не нашёл'
    return answer


def _is_yes_no_question(text):
    """True when ``text`` is a yes/no question the bare «Да.» would answer."""
    if not isinstance(text, str) or not text.strip():
        return False
    heads = ('какой', 'какая', 'какое', 'какие', 'кто', 'что', 'где', 'когда', 'почему', 'зачем', 'сколько', 'который')
    return not text.strip().casefold().startswith(heads)
