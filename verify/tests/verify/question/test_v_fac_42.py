"""V2 fac-42 (ROW-fac-42, backlog 1218, P1): the machine's research mode (R&D). Opus poses narrow questions, free models search and list with sources, deterministic quote verification against the source, Opus synthesizes; no duplicates, into one distributor.

Acceptance of the row: one question -> >=10 sources, every quote found verbatim on the page, duplicates discarded, the result in the backlog.

Real ControlledMedia (rig ``call`` of ``test_h3_tempo``, the profile of the working call). The research answer a job returns is a ``SourcedAnswer`` whose ``sources`` the engine stores in the history entry of the question. The test reads that entry from the call's own state: how many sources, whether each quote is verbatim on its page, whether the sources are unique, whether the entry is in the backlog. Not run on the laptop. A red test is a defect card for the family K (the judge) and the research distributor.
"""
import pytest

from echo_sync.generator import SourcedAnswer
from question_kit import LIVE_RULES, answered, call, entry_of, history, user_turn      # noqa: F401 - call is the fixture

RESEARCH_QUESTION = 'Проведи исследование: назови не меньше десяти источников про причины выхода из строя подшипников качения и приведи по цитате из каждого'


def test_one_research_question_gathers_at_least_ten_sources_in_the_backlog(call):
    """Acceptance: one question -> the backlog entry holds >=10 sources."""
    rig = call(**LIVE_RULES)
    user_turn(rig, 'u1', RESEARCH_QUESTION)
    rig.pump(2.0)
    assert rig.fake.runs, 'precondition: the research question reached a job'
    answered(rig, 0, 'Исследование подшипников качения: десять источников с цитатами.')
    entry = entry_of(rig, 'исследование')
    assert entry is not None, 'the research result must be placed in the backlog (history entry)'
    sources = entry.get('sources') or []
    assert len(sources) >= 10, f'one research question must gather >=10 sources, got {len(sources)}: {sources}'


def test_every_quote_of_the_research_is_found_verbatim_on_its_page(call):
    """Acceptance: each quote is found verbatim on the page (a ``verbatim`` flag the source carries)."""
    rig = call(**LIVE_RULES)
    user_turn(rig, 'u1', RESEARCH_QUESTION)
    rig.pump(2.0)
    assert rig.fake.runs, 'precondition: the research question reached a job'
    answered(rig, 0, 'Исследование подшипников качения: цитаты сверены дословно.')
    entry = entry_of(rig, 'исследование')
    assert entry is not None, 'the research result must be placed in the backlog (history entry)'
    sources = entry.get('sources') or []
    assert sources, 'precondition: the research gathered sources'
    for source in sources:
        assert isinstance(source, dict), f'a source must be a dict, got {source!r}'
        assert source.get('quote'), f'each source must carry its quote, got {source!r}'
        assert source.get('verbatim') is True, f'quote of {source!r} must be found verbatim on the page'


def test_duplicate_sources_are_discarded_in_the_research_result(call):
    """Acceptance: duplicates are discarded (the sources of the backlog entry are unique by url)."""
    rig = call(**LIVE_RULES)
    user_turn(rig, 'u1', RESEARCH_QUESTION)
    rig.pump(2.0)
    assert rig.fake.runs, 'precondition: the research question reached a job'
    answered(rig, 0, 'Исследование подшипников качения: без дублей.')
    entry = entry_of(rig, 'исследование')
    assert entry is not None, 'the research result must be placed in the backlog (history entry)'
    sources = entry.get('sources') or []
    assert sources, 'precondition: the research gathered sources'
    urls = [s.get('url') for s in sources if isinstance(s, dict)]
    assert len(urls) == len(set(urls)), f'duplicate sources must be discarded, got: {urls}'
