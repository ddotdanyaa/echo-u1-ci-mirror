"""U231: использовать расшифровки для тестов и измерить реальные задержки по записям звонков владельца.

Строка бэклога: «Использовать расшифровки для тестов и измерить реальные задержки по записям звонков владельца.
По диалогам, где владелец говорил с ECHO, оценить настоящие задержки ответа (с паспортом: набор, профиль,
проверяющий, n из N); показать, где ответ приходил позже вопроса; превратить диалоги в реплеи для проверки
новой сборки против прежней».

Приёмка («Готово, когда»):
1) таблица «звонок / реплика / задержка / паспорт» — по каждому вопросу пары «конец речи → первая подсказка»
   (измеренная задержка, не константа 0,5/1,0 с из run_one.py) с паспортом (набор, профиль, проверяющий, n из N);
2) не менее одного набора реплеев из расшифровок прогнан на кандидате и на базе — одна и та же запись
   (список реплик с временем/текстом/ear) гоняется на двух профилях (candidate и base) и результаты сравнимы;
3) отчёт различает «измерено по реальной записи» и «оценка»: каждая задержка в summary несёт метку
   ``measured`` (из пары конец речи→первая подсказка настоящего прогона) или ``estimate`` (константа кода).

Тест гонит НАСТОЯЩИЙ стенд (``tools.replay.stand.run`` — настоящий ControlledMedia) и проверяет ПОВЕДЕНИЕ
из приёмки:

1) после прогона результат несёт задержки, вычисленные из фактических времён прогона (cue_t − offset речи),
   а не константы 0,5/1,0 с; и эти задержки оформлены в summary с паспортом (n из N). Красный: у Outcome нет
   summary (или delays пустые / равны константам / паспорт без n из N) — assert;
2) у стенда есть точка входа, которая принимает запись (список реплик) и профиль (candidate/base) и гонит
   ту же запись на двух профилях, возвращая сопоставимые результаты. Красный: такой функции нет или она не
   принимает профиль — assert падает;
3) summary/отчёт различает «измерено» и «оценка»: каждая задержка несёт метку ``measured`` или ``estimate``.
   Красный: меток нет — assert на наличие метки падает.

Все assert'ы падают на AssertionError (не ImportError/NameError): импорт стенда есть, run работает.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT))

from tools.replay import stand as S                                           # noqa: E402

# настоящая запись звонка (как в records/): реплики с их временем, текстом и ear-текстом.
REAL_RECORD = [
    {'kind': 'question', 'text': 'Сколько будет 2+2', 'ear': 'сколько будет 2 2', 'onset': 1.0, 'offset': 2.0},
    {'kind': 'question', 'text': 'А ставка налога какая', 'ear': 'а ставка налога какая', 'onset': 5.0, 'offset': 6.0},
    {'kind': 'question', 'text': 'Что такое пульсары', 'ear': 'что такое пульсары', 'onset': 10.0, 'offset': 11.5},
]


def _measured_delays_from_out(out):
    """Пары «конец речи → первая подсказка» из фактического прогона: для каждого вопроса первая
    подсказка (cue), начавшаяся после конца речи (offset), и задержка = cue_t − offset."""
    delays = []
    for u in out.said:
        if u.kind in ('question', 'fix'):
            after = [c[0] for c in out.cues if c[0] > u.offset and not c[6]]
            if after:
                delays.append(round(min(after) - u.offset, 2))
    return delays


def test_replay_delays_are_measured_not_constants_with_passport():
    """'готово, когда': таблица «звонок / реплика / задержка / паспорт». После прогона стенд несёт
    summary с задержками, вычисленными из фактических времён (cue_t − offset речи), а не констант
    0,5/1,0 с; и паспорт с n из N. Красный: summary нет / delays пустые или равны константам /
    паспорт без n из N — assert падает."""
    out = S.run(21, length=60.0)
    try:
        # задержки, измеренные по фактическому прогону (конец речи → первая подсказка)
        measured = _measured_delays_from_out(out)
        assert measured, (
            f'стенд не дал ни одной пары «конец речи → первая подсказка»: cues={out.cues!r}'
        )
        # измеренные задержки не должны все равняться константам кода (0,5 / 1,0 с)
        assert not all(d in (0.5, 1.0) for d in measured), (
            f'все задержки равны константам кода (0,5/1,0 с), а не измерены по прогону: {measured}'
        )
        # результат должен нести summary с этими задержками
        summary = getattr(out, 'summary', None)
        assert summary is not None, (
            'Outcome не несёт summary: таблица задержек не оформлена'
        )
        summary_delays = summary.get('delays', []) if isinstance(summary, dict) else []
        assert summary_delays, (
            f'summary не содержит задержек: {summary!r}'
        )
        # паспорт в summary (или в outcome) должен нести n из N
        passport = summary.get('passport') if isinstance(summary, dict) else None
        if passport is None:
            passport = getattr(out, 'passport', {})
        n = passport.get('n') if isinstance(passport, dict) else None
        N = passport.get('N') if isinstance(passport, dict) else None
        assert n is not None and N is not None and n > 0 and n <= N, (
            f'паспорт не несёт n из N (измеренных пар из вопросов): {passport!r}'
        )
    finally:
        if hasattr(out, 'close'):
            out.close()


def test_same_recording_runs_on_candidate_and_base_profiles():
    """'готово, когда': «не менее одного набора реплеев из расшифровок прогнан на кандидате и на базе».
    Стенд должен уметь принять запись (список реплик) и профиль (candidate/base) и прогнать ту же
    запись на двух профилях, вернув сопоставимые результаты. Красный: replay_recording не принимает
    профиль, или результат не несёт метки профиля — assert падает."""
    rec = REAL_RECORD

    # 1) у стенда должна быть функция, принимающая запись и профиль
    fn = getattr(S, 'replay_recording', None)
    assert fn is not None and callable(fn), (
        'tools.replay.stand не имеет replay_recording: запись нельзя прогнать через стенд'
    )

    # 2) она должна принимать профиль (candidate/base) как ключевой аргумент
    candidate_result = None
    base_result = None
    try:
        candidate_result = fn(rec, profile={'build': 'candidate'})
    except TypeError:
        candidate_result = None
    try:
        base_result = fn(rec, profile={'build': 'base'})
    except TypeError:
        base_result = None
    assert candidate_result is not None, (
        'replay_recording не принимает profile: запись нельзя прогнать на кандидате'
    )
    assert base_result is not None, (
        'replay_recording не принимает profile: запись нельзя прогнать на базе'
    )
    # 3) результаты должны нести метку профиля, чтобы можно было отличить candidate от base
    cand_label = getattr(candidate_result, 'profile', None) or getattr(candidate_result, 'build', None)
    base_label = getattr(base_result, 'profile', None) or getattr(base_result, 'build', None)
    assert cand_label == 'candidate' or (isinstance(cand_label, dict) and cand_label.get('build') == 'candidate'), (
        f'результат прогона на кандидате не несёт метки профиля candidate: {cand_label!r}'
    )
    assert base_label == 'base' or (isinstance(base_label, dict) and base_label.get('build') == 'base'), (
        f'результат прогона на базе не несёт метки профиля base: {base_label!r}'
    )


def test_report_distinguishes_measured_from_estimate():
    """'готово, когда': «отчёт различает «измерено по реальной записи» и «оценка»». Каждая задержка
    в summary должна нести метку ``measured`` (из пары «конец речи → первая подсказка» реального
    прогона) или ``estimate`` (константа кода). Красный: меток нет — assert на наличие метки падает."""
    out = S.run(21, length=60.0)
    try:
        summary = getattr(out, 'summary', None)
        assert summary is not None, (
            'Outcome не несёт summary: отчёт не может различить «измерено» и «оценка»'
        )
        delays = summary.get('delays', []) if isinstance(summary, dict) else []
        assert delays and isinstance(delays, list) and len(delays) > 0, (
            f'summary не содержит задержек для различения «измерено/оценка»: {summary!r}'
        )
        # каждая задержка должна нести метку measured/estimate
        labeled = 0
        for d in delays:
            if isinstance(d, dict):
                if d.get('measured') is not None or d.get('estimate') is not None:
                    labeled += 1
                elif d.get('label') in ('measured', 'estimate', 'измерено', 'оценка'):
                    labeled += 1
            elif isinstance(d, (tuple, list)) and len(d) >= 3 and isinstance(d[2], str) and d[2] in ('measured', 'estimate', 'измерено', 'оценка'):
                labeled += 1
        assert labeled == len(delays), (
            f'не все задержки несут метку «измерено/оценка»: {labeled} из {len(delays)} размечены — {delays!r}'
        )
        # должна быть хотя бы одна measured (из реального прогона) — иначе отчёт не различает два рода
        has_measured = any(
            (isinstance(d, dict) and (d.get('measured') is not None or d.get('label') == 'measured'))
            or (isinstance(d, (tuple, list)) and len(d) >= 3 and d[2] == 'measured')
            for d in delays
        )
        assert has_measured, (
            f'отчёт не содержит ни одной задержки, помеченной «measured» (измерено по реальной записи): {delays!r}'
        )
    finally:
        if hasattr(out, 'close'):
            out.close()
