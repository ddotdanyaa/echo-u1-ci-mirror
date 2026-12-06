"""V E96 (1): the holdout of the instant bank. Backlog acceptance of E96: «вопросы замера не входят в банк и не видны при его сборке; список и хеш банка заморожены до прогона».

``tools/build_instant_bank.py --holdout FILE`` (one question per line): a bank row whose question is in the list is left out of the bank, whatever the source (bank, pairs, material), the bank no longer finds it
(``Instant.lookup(..., bank_only=True)``), and the counts carry ``holdout_removed`` and the two hashes ``bank_sha`` (of the rows that stayed) and ``holdout_sha`` (of the list), the same on every build of the same input.
Not run on the laptop. A red test is a defect card for ``tools/build_instant_bank.py``.
"""
import json
import os
import sys
from pathlib import Path

import pytest

_REPO = Path(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
for _dir in (_REPO, _REPO / 'tools', _REPO / 'tests'):
    if str(_dir) not in sys.path:
        sys.path.insert(0, str(_dir))

import build_instant_bank as tool        # noqa: E402
from echo_sync import instant            # noqa: E402

PAIRS = 'В: Что такое осмос\nО: Движение воды через мембрану.\n\nВ: Что такое тургор\nО: Давление содержимого клетки на стенку.\n'


def run(args):
    try:
        return tool.main(args)
    except SystemExit as stop:
        pytest.fail('build_instant_bank refused the arguments %s (exit %s): the --holdout list is not built yet' % (args[-2:], stop.code))


def build(tmp_path, holdout_lines):
    pairs = tmp_path / 'pairs.txt'
    pairs.write_text(PAIRS, encoding='utf-8')
    hold = tmp_path / 'holdout.txt'
    hold.write_text('\n'.join(holdout_lines) + '\n', encoding='utf-8')
    out = tmp_path / 'out.json'
    return out, hold, pairs


def test_a_holdout_question_is_not_in_the_bank_and_is_not_found(tmp_path, capsys):
    out, hold, pairs = build(tmp_path, ['Что такое  ТУРГОР'])
    assert run(['--out', str(out), '--pairs', str(pairs), '--holdout', str(hold)]) == 0
    counts = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    rows = json.loads(out.read_text(encoding='utf-8'))
    questions = {r['q'] for r in rows}
    assert 'Что такое тургор' not in questions and 'Что такое осмос' in questions
    assert counts['holdout_removed'] == 1
    assert instant.Instant(rows, adapters=()).lookup('Что такое тургор', bank_only=True) is None


def test_the_hashes_of_the_bank_and_of_the_list_are_stable_and_follow_the_input(tmp_path, capsys):
    out, hold, pairs = build(tmp_path, ['Что такое тургор'])
    seen = []
    for _ in range(2):
        assert run(['--out', str(out), '--pairs', str(pairs), '--holdout', str(hold)]) == 0
        seen.append(json.loads(capsys.readouterr().out.strip().splitlines()[-1]))
    assert seen[0]['bank_sha'] == seen[1]['bank_sha'] and seen[0]['holdout_sha'] == seen[1]['holdout_sha']
    assert len(seen[0]['bank_sha']) >= 12 and len(seen[0]['holdout_sha']) >= 12
    hold.write_text('Что такое осмос\n', encoding='utf-8')
    assert run(['--out', str(out), '--pairs', str(pairs), '--holdout', str(hold)]) == 0
    other = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert other['bank_sha'] != seen[0]['bank_sha'] and other['holdout_sha'] != seen[0]['holdout_sha']
