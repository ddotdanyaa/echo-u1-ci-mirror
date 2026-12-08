"""fac-47: станок К25 «ложные красные полного прогона» — 79 тестов, читающих приватные файлы (cloud_context/analysis, cloud_context/reports, cloud_context/material, cloud_context/BACKLOG_ECHO.md, cloud_context/bank/instant_bank_7.json), падают в облаке FileNotFoundError, потому что зеркало сознательно не берёт эти файлы (echo_cloud.py: TOP_DIRS/BANK_RE — «никогда файл с именем человека»). Это проверка документов, не поведения: их id вносятся в tools/data/cloud_env_red.txt с причиной, чтобы red_ratchet не считал их новыми дефектами.

Приёмка: «id вносятся в tools/data/cloud_env_red.txt с причиной "файлы …"» (и вариант: «банку 7 нужна обезличенная копия для облака»). Проверка из приёмки: ложные красные (тесты-документы, читающие файлы, которые зеркало не публикует) должны быть в списке облачных красных окружения с причиной — тогда ratchet на живом прогоне считает их известными красными окружения (env), а لا новыми дефектами (new).

Тест гонит НАСТОЯЩИЙ хост: tools.backlog_register (какие тесты-документы читают файлы), echo_cloud.keep (какие файлы зеркало реально не публикует — поведение build()) и red_ratchet.compare (как живой прогон классифицирует падения). Проверяет ПОВЕДЕНИЕ (классификация падения как cloud-env, а не new), а не наличие строки кода и не текст исходника.
Красный на текущем коде: tools/data/cloud_env_red.txt не существует — env-список пуст, и падения документов попадают в new (считаются новыми дефектами), а не в env. Assert на пустоту new и на присутствие id в env падает.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / '.echo'))
sys.path.insert(0, str(ROOT / 'tools'))

import backlog_register as B  # noqa: E402  — the real register of backlog rows and their proof files
import echo_cloud as ec        # noqa: E402  — the real mirror gate: keep() decides what the cloud publishes
import red_ratchet as rr      # noqa: E402  — the real host: compare() classifies a run's reds

# the product's cloud-environment red list named in the acceptance (where the 79 false-red ids must be recorded)
ENV_LIST = ROOT / 'tools' / 'data' / 'cloud_env_red.txt'

# the document-check tests of g37: the proof-files test is parametrized by backlog row id
G37_PROOF = 'tests/test_g37_backlog.py::test_the_proof_files_exist'
# the c24_rank2 tests read cloud_context/bank/instant_bank_7.json (a person's-name file the mirror never takes)
C24_RANK2 = 'tests/test_c24_rank2.py'


def _false_red_ids():
    """The real document-check test ids: rows whose proof files the mirror does not publish (keep() is False),
    plus the c24_rank2 tests that read the person-name bank file instant_bank_7.json."""
    ids = set()
    for r in B.register():
        if any(f for f in r.get('files', []) if not ec.keep(f)):
            ids.add('%s[%s]' % (G37_PROOF, r['id']))
    # every test in test_c24_rank2.py reads BANK7 (cloud_context/bank/instant_bank_7.json): the mirror excludes that name
    bank7 = 'cloud_context/bank/instant_bank_7.json'
    assert not ec.keep(bank7), 'the acceptance premise: instant_bank_7 must be excluded from the mirror'
    import subprocess
    out = subprocess.run([sys.executable, '-m', 'pytest', str(ROOT / 'tests' / 'test_c24_rank2.py'), '--collect-only', '-q'],
                         capture_output=True, text=True, cwd=str(ROOT))
    for line in out.stdout.splitlines():
        line = line.strip()
        if line.startswith(C24_RANK2 + '::'):
            ids.add(line.split('::')[1])
    return ids


def _env_list():
    """The env-red list the acceptance names: it must be the product file tools/data/cloud_env_red.txt (not an empty/missing list)."""
    assert ENV_LIST.exists(), (
        'tools/data/cloud_env_red.txt does not exist — the 79 false-red document-check ids are not recorded anywhere; '
        'the ratchet counts them as new defects instead of known cloud-environment reds'
    )
    return rr.load_env(str(ENV_LIST))


def test_the_mirror_excludes_the_person_name_bank_file():
    """Acceptance premise: instant_bank_7.json (a file with a person's name) is never published to the mirror — the reason the c24_rank2 tests go red in the cloud."""
    assert not ec.keep('cloud_context/bank/instant_bank_7.json'), 'instant_bank_7 must be excluded from the mirror (a person-name file)'
    assert not ec.keep('cloud_context/analysis/12_LATENCY_CHAIN.md'), 'cloud_context/analysis is not published to the mirror'
    assert not ec.keep('cloud_context/reports/w10-integ.md'), 'cloud_context/reports is not published to the mirror'


def test_false_red_document_check_ids_are_recorded_with_a_reason():
    """Acceptance: «id вносятся в tools/data/cloud_env_red.txt с причиной». Every false-red document-check id must be present in the
    env list under a `## reason:` header (a non-empty reason), not absent."""
    env = _env_list()
    missing = [i for i in sorted(_false_red_ids()) if rr.norm(i) not in env]
    assert not missing, (
        'false-red document-check ids are missing from tools/data/cloud_env_red.txt (or have no reason): '
        + ', '.join(missing[:10]) + (' …' if len(missing) > 10 else '')
    )
    # the recorded reasons must be non-empty (the acceptance requires a причина, not a bare name)
    bare = [i for i in sorted(_false_red_ids()) if rr.norm(i) in env and not env[rr.norm(i)]]
    assert not bare, 'false-red ids recorded without a "## reason:" header: ' + ', '.join(bare[:10])


def test_the_ratchet_counts_false_reds_as_cloud_env_not_new():
    """Acceptance behavior: on a live run the 79 document-check failures must be classified as known cloud-environment reds (env),
    not as new defects (new). Rides the real red_ratchet.compare over simulated FileNotFoundError names of the false-red ids."""
    env = _env_list()
    names = ['%s - FileNotFoundError: %s' % (i, 'cloud_context/reports/w10-integ.md') for i in sorted(_false_red_ids())]
    got = rr.compare(names, env=env)
    assert not got['new'], (
        'the ratchet still counts the false-red document checks as new defects: '
        + ', '.join(sorted(got['new'])[:10]) + (' …' if len(got['new']) > 10 else '')
    )
    recognized = {rr.cut(rr.norm(n)) for n in names}
    in_env = recognized & set(got['env'])
    assert in_env, 'no false-red id was recognized as a known cloud-environment red (env is empty)'


def test_the_env_list_path_is_the_product_cloud_env_red_file():
    """Acceptance names tools/data/cloud_env_red.txt: the ratchet must consult that product file (the fix wires DEFAULT_ENV to it),
    not a missing .echo/data copy. A missing product file means the false reds are not recorded where the acceptance says."""
    assert ENV_LIST.exists(), 'tools/data/cloud_env_red.txt must exist (the acceptance names this exact path)'
    text = ENV_LIST.read_text(encoding='utf-8')
    assert '## reason:' in text, 'tools/data/cloud_env_red.txt has no "## reason:" headers — the acceptance requires a причина per id'
