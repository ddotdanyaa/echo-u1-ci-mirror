"""w9-safe (N174): what may leave the laptop for the PUBLIC lookup (the keyless search behind ``echo_quick_lookup``, a third party).

``ControlledMedia.public_lookup_allowed`` (the gate of ``NativeMediaSocket._lookup`` and of ``prefetch_candidate``) knows «мой», «у меня», «что я»,
«обо мне» and lets through the rest of the first person: «сколько МНЕ платят», «как МЕНЯ зовут», «найди МОЮ справку», «с МОИМ заказом», «КТО я»,
«сколько Я должен» - and a phone number or an e-mail said aloud. This gate keeps that gate and adds: every case of «я»/«мой» the controller's
own ``_FIRST_PERSON_WORDS`` lists (so a refused question takes the designed way: ``impersonal`` cuts the frame and looks up what is public),
«я» after a question word, and contact or document data (an e-mail, a phone number, a card number, digits after паспорт/СНИЛС/ИНН/полис).
Plural «мы/нас/наш» is NOT added: «какая у нас в стране ставка НДС» is public; the owner decides (report w9-safe, D-safe-1).
Pure, no I/O, a few µs. Off until the coordinator applies the patch of the report (``ControlledMedia.privacy_gate``, default 'base').

ROW-E41.3: ``public_lookup_request`` is the point where an utterance is offered to the public lookup. Only an utterance that passed the
admission as a question (``gate_admit_as_question``) is sent; a foreign utterance not addressed to the owner is not a question and is dropped.
"""
import re

MODES = ('base', 'strict')
# The base gate, copied from controlled_media.py (_PERSONAL_QUERY + «обо мне»), so 'base' here is exactly the controller's answer.
_BASE = re.compile(r'\b(?:мой|моя|мо[её]|моего|моей|моих|моему|мо[её]м|мои)\b|\bу\s+меня\b|\b(?:что|где|когда|как|кому|зачем)\s+я\b|\bобо?\s+мне\b', re.I)
# Every oblique form of the first person singular (the controller's _FIRST_PERSON_WORDS + «мною/моею»), and «я» after any question word. A bare «я» is
# NOT one: «нет, я хотел спросить про насекомое», «вот я сегодня не выспался» are the speaker's frame (16 tests of the suite pin it: report, D-safe-2).
_FIRST_PERSON = re.compile(r'\b(?:мне|меня|мной|мною|мой|моя|мо[её]|моего|моей|моею|моих|моему|мо[её]м|мои|моим|моими|мою|наш|наше|наша|наши|нашего|нашей|наших|нашему|нашем|нашим|нашими|нашу|нам|нас|нами)\b'
                           r'|\b(?:кто|что|где|когда|как|кому|кого|чем|чего|зачем|почему|сколько|куда|откуда|какой|какая|какое|какие|ли)\s+(?:же\s+|вообще\s+|теперь\s+)?я\b', re.I)
_EMAIL = re.compile(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)+')
# A phone: +7 / 8 / 7 and ten digits, any spaces, dashes, brackets between them; or ten-eleven digits in a row starting with 9 (a mobile said without its 8).
_PHONE = re.compile(r'(?<![\d.,])(?:\+?[78][\s\-()]*)?\(?9\d{2}\)?(?:[\s\-]*\d){7}(?![\d.,])')
# A card: 16 digits (13-19), in groups of four or in one run.
_CARD = re.compile(r'(?<![\d.,])\d{4}(?:[\s\-]?\d{4}){2}[\s\-]?\d{1,7}(?![\d.,])')
_DOCUMENT = re.compile(r'\b(?:паспорт\w*|снилс\w*|инн|полис\w*)\b\D{0,12}\d(?:[\s\-]?\d){5,}', re.I)


def base_allowed(question):
    """The controller's gate as it is today (``ControlledMedia.public_lookup_allowed``)."""
    return not _BASE.search(str(question))


def personal_reason(question):
    """Why ``question`` must not go to the public lookup: 'first_person', 'email', 'phone', 'card', 'document', or ``None``."""
    text = str(question)
    if _BASE.search(text) or _FIRST_PERSON.search(text):
        return 'first_person'
    for name, rule in (('email', _EMAIL), ('document', _DOCUMENT), ('card', _CARD), ('phone', _PHONE)):
        if rule.search(text):
            return name
    return None


def public_lookup_allowed(question, mode='strict'):
    """May ``question`` go to the public lookup? ``mode`` 'base': the controller's answer today; 'strict': this module's (MODES)."""
    if mode not in MODES:
        raise ValueError('Unknown privacy gate mode')
    return base_allowed(question) if mode == 'base' else personal_reason(question) is None


def gate_admit_as_question(utterance):
    """ROW-E41.3: the named gate of the acceptance. An utterance is admitted as a question when ``question_lead._read`` can read a
    question out of it (a command, a remark addressed to someone else, small talk read as None are not). Falls back to the lead being
    present when the analyzer is unavailable, and to a plain question shape (a trailing «?» or a question word at the start) when the
    lead reads nothing — a public question like «какая самая большая река в нашей стране» keeps its answer while only the search is dropped."""
    try:
        from .question_lead import _read
        if _read(utterance) is not None:
            return True
    except Exception:
        try:
            from .question_lead import lead
            if lead(utterance) is not None:
                return True
        except Exception:
            pass
    text = str(utterance).strip().lower()
    if text.endswith('?'):
        return True
    if re.match(r'(?:кто|что|где|когда|как|какой|какая|какое|какие|сколько|почему|зачем|куда|откуда|ли|кому|чего|чем|кого)\b', text):
        return True
    return False


def public_lookup_request(utterance):
    """ROW-E41.3: the point where an utterance is offered to the public lookup. Only what passed the admission as a question is sent,
    and only what the strict privacy gate lets through (E88: every case form of the first person, «наш», «я» inside a phrase, contact
    and document data). ``public_lookup_allowed`` does not cut foreign speech by definition, so the named gate does that cutting."""
    return gate_admit_as_question(utterance) and public_lookup_allowed(utterance)
