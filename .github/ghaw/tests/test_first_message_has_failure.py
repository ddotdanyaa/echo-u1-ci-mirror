"""fac-203 (круг 3): первое сообщение Aider ступени coder несёт текст падения теста (assert, ожидаемое и фактическое).
Замер волн 3589255a и f98703ee: task_code.txt (card2task.py) перечисляет только имена файлов теста; падение попадало к модели
лишь после первой правки через --auto-test, и первые ответы шли вслепую («Since I can't see the actual test failures», U134.v8, 15:28:13).
Тест карточки и кит идут через --read вне бюджета AIDER_FILES_BYTES (бюджет считает только CODE), поэтому не выпадают."""
import pathlib
import re

SRC = (pathlib.Path(__file__).resolve().parents[1] / "aider_step.sh").read_text(encoding="utf-8")


def test_failure_tail_is_appended_before_first_coder_call():
    body = SRC[SRC.index("code_step()"):SRC.index("pick_code_files()")]
    first = body.index('aider_code "${FIRST_MODEL:-coder}"')
    tail = re.search(r"pytest[^\n]*TF\[@\][^\n]*\n?[^\n]*task_code\.txt|task_code\.txt[^\n]*\n[^\n]*pytest", body[:first])
    assert tail, "до первого aider_code нет прогона теста карточки с добавлением падения в task_code.txt"
    assert "E  " in body[:first] or "assert" in body[:first]
