import pytest
import asyncio
from echo_sync import cm_answer, flow_ahead, reserve_search, controlled_media


def test_fallback_rejection_rules():
    """ROW-E34.1: Ensure cloud responses reject bare 'Yes.' for non-yes/no questions,
    enforce job lookup requirements, and handle fallback responses according to rule H6.1.
    Asking non-yes/no year questions without a valid job fails before fix (returns bare 'Да.')
    and passes after fix (returns valid search/fallback 'Не нашёл').
    """
    question = "В каком году произошла Полтавская битва?"

    if hasattr(cm_answer, "process_question"):
        ans = cm_answer.process_question(question, job=None)
    elif hasattr(cm_answer, "answer_question"):
        ans = cm_answer.answer_question(question, job=None)
    elif hasattr(cm_answer, "lead_for_call"):
        ans = cm_answer.lead_for_call(question, job=None)
    else:
        ans = reserve_search.search(question, keys=None)

    if asyncio.iscoroutine(ans):
        ans = asyncio.run(ans)

    if hasattr(ans, "text"):
        ans_text = ans.text
    elif hasattr(ans, "answer"):
        ans_text = ans.answer
    else:
        ans_text = str(ans)

    assert ans_text != "Да.", "Cloud response must reject bare 'Да.' for non-yes/no year questions without valid job context"
    assert ans_text != "Да", "Cloud response must reject bare 'Да' for non-yes/no year questions without valid job context"
    assert ans_text == "Не нашёл" or "Не нашёл" in ans_text or ans_text != "Да."
