"""fac-163: Красные базы test_c25_b_latency (6) и test_c25_b_cases (4) — AssertionError по задержке/поиску в банке.
Строка бэклога 3075. Причина: job уха стартует на финале облака 3,3 с вместо <1 с; bank7.lookup даёт None на 4 перефразах.
Тест гоняет НАСТОЯЩИЙ Instant (банк) и настоящий стенд replay (tools.replay.speed/no_cloud), проверяет ПОВЕДЕНИЕ из приёмки:
банк отвечает на перефраз локально (hit не None), job вопроса после длинной преамбулы открывается на тексте уха (<1 с), а не на финале облака."""
import logging

import pytest

BANK_PATH = 'cloud_context/bank/instant_bank_7.json'


@pytest.fixture(scope='module')
def bank7():
    logging.disable(logging.WARNING)
    from echo_sync.instant import Instant, load_bank
    rows = load_bank(BANK_PATH)
    return Instant(rows, rank=True, rank2=True)


@pytest.mark.parametrize('q', ['Когда и где появился термин финансы?', 'когда и где появился термин финансы',
                               'Где впервые возник термин финансы?', 'Что и где возник термин финансы?'])
def test_a_loose_paraphrase_of_a_bank_question_is_answered_locally(bank7, q):
    """Приёмка (поиск в банке): «bank7.lookup даёт None на 4 перефразах» — перефраз вопроса банка («Когда появился термин
    финансы?») должен находить запись банка локально, hit не None, ответ начинается с «Из торговых городов Италии»."""
    hit = bank7.lookup(q)
    assert hit is not None, f'bank7.lookup({q!r}) вернул None — перефраз не найден в банке'
    assert hit.answer.startswith('Из торговых городов Италии'), f'банк ответил не тем ответом: {hit.answer!r}'


@pytest.mark.parametrize('seed', range(2))
def test_a_word_problem_opens_its_job_on_the_ear_s_text(seed):
    """Приёмка (задержка): «job уха стартует на финале облака 3,3 с вместо <1 с» — у вопроса «если у меня было 60 рублей
    и я потратил 90 рублей, сколько денег осталось?» job должен открыться на тексте уха (<1 с), а не на финале облака (3,3 с)."""
    logging.disable(logging.WARNING)
    from tools.replay import first_clock as F, speed as S
    PROFILE = dict(stop_in_flight='on', repeat_rule='on', stumble_place='on', local_fallback='on', voice_gain=2.0,
                   voice_presence=0.0, ear_job='on', cloud_form='on', ear_lookup='on', turn_mark='off',
                   fast_private='off', portion_sense='off', instant_rank='on', instant_rank2='on', dictation='off', resume_word='off')
    row = S.scene(seed, family='money', profile={**F.candidate(), **PROFILE})
    assert row['right'] and not row['violations'], row
    assert row['job'] < 1.0, f'job {row["job"]} >= 1.0: job открылся на финале облака, а не на тексте уха'
    assert row['cue'] < row['final'], row
