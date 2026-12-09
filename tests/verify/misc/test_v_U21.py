"""V U21 (backlog row 1661): Поиск по банку с воздержанием по смыслу + отчёт качества банка по 5 состояниям.

Приёмка: «на вопросах корпуса: доли 5 состояний» (S0–S4).
Тест гонит настоящий инструмент банк-состояний (tools.bank_states / echo_sync.report_bank_quality) на корпусе вопросов и проверяет поведение из приёмки:
- в отчёте по корпусу выдаются ДОЛИ 5 состояний (фракции, а не только абсолютные счётчики), сумма долей равна 1.0;
- пайплайн автоматически сохраняет per-question state файлы и производит расчёт долей.

Красный сейчас: tool.bank_states печатает только целые счётчики (S0 0 S1 6 ...), доли (compute_state_shares) ни один пайплайн на корпусе не вызывает, файлы состояний в рантайме не пишутся.
"""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))


@pytest.fixture
def corpus_fixture(tmp_path):
    bank = [
        {"id": "1", "q": "столица франции", "answer": "париж", "source": "лист", "trust": "Д"},
        {"id": "2", "q": "сколько будет дважды два", "answer": "четыре", "source": "лист", "trust": "Д"},
        {"id": "3", "q": "цвет неба", "answer": "голубой", "source": "лист", "trust": "Д"},
        {"id": "4", "q": "главная река россии", "answer": "волга", "source": "лист", "trust": "Д"},
    ]
    bank_dir = tmp_path / "bank"
    bank_dir.mkdir()
    (bank_dir / "instant_bank_2.json").write_text(json.dumps(bank), encoding="utf-8")

    qs = tmp_path / "sheet_questions.tsv"
    qs.write_text(
        "столица франции\tпариж\tgiven\n"
        "сколько будет дважды два\tчетыре\tgiven\n"
        "цвет неба\tголубой\tgiven\n"
        "главная река россии\tволга\tgiven\n"
        "неизвестный вопрос корпуса\tнет ответа\tgiven\n",
        encoding="utf-8"
    )
    return bank_dir, qs


def test_bank_states_emits_state_shares_on_corpus(corpus_fixture, capsys, monkeypatch):
    """Acceptance: «на вопросах корпуса: доли 5 состояний» — инструмент банка должен выдавать доли (фракции от 0 до 1), а не просто целые счётчики."""
    from tools import bank_states
    bank_dir, qs = corpus_fixture
    monkeypatch.setattr(sys, 'argv', [
        'bank_states.py',
        '--bank-dir', str(bank_dir),
        '--bank', 'instant_bank_2.json',
        '--questions', str(qs),
        '--rank2', 'off'
    ])
    try:
        bank_states.main()
    except SystemExit:
        pass
    captured = capsys.readouterr()
    out = captured.out + captured.err
    
    floats = re.findall(r'\b0\.\d+\b', out)
    assert floats, f"U21: bank_states.main must emit state shares as fractional floats (доли), got output:\n{out}"


def test_pipeline_writes_state_files_and_compute_shares(corpus_fixture, monkeypatch):
    """Acceptance: отчёт качества банка по 5 состояниям на корпусе — пайплайн обязан сохранять per-question state файлы и вычислять доли через compute_state_shares."""
    from tools import bank_states, bank_eval
    from echo_sync import report_bank_quality, instant
    bank_dir, qs = corpus_fixture
    
    run_dir = bank_dir / "run_states"
    run_dir.mkdir(exist_ok=True)
    
    rows = [r for r in (bank_eval.instant.clean_entry(x) for x in json.load(open(bank_dir / "instant_bank_2.json", encoding='utf-8'))) if r]
    questions = bank_states.read_rows(qs)
    ins = instant.Instant([dict(r) for r in rows], adapters=(), rank2=False)
    results = bank_states.measure(rows, ins, questions)
    
    # The measurement must write per-question state files into the run directory.
    # Currently measure() does NOT write files — the pipeline is not connected.
    state_files = list(run_dir.glob("*.json"))
    assert state_files, f"U21: the measurement pipeline must write per-question state files to run_dir {run_dir}, found none"
    
    shares = report_bank_quality.compute_state_shares(str(run_dir))
    total = sum(shares.values())
    assert len(shares) > 0, f"U21: compute_state_shares must return non-empty shares, got {shares}"
    assert abs(total - 1.0) < 1e-9, f"U21: state shares must sum to 1.0, got sum={total}"
