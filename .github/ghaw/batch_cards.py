"""Пачки карточек для одной заявки gh-aw (fac-183, владелец 08.12 13:10): одна машина берёт до K РАЗНЫХ карточек, по ядру на карточку,
и открывает отдельный PR на каждую удачную. Заявка (Claim) у gh-aw одна на прогон, поэтому пачка - один Work с payload {"bundle": [...]}.
Здесь только чистые функции подачи (ghaw-submit-cards.yml берёт файл с main): сборка пачек и разбор ключа узла в триаже.
K - один файл batch_k рядом (его же читает диспетчер)."""
import os
import re

# K - стартовое значение, не потолок: оно перемеряется на живом потоке (П6: числа руками не задаются), замер - строка бэклога fac-185.
K = int(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "batch_k"), encoding="utf-8").read().strip())
PAYLOAD_LIMIT = 16000   # предел gh-aw на payload узла 16384 канонических байт, запас на разницу сериализации
OVERHEAD = 800          # effect_contract + resource_scope пачки
MAX_KEY = 240           # node_key gh-aw: до 256 байт, запас
_TEST_RE = re.compile(r"tests/[\w./-]+\.py")
_FILE_RE = re.compile(r"(?:echo_sync|scripts|tools|nodes)/[\w./-]+\.py")


def family(card):
    """Семья строки: E40.1 и E40.2 - одна семья E40 (соседние подстроки правят общий код и дают CONFLICTING в Trunk)."""
    return re.split(r"[._]", re.sub(r"^ROW-", "", str(card.get("source_row") or card.get("card_id") or "")))[0]


def files_of(card):
    """Файлы продукта, названные в тексте карточки: две карточки пачки не правят один файл (горячие echo_sync/controlled_media.py)."""
    return set(_FILE_RE.findall(" ".join(str(card.get(k) or "") for k in ("description", "details", "testStrategy", "title"))))


def node_key(run, ids):
    """Ключ узла пачки: b-<run>-<id1>+<id2>+... Ключ уникален на запуск подачи (повтор того же graph_id+node_key gh-aw молча отбрасывает),
    а список карточек читается из журнала очереди без payload (в Checkpoint его может не быть)."""
    return "b-%s-%s" % (run, "+".join(ids))


def cards_of_work(graph_id, key):
    """Карточки работы очереди: пачка - из ключа узла, прежняя одиночная работа (card, card-rN) - из graph_id echo:<id>."""
    if key.startswith("b-") and "-" in key[2:]:
        return [c for c in key[2:].partition("-")[2].split("+") if c]
    return [graph_id.split(":", 1)[-1]]


def tests_of(card):
    text = " ".join(str(card.get(k) or "") for k in ("testStrategy", "details"))
    return set(_TEST_RE.findall(text))


def estimate_size(batch):
    return sum(x["psize"] for x in batch) + OVERHEAD


def _compatible(batch, it, run):
    tests = tests_of(it["card"])
    for o in batch:
        if family(o["card"]) == family(it["card"]): return False              # разные строки и семьи строк бэклога
        if files_of(it["card"]) & files_of(o["card"]): return False           # один файл продукта - в разные пачки
        if it["id"] in o["deps"] or o["id"] in it["deps"]: return False       # ни одна не зависит от другой
        if tests & tests_of(o["card"]): return False                          # тесты не пересекаются
    if estimate_size(batch + [it]) > PAYLOAD_LIMIT: return False
    return len(node_key(run, [x["id"] for x in batch + [it]]).encode()) <= MAX_KEY


def group_cards(items, k=None, run="0"):
    """Жадно по приоритету (1 - высокий; порядок внутри приоритета сохраняется): карточка идёт в первую пачку, куда по правилам влезает."""
    k = k or K
    batches = []
    for it in sorted(items, key=lambda x: x["pr"]):
        for b in batches:
            if len(b) < k and _compatible(b, it, run):
                b.append(it); break
        else:
            batches.append([it])
    return batches


def hold_same_file(items, live_cards):
    """G7 (09.12): карточки, правящие один файл, идут по очереди. Карточка ждёт (в журнал не подаётся, подача идёт каждые 15 минут и по
    освобождению машины), если названный в ней файл продукта уже правит живая карточка очереди (live_cards) или карточка, поданная в этом проходе
    раньше (по приоритету). Без названных файлов не ждёт. Возвращает (подать, ждут)."""
    taken = set()
    for c in live_cards:
        taken |= files_of(c)
    go, held = [], []
    for it in sorted(items, key=lambda x: x["pr"]):
        fs = files_of(it["card"])
        if fs & taken: held.append(it)
        else: go.append(it); taken |= fs
    return go, held
