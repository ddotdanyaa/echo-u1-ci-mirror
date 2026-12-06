"""V U49 (P0): the web search of the reserve has a living second road. Groq's browser_search answered 401 in the measure of 03.12; the backlog row asks for Tavily or Gemini in
``reserve_search.py`` behind the Groq roads, in the same row shape the call's lookup takes for a source (url / title / text).

Coordinator's ruling of 06 Dec (P2: how the neighbouring mechanic works): the order is the Groq roads, then Tavily (key ``TAVILY_API_KEY`` of the same provider file ``reserve_text.read_keys`` reads), then Gemini
(``GEMINI_API_KEY``, the native ``generateContent`` with the ``google_search`` tool). A road that refuses rests as the others do (``reserve_text.REST_S``). No network: ``post`` is the test's.
Red on claude/one: ``search`` knows only the two Groq keys, so with Groq refused it returns no row, and ``read_keys`` drops a Tavily line.
"""
import pytest

from echo_sync import reserve_search, reserve_text

TAVILY_URL_PART = 'tavily'
GEMINI_URL_PART = 'generativelanguage.googleapis.com'


@pytest.fixture(autouse=True)
def _fresh():
    reserve_text._REST.clear()
    yield
    reserve_text._REST.clear()


def _post(asked, tavily=None, gemini=None):
    def post(url, headers, body, timeout):
        asked.append(url)
        if TAVILY_URL_PART in url:
            if tavily is None:
                raise reserve_text.ReserveError('http_401')
            return tavily
        if GEMINI_URL_PART in url:
            if gemini is None:
                raise reserve_text.ReserveError('http_403')
            return gemini
        raise reserve_text.ReserveError('http_401')      # a Groq road: refused
    return post


TAVILY_ANSWER = {'answer': 'Курс доллара ЦБ 90,5 рубля.', 'results': [{'url': 'https://www.cbr.ru/currency_base/daily/', 'title': 'ЦБ РФ', 'content': 'Официальные курсы валют на 5 декабря.'}]}
GEMINI_ANSWER = {'candidates': [{'content': {'parts': [{'text': 'Столица Австралии - Канберра.'}]},
                                 'groundingMetadata': {'groundingChunks': [{'web': {'uri': 'https://example.org/canberra', 'title': 'Canberra'}}]}}]}


def test_with_groq_refused_the_tavily_road_gives_a_row_the_call_takes_for_a_source():
    asked = []
    keys = {'GROQ_API_KEY': 'g1', 'GROQ_API_KEY_2': 'g2', 'TAVILY_API_KEY': 'tv'}
    rows = reserve_search.search('Какой курс доллара', keys=keys, post=_post(asked, tavily=TAVILY_ANSWER), clock=lambda: 10.0)
    assert rows, 'U49: Groq refused and the Tavily key is there, but the search gave no row; asked: %s' % asked
    assert rows[0]['url'] == 'https://www.cbr.ru/currency_base/daily/' and set(rows[0]) >= {'url', 'title', 'text'}
    assert '90,5' in rows[0]['text']
    assert any(TAVILY_URL_PART in url for url in asked) and not any(GEMINI_URL_PART in url for url in asked), asked
    assert not any(TAVILY_URL_PART in url for url in asked[:1]), 'the Groq roads are asked before Tavily'


def test_with_no_tavily_key_the_gemini_road_answers_with_the_address_it_grounded_on():
    asked = []
    keys = {'GROQ_API_KEY': 'g1', 'GEMINI_API_KEY': 'gm'}
    rows = reserve_search.search('Столица Австралии', keys=keys, post=_post(asked, gemini=GEMINI_ANSWER), clock=lambda: 10.0)
    assert rows, 'U49: Groq refused and the Gemini key is there, but the search gave no row; asked: %s' % asked
    assert rows[0]['url'] == 'https://example.org/canberra' and 'Канберра' in rows[0]['text']


def test_a_tavily_road_that_refuses_rests_and_the_next_road_is_asked():
    asked = []
    keys = {'TAVILY_API_KEY': 'tv', 'GEMINI_API_KEY': 'gm'}
    post = _post(asked, tavily=None, gemini=GEMINI_ANSWER)
    first = reserve_search.search('вопрос', keys=keys, post=post, clock=lambda: 10.0)
    assert first and first[0]['url'] == 'https://example.org/canberra', first
    asked.clear()
    reserve_search.search('вопрос', keys=keys, post=post, clock=lambda: 11.0)
    assert not any(TAVILY_URL_PART in url for url in asked), 'the road that said no is not asked again at once: %s' % asked


def test_no_road_at_all_is_still_no_row():
    assert reserve_search.search('вопрос', keys={}, post=_post([])) == []


def test_the_providers_file_gives_the_tavily_key_to_the_reserve(tmp_path, monkeypatch):
    env = tmp_path / 'providers.env'
    env.write_text('GROQ_API_KEY=g1\nTAVILY_API_KEY="tv-secret"\nOTHER=1\n', encoding='utf-8')
    monkeypatch.setenv(reserve_text.ENV_VAR, str(env))
    keys = reserve_text.read_keys()
    assert keys.get('TAVILY_API_KEY') == 'tv-secret' and keys.get('GROQ_API_KEY') == 'g1' and 'OTHER' not in keys, sorted(keys)
