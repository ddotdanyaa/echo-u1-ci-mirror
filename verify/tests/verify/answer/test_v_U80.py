"""V4 U80: an answer built on a found source names the date it was checked («проверено …»). Registry 4.09c (tests/registry/test_fn_4_09c.py) carries the same
scene as a strict xfail; here it is a plain test. Real serve + controller of the registry's stand (_h4), only the cloud, the search and the clock are scripted."""
import os
import re
import sys

_TESTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _p in (_TESTS, os.path.join(_TESTS, 'registry')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _h4 as H                                                          # noqa: E402

STABLE = 'Что сказано в статье 214 Гражданского кодекса об аренде?'
SOURCE = {'url': 'https://example.org/gk214', 'title': 'Статья 214', 'text': 'Статья 214 велит платить за пользование чужим имуществом.'}
CHECKED = re.compile(r'проверено|по состоянию на|на дату проверки|актуально на', re.I)


class Search:
    def __init__(self, rows):
        self.rows, self.asked = rows, []

    def search(self, question, limit, home, timeout=None, force_refresh=False):
        self.asked.append(question)
        return {'success': True, 'data': {'web': self.rows}}


def play(tmp_path, monkeypatch, question, answer, rows):
    search, model = Search(rows), H.Model(lambda q, request: answer)

    async def body(host):
        host.search_module = search
        await H.say(host, question)
        await host.advance(4)
        return host.spoken(), H.journal(host)
    spoken, journal = H.play(tmp_path, monkeypatch, body, model=model)
    return search, model, spoken, journal


def test_an_answer_by_a_found_source_names_the_date_it_was_checked(tmp_path, monkeypatch):
    search, model, spoken, rows = play(tmp_path, monkeypatch, STABLE, SOURCE['text'], [SOURCE])
    assert search.asked == [STABLE] and spoken and 'статья 214' in spoken[0].casefold(), f'U80 precondition: the source did not reach the answer: {search.asked} {spoken}'
    assert 'example.org/gk214' in str(model.requests[0].request), 'U80 precondition: the found source reached the model'
    assert CHECKED.search(' '.join(spoken)), f'U80: the answer does not say when it was checked: {spoken[:2]}'


def test_an_answer_with_no_source_says_no_date_of_check(tmp_path, monkeypatch):
    search, model, spoken, rows = play(tmp_path, monkeypatch, STABLE, 'Без проверки статья 214 велит платить за пользование чужим имуществом.', [])
    assert spoken and not re.search(r'проверено|по состоянию на|на дату проверки', ' '.join(spoken), re.I), f'U80: a date of check is claimed for an answer with no source: {spoken[:2]}'
