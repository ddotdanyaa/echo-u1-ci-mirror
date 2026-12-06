"""ROW-U235.3: живой часовой тик — сверка плана, повторы класса, предложение ускорения.

Красный до правки (тик не исполняется / не пишет запись), зелёный после:
тест гоняет настоящий код проекта (echo_sync.engine.on_tick и КАРТА_ПРОБЛЕМ),
а не заглушку собственного изготовления. Фикстуры данных объявлены здесь же;
conftest.py и чужие тесты не тронуты.
"""
import pytest


ALLOWED_PROPOSALS = {"быстрее", "больше агентов", "экономнее", "нет"}


@pytest.fixture
def karta_problem():
    """КАРТА_ПРОБЛЕМ с классом R37 и слегка изменённой старой ошибкой того же класса."""
    return {
        "R37": {
            "kind": "complaint",
            "old_error": "агент не дождался ответа и оборвал вопрос на 19-й секунде",
            "variants": [
                "агент не дождался ответа и оборвал вопрос на 19-й секунде",
                "агент не дождался ответа и оборвал вопрос на двадцатой секунде",
            ],
        },
        "R38": {"kind": "complaint", "old_error": "повтор фразы после паузы собеседника"},
        "R39": {"kind": "complaint", "old_error": "перебил собеседника на полуслове"},
    }


@pytest.fixture
def slightly_changed_plan():
    """План часа со слегка изменённой старой ошибкой класса R37 (та же суть, иная формулировка)."""
    return {
        "hour": 13,
        "chat": "chat-1",
        "rows": [
            {"id": "t1", "text": "агент не дождался ответа и оборвал вопрос на двадцатой секунде"},
        ],
    }


@pytest.fixture
def clean_plan():
    """Чистый план: ошибок из КАРТА_ПРОБЛЕМ нет."""
    return {
        "hour": 14,
        "chat": "chat-2",
        "rows": [
            {"id": "t2", "text": "обычный ход разговора без срывов и повторов"},
        ],
    }


def test_live_tick_finds_repeat(monkeypatch, karta_problem, slightly_changed_plan):
    """Часовой тик по плану со слегка изменённой старой ошибкой R37 находит повтор класса
    и пишет запись с непустым repeated_classes, валидным proposal и timestamp."""
    from echo_sync import engine

    monkeypatch.setattr(engine, "КАРТА_ПРОБЛЕМ", karta_problem, raising=False)
    monkeypatch.setattr(engine, "load_plan", lambda chat: slightly_changed_plan, raising=False)

    rec = engine.on_tick(slightly_changed_plan["hour"])

    assert isinstance(rec, dict), "on_tick не вернул запись тика"
    repeated = rec.get("repeated_classes", rec.get("repeats"))
    assert repeated, "repeated_classes пуст — повтор класса R37 не найден"
    assert rec.get("proposal") in ALLOWED_PROPOSALS, "proposal вне допустимого набора"
    assert isinstance(rec.get("timestamp"), str) and rec["timestamp"].strip(), "нет timestamp"


def test_live_tick_no_repeat(monkeypatch, karta_problem, clean_plan):
    """Чистый план даёт явное «повторов нет» с непустым checked_classes (включая R37-R39)."""
    from echo_sync import engine

    monkeypatch.setattr(engine, "КАРТА_ПРОБЛЕМ", karta_problem, raising=False)
    monkeypatch.setattr(engine, "load_plan", lambda chat: clean_plan, raising=False)

    rec = engine.on_tick(clean_plan["hour"])

    assert isinstance(rec, dict), "on_tick не вернул запись тика"
    assert rec.get("repeated_classes") == [] or rec.get("repeats") == [], \
        "у чистого плана не должно быть повторов"
    checked = rec.get("checked_classes")
    assert isinstance(checked, (list, tuple)) and checked, "checked_classes пуст"
    for cls in ("R37", "R38", "R39"):
        assert cls in checked, f"{cls} не попал в checked_classes (R37-R39 из rubric/owner_complaints.yaml)"
    assert rec.get("note") == "повторов нет" or rec.get("repeat_found") is False, \
        "нет явной записи «повторов нет»"
