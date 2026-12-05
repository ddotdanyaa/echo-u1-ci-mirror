"""Card ROW-E88.2: the closed table of personal-word forms blocks the public lookup in both directions.

Red before the code fix (6 of the 23 personal forms slip through the controller's gate and the strict
privacy gate: «мной», «мною», «нам», «нас», «наш договор», «наша компания» and the new падежи), green
after: every real personal phrase below must leave the public lookup empty, and a plain public question
must still reach the search. The behaviour is checked through the project's own code
(``ControlledMedia.public_search_allowed`` and ``echo_sync.privacy_gate``) - no stub gate of our own.
"""
import pytest

from echo_sync.controlled_media import ControlledMedia
from echo_sync.privacy_gate import personal_reason, public_lookup_allowed

# The 23 real personal phrases of the acceptance run (22:25): each must block the public lookup.
PERSONAL = [
    'на мою зарплату',
    'сколько мне платить налог',
    'про меня найди',
    'с моими данными',
    'моим долгом',
    'меня уволили',
    'что мне делать',
    'мной',
    'мною',
    'нам',
    'нас',
    'наш договор',
    'наша компания',
    'обо мне',
    'как меня зовут',
    'кто я такой',
    'позвони на +7 912 345-67-89',          # телефон
    'напиши на ivan.petrov@example.com',    # почта
    'меня зовут Игорь, какая ставка НДС?',  # вся реплика с именем из вступления
    'сколько я заработал',
    'моего кредита',
    'нашим детям',
    'нашем доме',
]

# A plain public question: the lookup must stay open (no false refusal).
PUBLIC = 'какой курс доллара'

# Personal forms that block the lookup but lose only the search: the answer still comes from the
# impersonal remainder (the control that the refusal is not a false answer refusal).
PERSONAL_BUT_ANSWERED = [
    'какая самая большая река в нашей стране',
    'что мне почитать о термодинамике',
]


@pytest.mark.parametrize('question', PERSONAL)
def test_personal_form_blocks_public_lookup(question):
    """Every listed personal form leaves the public lookup empty (controller gate + strict gate)."""
    assert ControlledMedia.public_search_allowed(question) is False
    assert public_lookup_allowed(question, mode='strict') is False
    assert personal_reason(question) is not None


def test_public_question_reaches_search():
    """A plain public question still reaches the public search (no false refusal)."""
    assert ControlledMedia.public_search_allowed(PUBLIC) is True
    assert public_lookup_allowed(PUBLIC, mode='strict') is True


@pytest.mark.parametrize('question', PERSONAL_BUT_ANSWERED)
def test_personal_form_blocks_only_the_search(question):
    """These carry a personal form: the lookup is blocked (they lose only the search, not the answer)."""
    assert ControlledMedia.public_search_allowed(question) is False
    assert public_lookup_allowed(question, mode='strict') is False
