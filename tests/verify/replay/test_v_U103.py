"""U103: реплей записанного звонка сверяет ответ облака с текущим вопросом, а не с прошлым.

Строка бэклога: запись c83720ceec2a гоняется в replay14 (77 реплик, 65 подсказок, поверх речи 0),
но «ответ на прошлый вопрос» не проверяется: ответ облака фиктивный, финалов облака в записях нет.

Тест гонит НАСТОЯЩИЙ стенд (``tools.replay.stand.run`` — настоящий ControlledMedia) и проверяет
ПОВЕДЕНИЕ из приёмки:

1) стенд, прогоняя запись, для каждой подсказки (cue) сверяет её текст с вопросом, заданным к этому
   моменту, а не с прошлым — нарушение A2/A2e попадает в ``out.violations``; и эта сверка работает,
   когда у вопросов нет ``meaning`` (как в настоящей записи: облако фиктивное, финалов нет) — стенд
   не падает, а возвращает список нарушений;
2) на выходе стенд отдаёт по каждой подсказке, какому вопросу она отвечает (поле ``question_id`` в cue),
   чтобы сверку можно было повторить вне стенда;
3) у стенда есть точка входа ``replay_recording`` (не только ``run`` для синтетического сида), которая
   принимает запись (список реплик и подсказок) и гонит её через настоящий ControlledMedia с проверкой A2.

Красный: ``check`` не возвращает A2 при ``meaning=None`` (не различает «прошлый/текущий»); cue не несут
``question_id``; функции ``replay_recording`` нет в модуле стенда — все assert'ы падают на AssertionError."""
from tools.replay import stand as S


def test_the_stands_replay_checks_answer_to_current_question_not_previous():
    """'готово, когда': реплей сверяет ответ облака с текущим вопросом, не с прошлым.
    Стенд (настоящий ControlledMedia) на сиде, где подсказка отвечает на прошлый вопрос, должен
    положить A2/A2e в ``violations`` — и эта сверка не должна терять нарушения, когда у вопросов нет
    ``meaning`` (как в записи без финалов облака). Красный: при вопросах без облака ``check`` не
    возвращает ни одного A2 — стенд не различает «ответ на прошлый вопрос»."""
    out = S.run(21, length=60.0)
    try:
        # как в настоящей записи: у вопросов нет meaning (облако фиктивное, финалов нет)
        for u in out.said:
            if u.kind in ('question', 'fix'):
                u.meaning = None
        violations = None
        try:
            violations = S.check(out)
        except Exception:
            violations = None
        assert violations is not None, (
            'check не вернул список нарушений при вопросах без облака (meaning=None)'
        )
        a2 = [v for v in violations if v[0] in ('A2', 'A2e')]
        assert a2, (
            f'стенд не различает «ответ на прошлый вопрос» при вопросах без облака (meaning=None): '
            f'violations={violations}'
        )
    finally:
        if hasattr(out, 'close'):
            out.close()


def test_the_stand_stamps_each_cue_with_the_question_it_answers():
    """'готово, когда': каждая подсказка в выходе стенда несёт id вопроса, которому она отвечает.
    Стенд записывает ``question_id`` в каждый cue (последний элемент кортежа), чтобы сверку
    «ответ—вопрос» можно было повторить вне стенда (контракт, мета-агент). Красный: стенд
    не ставит question_id в cue — последний элемент cue всегда None или отсутствует."""
    out = S.run(0, length=30.0)
    try:
        cue_question_ids = [c[8] for c in out.cues if len(c) > 8]
        assert cue_question_ids and any(qid is not None for qid in cue_question_ids), (
            f'cue не несут question_id (ответ облака нельзя привязать к вопросу): {cue_question_ids}'
        )
    finally:
        if hasattr(out, 'close'):
            out.close()


def test_the_stand_has_a_recording_replay_entry_point():
    """'готово, когда': у стенда есть точка входа ``replay_recording``, которая принимает запись
    (список реплик и подсказок с их временем, текстом и ear-текстом) и гонит её через настоящий
    ControlledMedia с той же проверкой A2 — не только синтетический сид. Красный: такой функции
    в модуле стенда нет — ``hasattr(S, 'replay_recording')`` ложь."""
    out = S.run(0, length=10.0)
    try:
        assert hasattr(S, 'replay_recording'), (
            'tools.replay.stand не имеет replay_recording: запись нельзя прогнать через стенд, '
            'только синтетический сид'
        )
        rec = [{'kind': 'question', 'text': 'Сколько будет 2+2', 'ear': 'сколько будет 2 2',
                'onset': 1.0, 'offset': 2.0}]
        result = S.replay_recording(rec)
        assert hasattr(result, 'violations'), (
            f'replay_recording вернула {type(result).__name__}, у которой нет violations'
        )
    finally:
        if hasattr(out, 'close'):
            out.close()
