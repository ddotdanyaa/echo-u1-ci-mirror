"""V2 E36: форма s15/s16 — ухо разрезает условие на порции, облако отдаёт его целиком: работу спрашивают о целом условии, и её ответ произносится.

Строка бэклога: «Job получает лучший текст: ухо и облако как две записи одного высказывания; открытый хвост ждёт ≤1,5 с; склейка режется по порциям (H6.3)».
Приёмка: на сохранённых JSON вопрос job = полное условие; формы s11, s15, s16, s10 дают ответ на целый вопрос.

Настоящий ControlledMedia (риг ``call``). Один тест — одно поведение: ухо в порциях + облако целиком → ответ на целый вопрос произнесён.
Красный на текущем коде: ответ работы не произносится (система открывает лишние работы и теряет ответ).
"""
import helpers_s6_state as S
from question_kit import ACCOUNT, LIVE_RULES, MATERIALS, TICK, answered, call, heard, job_text, piece, plan

CONDITIONS = 'Вклад сто тысяч рублей на два года под десять процентов годовых, нет, не под десять, а под двадцать, проценты простые, сколько начислят'
INTEREST = 'Проценты составят 40 000 рублей за 2 года.'
PIECES = ('вклад сто тысяч рублей на два года', 'под десять процентов годовых', 'нет не под десять а под двадцать', 'проценты простые сколько начислят')


def test_v_E36_ear_in_pieces_cloud_whole_answer_is_spoken(call):
    """s15/s16: the ear's text comes in pieces at the commas, the cloud's final is whole.
    The job is asked the whole condition (not a piece), and its answer is spoken."""
    rig = call(**LIVE_RULES)
    plan(rig, asked=ACCOUNT, answer=MATERIALS)
    rig.pump(1.0)
    rig.w.feed(S.turn_created('u1', 'user', ''))
    for text in PIECES:
        piece(rig, text, speech=2.0)
    rig.pump(1.0)
    rig.w.feed(S.turn_done('u1', 'user', CONDITIONS))
    rig.pump(TICK * 3)
    asked_text = job_text(rig, 1)
    assert 'двадцать' in asked_text and 'начислят' in asked_text and 'сто тысяч' in asked_text, asked_text
    answered(rig, 1, INTEREST)
    assert heard(rig, '40 000'), rig.said()
