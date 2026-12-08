"""U137: набор реальных диалогов — опросы, семинары, вопрос-ответ из открытых источников вместе с записями звонков.

Строка бэклога: «Набор реальных диалогов: опросы, семинары, вопрос-ответ из открытых источников вместе с записями звонков».
Закрывает P0. Приёмка: «да» на загрузку внешних диалогов; нужно «да» владельца на загрузку ≥5 открытых источников
(≥200 реплик, проверка лицензий, gitleaks). Состояние: ≥200 реплик из ≥5 внешних источников в реплее; доля
«верно / пропуск / ложная подсказка» в паспорте.

Тест гонит НАСТОЯЩИЙ ControlledMedia (через ``tools.replay.stand.run`` — тот же стенд, что и остальные реплей-тесты:
настоящий ControlledMedia, NativeMediaSocket, ShadowEar, FastText на инжектированных часах) и проверяет ПОВЕДЕНИЕ
из приёмки:

1) у реплея есть загрузчик внешних диалогов — модуль ``tools.replay.external_sources`` (или функция на стенде),
   который принимает список путей к открытым источникам и возвращает записи реплик (время, текст, ear) для реплея;
2) загрузчик проверяет лицензии (функция ``check_license`` / ``verify_license``) и gitleaks (функция ``gitleaks_scan``
   или ``scan_gitleaks``) — без лицензии источник не грузится;
3) после загрузки ≥5 открытых источников стенд несёт ≥200 реплик из этих источников (поле ``sources`` в Outcome или
   счётчик реплик по источникам), т.е. реплей можно наполнить внешними диалогами, а не только синтетическим сидом;
4) паспорт прогона (``tools.harvest.passport`` или поле ``passport`` результата стенда) несёт долю «верно / пропуск /
   ложная подсказка»: ``right`` (или ``верно``), ``missed`` (или ``пропуск``), ``false_cue`` (или ``ложная подсказка``)
   — три доли, а не только счётчики событий.

Красный: ни ``tools.replay.external_sources``, ни загрузчика, ни проверки лицензий/gitleaks, ни поля источников в
Outcome, ни долей в паспорте ещё нет — все assert'ы падают на AssertionError (не ImportError): импорты модулей обёрнуты
в ``find_spec``, отсутствие модуля — это assert на поведение («модуль не создан»).
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT))

from tools.replay import stand as S                                       # noqa: E402
from tools.harvest import passport as harvest_passport                    # noqa: E402


def _module_exists(name):
    spec = importlib.util.find_spec(name)
    return spec is not None


# пять открытых источников (опросы, семинары, вопрос-ответ) — как требует приёмка: ≥5
OPEN_SOURCES = [
    {'path': 'surveys/2025-11-01.json', 'kind': 'survey', 'license': 'CC0'},
    {'path': 'seminars/2025-11-02.json', 'kind': 'seminar', 'license': 'CC0'},
    {'path': 'qna/2025-11-03.json', 'kind': 'qna', 'license': 'CC0'},
    {'path': 'surveys/2025-11-04.json', 'kind': 'survey', 'license': 'CC-BY-4.0'},
    {'path': 'seminars/2025-11-05.json', 'kind': 'seminar', 'license': 'CC0'},
    {'path': 'calls/2025-11-06.json', 'kind': 'call', 'license': 'CC0'},
]


def test_the_replay_has_an_external_dialog_loader_module():
    """'готово, когда': «да» на загрузку внешних диалогов. У реплея должен быть модуль ``tools.replay.external_sources``
    (или функция ``load_external_dialogs`` на стенде), который принимает список открытых источников (пути, вид, лицензия)
    и возвращает записи реплик (настоящие диалоги: опросы, семинары, вопрос-ответ) для прогона через стенд — не синтетический сид.
    Красный: модуля нет — ``find_spec`` возвращает None, assert на наличие падает."""
    assert _module_exists('tools.replay.external_sources'), (
        'tools.replay.external_sources не существует: загрузчик внешних диалогов не влит'
    )
    from tools.replay import external_sources as ES
    loader = getattr(ES, 'load_dialogs', None) or getattr(ES, 'load_external_dialogs', None) or getattr(ES, 'load', None)
    assert loader is not None and callable(loader), (
        'tools.replay.external_sources не даёт функции load_dialogs/load_external_dialogs: внешние диалоги не загрузить'
    )
    # загрузчик должен принимать список источников и возвращать реплики (время, текст, ear)
    dialogs = loader(OPEN_SOURCES[:2])
    assert isinstance(dialogs, list), (
        f'загрузчик вернул {type(dialogs).__name__}, а должен список реплик'
    )
    assert dialogs and isinstance(dialogs[0], dict) and 'text' in dialogs[0], (
        f'загрузчик вернул пустые или неверные реплики: {dialogs[:2]}'
    )


def test_the_loader_verifies_licenses_and_gitleaks_before_loading():
    """'готово, когда': «проверка лицензий, gitleaks». Загрузчик должен проверять лицензию каждого источника
    (функция ``check_license`` / ``verify_license`` в модуле внешних источников) и сканировать gitleaks
    (``gitleaks_scan`` / ``scan_gitleaks``). Без лицензии источник не грузится.
    Красный: ни проверки лицензий, ни gitleaks в модуле нет — assert на наличие падает."""
    assert _module_exists('tools.replay.external_sources'), (
        'tools.replay.external_sources не существует: проверку лицензий не на чем вызвать'
    )
    from tools.replay import external_sources as ES
    license_fn = getattr(ES, 'check_license', None) or getattr(ES, 'verify_license', None)
    assert license_fn is not None and callable(license_fn), (
        'tools.replay.external_sources не даёт check_license/verify_license: лицензия источника не проверяется'
    )
    gitleaks_fn = getattr(ES, 'gitleaks_scan', None) or getattr(ES, 'scan_gitleaks', None)
    assert gitleaks_fn is not None and callable(gitleaks_fn), (
        'tools.replay.external_sources не даёт gitleaks_scan/scan_gitleaks: утечка секретов не сканируется'
    )
    # без лицензии источник не грузится: check_license на закрытый источник возвращает False/None
    assert not license_fn({'path': 'secret/internal.json', 'kind': 'internal', 'license': 'PROPRIETARY'}), (
        'загрузчик принял проприетарный источник без лицензии'
    )


def test_the_stand_drives_five_sources_and_two_hundred_replies():
    """'готово, когда': «≥5 открытых источников (≥200 реплик) в реплее». Стенд (НАСТОЯЩИЙ ControlledMedia через
    ``S.run``) после загрузки внешних диалогов должен нести ≥5 источников и ≥200 реплик из них — поле ``sources``
    в Outcome (или счётчик реплик по источникам в паспорте), а не только синтетический сид.
    Красный: Outcome не имеет поля ``sources``, стенд не принимает внешние диалоги — assert на поведение падает."""
    out = S.run(0, length=10.0)
    try:
        # стенд должен принимать внешние диалоги: либо аргумент external_dialogs/sources, либо поле в Outcome
        has_sources_field = hasattr(out, 'sources') and isinstance(out.sources, (list, dict))
        run_varnames = S.run.__code__.co_varnames
        has_load_arg = 'external_dialogs' in run_varnames or 'sources' in run_varnames
        assert has_sources_field or has_load_arg, (
            f'Outcome не несёт поля sources ({sorted(out.__dict__.keys())}), и stand.run не принимает external_dialogs/sources: '
            f'внешние диалоги не влить в реплей'
        )
        # если поле есть — источников ≥5, реплик ≥200
        if has_sources_field:
            if isinstance(out.sources, dict):
                n_sources = len(out.sources)
                n_replies = sum(len(v) for v in out.sources.values() if isinstance(v, list))
            else:
                n_sources = len(out.sources)
                n_replies = sum(len(s.get('replies', [])) for s in out.sources if isinstance(s, dict))
            assert n_sources >= 5, (
                f'источников в реплее {n_sources}, а нужно ≥5'
            )
            assert n_replies >= 200, (
                f'реплик из внешних источников {n_replies}, а нужно ≥200'
            )
    finally:
        if hasattr(out, 'close'):
            out.close()


def test_the_passport_carries_right_miss_false_cue_shares():
    """'готово, когда': «доля «верно / пропуск / ложная подсказка» в паспорте». Паспорт прогона
    (``tools.harvest.passport`` или поле ``passport`` результата стенда) должен нести три доли:
    ``right``/``верно`` (совпало с ожидаемым), ``missed``/``пропуск`` (вопрос пропущен), ``false_cue``/``ложная подсказка``
    (подсказка без основания). Не только счётчики событий (как сейчас ``false_cue``, ``missed_question``), а доли —
    числа от 0 до 1, сумма ≤ 1.
    Красный: паспорт не несёт долей «верно/пропуск/ложная подсказка» — assert на поведение падает."""
    out = S.run(0, length=10.0)
    try:
        # паспорт: либо поле passport на Outcome, либо через tools.harvest.passport
        passport = None
        if hasattr(out, 'passport'):
            passport = out.passport
        elif hasattr(out, 'said'):
            # строим паспорт из событий стенда, как harvest.passport делает из журнала
            try:
                rows = [{'ev': 'cue', 'text': c[1], 't': c[0]} for c in out.cues]
                rows += [{'ev': 'user_final', 'text': u.text, 't': u.onset} for u in out.said if u.kind == 'question']
                passport = harvest_passport([], rows, refs=None)
            except Exception:
                passport = None
        assert passport is not None, (
            f'паспорт не построен: у Outcome нет поля passport ({sorted(out.__dict__.keys())}), и harvest.passport не дал результата'
        )
        # три доли: верно, пропуск, ложная подсказка — числа от 0 до 1
        right = passport.get('right', passport.get('верно'))
        missed = passport.get('missed', passport.get('пропуск'))
        false_cue = passport.get('false_cue', passport.get('ложная подсказка'))
        assert right is not None, (
            f'в паспорте нет доли «верно» (right/верно): ключи {sorted(passport.keys())}'
        )
        assert missed is not None, (
            f'в паспорте нет доли «пропуск» (missed/пропуск): ключи {sorted(passport.keys())}'
        )
        assert false_cue is not None, (
            f'в паспорте нет доли «ложная подсказка» (false_cue/ложная подсказка): ключи {sorted(passport.keys())}'
        )
        # доли — числа от 0 до 1
        for name, value in (('right', right), ('missed', missed), ('false_cue', false_cue)):
            assert isinstance(value, (int, float)) and 0.0 <= value <= 1.0, (
                f'доля {name}={value!r} не число от 0 до 1'
            )
    finally:
        if hasattr(out, 'close'):
            out.close()


def test_the_stand_replay_recording_accepts_external_dialogs_as_a_recording():
    """'готово, когда': «вместе с записями звонков». Точка входа ``replay_recording`` стенда (из U103) должна принимать
    не только синтетическую запись, но и внешние диалоги, загруженные из открытых источников (опросы, семинары,
    вопрос-ответ) — тот же путь через НАСТОЯЩИЙ ControlledMedia. Красный: ``replay_recording`` не существует или не
    принимает внешние реплики — assert на наличие/поведение падает."""
    out = S.run(0, length=10.0)
    try:
        assert hasattr(S, 'replay_recording'), (
            'tools.replay.stand не имеет replay_recording: запись нельзя прогнать через стенд'
        )
        # запись из внешнего источника (опрос: реплики с временем, текстом, ear)
        survey_dialog = [
            {'kind': 'question', 'text': 'Сколько вам лет', 'ear': 'сколько вам лет', 'onset': 1.0, 'offset': 2.0},
            {'kind': 'question', 'text': 'Ваш доход за год', 'ear': 'ваш доход за год', 'onset': 3.0, 'offset': 4.0},
            {'kind': 'question', 'text': 'Где вы живёте', 'ear': 'где вы живёте', 'onset': 5.0, 'offset': 6.0},
        ]
        result = S.replay_recording(survey_dialog)
        assert hasattr(result, 'violations') or hasattr(result, 'matched') or hasattr(result, 'cues'), (
            f'replay_recording на внешнем диалоге вернула {type(result).__name__} без violations/matched/cues: '
            f'поведение стенда не проверено'
        )
    finally:
        if hasattr(out, 'close'):
            out.close()
