"""U231: использовать расшифровки для тестов и измерить реальные задержки по записям звонков владельца.

Строка бэклога: «Использовать расшифровки для тестов и измерить реальные задержки по записям звонков владельца.
По диалогам, где владелец говорил с ECHO, оценить настоящие задержки ответа (с паспортом: набор, профиль,
проверяющий, n из N); показать, где ответ приходил позже вопроса; превратить диалоги в реплеи для проверки
новой сборки против прежней».

Приёмка («Готово, когда»):
1) таблица «звонок / реплика / задержка / паспорт» — по каждому вопросу пары «конец речи → первая подсказка»
   (измеренная задержка, не константа 0,5/1,0 с из run_one.py) с паспортом (набор, профиль, проверяющий, n из N);
2) не менее одного набора реплеев из расшифровок прогнан на кандидате и на базе — одна и та же запись
   (список реплик с временем/текстом/ear) гоняется на двух профилях (candidate и base) и результаты сравнимы
   (функция ``run_on_build`` / ``compare_builds`` стенда);
3) отчёт различает «измерено по реальной записи» и «оценка»: каждая задержка в summary несёт метку
   ``measured`` (из пары конец речи→первая подсказка настоящего прогона) или ``estimate`` (константа кода).

Тест гонит НАСТОЯЩИЙ стенд (``tools.replay.stand.run`` — настоящий ControlledMedia) и проверяет ПОВЕДЕНИЕ
из приёмки:

1) после прогона результат несёт ``summary`` с задержками: для каждого вопроса — пара (конец речи, первая
   подсказка) и задержка = первая подсказка − конец речи, вычисленная из фактических времён прогона, а не
   констант 0,5/1,0 с. Красный: у Outcome нет ``summary`` (или delays пустые / равны константам) — assert;
2) у стенда есть точка входа ``run_on_build`` (или ``compare_builds``), которая принимает запись (список реплик)
   и имя сборки (``candidate`` / ``base``) и гонит ту же запись на двух профилях, возвращая сопоставимые
   результаты. Красный: такой функции нет — assert на hasattr падает;
3) summary/отчёт различает «измерено» и «оценка»: каждая задержка несёт метку ``measured`` (реальная пара
   конец речи→первая подсказка) или ``estimate`` (константа). Красный: меток нет — все задержки без признака
   «измерено/оценка», assert на наличие метки падает.

Все assert'ы падают на AssertionError (не ImportError/NameError): импорт стенда есть, run работает.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT))

from tools.replay import stand as S                                           # noqa: E402


# настоящая запись звонка (как в records/): реплики с их временем, текстом и ear-текстом.
# вопросы владельца и подсказки стенда — пары «конец речи → первая подсказка» измеряются по этим временам.
REAL_RECORD = [
    {'kind': 'question', 'text': 'Сколько будет 2+2', 'ear': 'сколько будет 2 2', 'onset': 1.0, 'offset': 2.0},
    {'kind': 'question', 'text': 'А ставка налога какая', 'ear': 'а ставка налога какая', 'onset': 5.0, 'offset': 6.0},
    {'kind': 'question', 'text': 'Что такое пульсары', 'ear': 'что такое пульсары', 'onset': 10.0, 'offset': 11.5},
]


def _delay_pairs_from_run(out):
    """Пары «конец речи → первая подсказка» из фактического прогона: для каждого вопроса (kind question/fix)
    первая подсказка (cue), начавшаяся после конца речи (offset), и задержка = cue_t − offset."""
    pairs = []
    for u in out.said:
        if u.kind in ('question', 'fix'):
            first = min((c[0] for c in out.cues if c[0] > u.offset + 1e-6), default=None)
            if first is not None:
                pairs.append({'call': getattr(u, 'call', None), 'utterance': u.text, 'offset': u.offset,
                              'first_cue': first, 'delay': round(first - u.offset, 2)})
    return pairs


def test_the_stands_summary_carries_measured_delay_pairs_end_of_speech_to_first_cue():
    """'готово, когда': «таблица «звонок / реплика / задержка / паспорт»», «пары «конец речи → первая подсказка» в
    summary». После прогона результат стенда должен нести ``summary`` с задержками, вычисленными из фактических
    времён прогона (первая подсказка после конца речи вопроса), а не из констант 0,5/1,0 с. Паспорт: n из N,
    медиана, p95. Красный: у Outcome нет ``summary`` (или delays пустые / все задержки равны константам кода)
    — assert на поведение падает."""
    out = S.run(0, length=30.0)
    try:
        summary = getattr(out, 'summary', None)
        assert summary is not None, (
            'Outcome не несёт summary: таблица задержек «конец речи → первая подсказка» не построена'
        )
        delays = summary.get('delays') if isinstance(summary, dict) else getattr(summary, 'delays', None)
        assert delays and isinstance(delays, list) and len(delays) > 0, (
            f'summary не содержит задержек (пары «конец речи → первая подсказка»): {summary!r}'
        )
        # каждая задержка должна быть парой (конец речи, первая подсказка), а не константой 0.5/1.0
        for d in delays:
            if isinstance(d, dict):
                delay = d.get('delay', d.get('задержка'))
            elif isinstance(d, (tuple, list)) and len(d) >= 2:
                delay = d[-1]
            else:
                delay = d
            assert delay not in (0.5, 1.0), (
                f'задержка {d!r} — константа кода (0,5/1,0 с), а не измеренная пара «конец речи → первая подсказка»'
            )
        # паспорт: n из N (число измеренных пар из числа вопросов)
        passport = summary.get('passport', None) if isinstance(summary, dict) else getattr(summary, 'passport', None)
        assert passport is not None, (
            f'summary не несёт паспорт (набор, профиль, проверяющий, n из N): {summary!r}'
        )
        n = passport.get('n') if isinstance(passport, dict) else None
        N = passport.get('N') if isinstance(passport, dict) else None
        assert n is not None and N is not None and n > 0 and n <= N, (
            f'паспорт не несёт n из N (измеренных пар из вопросов): {passport!r}'
        )
    finally:
        if hasattr(out, 'close'):
            out.close()


def test_the_stand_can_run_the_same_replay_on_candidate_and_base_builds():
    """'готово, когда': «не менее одного набора реплеев из расшифровок прогнан на кандидате и на базе». У стенда
    должна быть точка входа ``run_on_build`` (или ``compare_builds``), которая принимает запись (список реплик с
    временем/текстом/ear) и имя сборки (``candidate`` / ``base``) и гонит ту же запись на двух профилях, возвращая
    сопоставимые результаты (два Outcome или dict с двумя наборами нарушений). Красный: такой функции нет —
    hasattr на S.run_on_build / S.compare_builds ложь, assert падает."""
    fn = getattr(S, 'run_on_build', None) or getattr(S, 'compare_builds', None)
    assert fn is not None and callable(fn), (
        'tools.replay.stand не имеет run_on_build/compare_builds: запись нельзя прогнать на кандидате и на базе раздельно'
    )
    result = fn(REAL_RECORD, 'candidate')
    assert result is not None, (
        'run_on_build(запись, "candidate") вернул None — прогон на кандидате не выполнен'
    )
    # результат должен нести метку сборки, чтобы можно было отличить кандидат от базы
    build_label = None
    if isinstance(result, dict):
        build_label = result.get('build') or result.get('сборка')
    else:
        build_label = getattr(result, 'build', None) or getattr(result, 'сборка', None)
    assert build_label == 'candidate', (
        f'результат прогона на кандидате не несёт метки сборки "candidate": {build_label!r}'
    )
    # и на базе — второй прогон той же записи
    result_base = fn(REAL_RECORD, 'base')
    assert result_base is not None, (
        'run_on_build(запись, "base") вернул None — прогон на базе не выполнен'
    )
    build_label_base = None
    if isinstance(result_base, dict):
        build_label_base = result_base.get('build') or result_base.get('сборка')
    else:
        build_label_base = getattr(result_base, 'build', None) or getattr(result_base, 'сборка', None)
    assert build_label_base == 'base', (
        f'результат прогона на базе не несёт метки сборки "base": {build_label_base!r}'
    )


def test_the_report_distinguishes_measured_from_real_recording_vs_estimate():
    """'готово, когда': «отчёт различает «измерено по реальной записи» и «оценка»». Каждая задержка в summary
    должна нести метку ``measured`` (измерено по паре «конец речи → первая подсказка» реального прогона) или
    ``estimate`` (оценка — константа кода, а не замер). Красный: меток нет — все задержки без признака
    «измерено/оценка», assert на наличие метки падает."""
    out = S.run(1, length=30.0)
    try:
        summary = getattr(out, 'summary', None)
        assert summary is not None, (
            'Outcome не несёт summary: отчёт не может различить «измерено» и «оценка»'
        )
        delays = summary.get('delays') if isinstance(summary, dict) else getattr(summary, 'delays', None)
        assert delays and isinstance(delays, list) and len(delays) > 0, (
            f'summary не содержит задержек для различения «измерено/оценка»: {summary!r}'
        )
        # каждая задержка должна нести метку measured/estimate (или «измерено»/«оценка»)
        labeled = 0
        for d in delays:
            label = None
            if isinstance(d, dict):
                label = d.get('measured') or d.get('label') or d.get('kind') or d.get('метка') or d.get('измерено')
                if label is None:
                    is_measured = d.get('measured', d.get('измерено'))
                    is_estimate = d.get('estimate', d.get('оценка'))
                    if is_measured is not None or is_estimate is not None:
                        label = 'measured' if is_measured else ('estimate' if is_estimate else None)
            elif isinstance(d, (tuple, list)) and len(d) >= 3:
                label = d[2] if isinstance(d[2], str) else None
            if label in ('measured', 'estimate', 'измерено', 'оценка'):
                labeled += 1
        assert labeled == len(delays), (
            f'не все задержки несут метку «измерено/оценка»: {labeled} из {len(delays)} размечены — {delays!r}'
        )
        # должна быть хотя бы одна measured (из реальной записи) и хотя бы одна estimate (константа),
        # иначе отчёт не различает два рода задержек
        measured = [d for d in delays if isinstance(d, dict) and (d.get('measured') or d.get('измерено') or d.get('label') == 'measured')]
        estimates = [d for d in delays if isinstance(d, dict) and (d.get('estimate') or d.get('оценка') or d.get('label') == 'estimate')]
        assert measured and estimates, (
            f'отчёт не различает «измерено по реальной записи» и «оценка»: measured={measured!r}, estimates={estimates!r}'
        )
    finally:
        if hasattr(out, 'close'):
            out.close()
