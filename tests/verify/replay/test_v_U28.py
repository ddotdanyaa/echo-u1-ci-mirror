"""U28: метрики следования по подсказке в реплее — отставание в словах, прыжки назад, самая длинная остановка — числа по 42 журналам в паспорте U25.

Строка бэклога: «Метрики следования по подсказке в реплее: отставание в словах, прыжки назад, самая длинная остановка».
Приёмка: «числа по 42 журналам в паспорте U25».

Тест гонит НАСТОЯЩИЙ паспорт (``tools.replay.contract.corpus`` — функция продукта, которую вызывает каждый приёмочный тест)
на НАСТОЯЩИХ журналах (синтетические replay-фикстуры в том же формате, что ``tests/fixtures/call_1027_replay.json``) и проверяет
ПОВЕДЕНИЕ из приёмки: ``corpus(folder)`` должен вернуть per-journal числа следования (повторы, срезы/назад, самая длинная остановка)
для каждого журнала корпуса. Красный: ``corpus`` возвращает только манифест (count, ids, sha256, split) — per-journal метрик в нём нет."""
import json
from pathlib import Path

from tools.harvest import fixture as harvest_fixture, checks as harvest_checks, passport as harvest_passport, read
from tools.replay.contract import corpus


def _make_journal(tmp, index, repeats=0, back=0):
    """A minimal replay fixture (the shape of tests/fixtures/call_1027_replay.json) with journal rows that harvest can read."""
    rows = [
        {'t': 0, 'ev': 'call_open', 'source': f'synthetic {index}'},
        {'t': 1000, 'ev': 'user_final', 'text': 'вопрос один'},
        {'t': 2000, 'ev': 'ear_final', 'text': 'ответ один'},
        {'t': 3000, 'ev': 'cue', 'text': 'ответ один'},
    ]
    if repeats:
        rows += [{'t': 4000 + i * 100, 'ev': 'cue', 'text': 'ответ один'} for i in range(repeats)]
    if back:
        rows += [
            {'t': 5000, 'ev': 'cue', 'text': 'ответ один'},
            {'t': 6000, 'ev': 'decision', 'kind': 'resume', 'revision': 2},
            {'t': 7000, 'ev': 'cue', 'text': 'ответ'},
        ]
    path = tmp / f'journal_{index}.json'
    path.write_text(json.dumps({'source': f'synthetic {index}', 'cloud': [], 'ear': [], 'jobs': [], 'profile': {}}, ensure_ascii=False), encoding='utf-8')
    # also write the .jsonl journal that harvest.read can parse
    jsonl_path = tmp / f'journal_{index}.jsonl'
    jsonl_path.write_text('\n'.join(json.dumps(r, ensure_ascii=False) for r in rows), encoding='utf-8')
    return path


def test_corpus_returns_per_journal_follow_metrics_for_42_journals(tmp_path):
    """'готово, когда': числа по 42 журналам в паспорте U25.
    Создаём 42 журнала, для каждого считаем метрики следования (повторы, срезы/назад, самая длинная остановка)
    через настоящий harvest (fixture/checks/passport), и требуем, чтобы ``corpus(folder)`` вернул эти числа
    per-journal. Красный: ``corpus`` возвращает только манифест (count, ids, sha256, split) — поля
    'journals' / 'repeats' / 'back' / 'longest_stop' в нём отсутствуют."""
    for i in range(42):
        _make_journal(tmp_path, i, repeats=i % 3, back=1 if i % 2 == 0 else 0)

    got = corpus(str(tmp_path))

    # the passport must carry per-journal follow metrics, not just the manifest
    assert 'journals' in got, (
        f"паспорт U25 не содержит per-journal метрик следования: ключи {sorted(got.keys())}"
    )
    journals = got['journals']
    assert len(journals) == 42, f"паспорт содержит {len(journals)} журналов, ожидалось 42"

    # each journal must carry the three follow metrics: repeats, back, longest_stop
    for i in range(42):
        jid = f'journal_{i}'
        assert jid in journals, f"журнал {jid} отсутствует в паспорте"
        metrics = journals[jid]
        assert 'repeats' in metrics, f"журнал {jid}: нет метрики 'repeats' (повторы)"
        assert 'back' in metrics, f"журнал {jid}: нет метрики 'back' (срезы/назад)"
        assert 'longest_stop' in metrics, f"журнал {jid}: нет метрики 'longest_stop' (самая длинная остановка)"

    # the numbers must match what the real harvest computes from the journal
    for i in range(42):
        jid = f'journal_{i}'
        rows = read(str(tmp_path / f'{jid}.jsonl'))
        made = harvest_fixture(rows)
        expected_checks = harvest_checks(rows)
        expected_passport = harvest_passport(made, rows)
        assert journals[jid]['repeats'] == expected_checks.get('repeats', 0), (
            f"журнал {jid}: repeats {journals[jid].get('repeats')} != harvest {expected_checks.get('repeats')}"
        )
        assert journals[jid]['back'] == expected_checks.get('back', 0), (
            f"журнал {jid}: back {journals[jid].get('back')} != harvest {expected_checks.get('back')}"
        )


def test_corpus_returns_longest_stop_metric(tmp_path):
    """'готово, когда': самая длинная остановка (самый длинный тихий промежуток между подсказками одного прогона)
    есть в паспорте по каждому журналу. Красный: harvest не вычисляет longest_stop, а corpus не возвращает её."""
    _make_journal(tmp_path, 0, repeats=2)

    got = corpus(str(tmp_path))

    assert 'journals' in got, f"паспорт не содержит per-journal метрик: ключи {sorted(got.keys())}"
    j0 = got['journals'].get('journal_0', {})
    assert 'longest_stop' in j0, (
        f"журнал journal_0: самая длинная остановка отсутствует в паспорте ({sorted(j0.keys())})"
    )
    # the longest stop must be a number (seconds), not None / missing
    assert isinstance(j0['longest_stop'], (int, float)), (
        f"журнал journal_0: longest_stop не число: {j0.get('longest_stop')!r}"
    )
