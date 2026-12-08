"""V4 U94.9 (M9, P2): память разговора — журнал разговора (ledger) единственное хранилище, один список сброса в движке; дубли памяти удалить.
Приёмка: на вершине 4 модуля памяти (cm_memory, conversation_ledger, conversation_memory, v6_memory); единое хранилище и один список сброса не сделаны — не начато.

Настоящий ControlledMedia через ``helpers_night_memory.Call``: сброс при новом звонке (begin_call) чистит ``_convo_ans`` — цепочку ответов ledger,
иначе ответ нового вопроса ложно supersedes ответ прежнего. Красный тест — карточка дефекта для памяти (v6_memory / cm_memory / controlled_media) и движка (engine).
"""
from memory_kit import M


def test_begin_call_resets_the_ledger_answer_chain(tmp_path):
    """Один список сброса: begin_call (новый звонок) сбрасывает _convo_ans — цепочку ответов ledger.
    Иначе ответ нового вопроса пишет supersedes=ответ прежнего вопроса (две строки ответа разных вопросов связаны).
    begin_call вызывается на ТОМ ЖЕ контроллере (redial создаёт новый — проверка на том же экземпляре)."""
    call = M.Call(tmp_path)
    try:
        call.go(1.0)
        call.c._convo_ans = (3, 'r3')       # как будто прежний вопрос оставил цепочку ответов в ledger
        call.c.begin_call()                 # новый звонок на том же контроллере: цепочка должна начаться заново
    finally:
        call.close()
    assert call.c._convo_ans is None, f'begin_call не сбросил _convo_ans: после нового звонка цепочка всё ещё {call.c._convo_ans!r} (один список сброса не сделан)'
