"""Карточка (Task Master / П10, JSON) -> тексты задач для Aider + meta.json. Только стандартная библиотека.
Режим patch: у карточки есть готовые тесты (affected_tests / test_files_added / пути tests/... в тексте). Режим card: тестов нет - исполнитель пишет тест по testStrategy сам."""
import argparse, json, os, re, subprocess

ap = argparse.ArgumentParser()
ap.add_argument("--card", required=True); ap.add_argument("--tree", required=True); ap.add_argument("--hint", default="")
ap.add_argument("--task-test", required=True); ap.add_argument("--task-code", required=True); ap.add_argument("--meta", required=True)
ap.add_argument("--test-dir", default="tests"); ap.add_argument("--testpatch", default="")
a = ap.parse_args()
c = json.load(open(a.card, encoding="utf8"))
cid = re.sub(r"[^A-Za-z0-9._-]", "_", str(c.get("card_id") or c.get("id") or "card"))[:80]
text = "\n".join(str(c.get(k) or "") for k in ("title", "description", "details", "testStrategy"))
found = list(dict.fromkeys(re.findall(r"[\w./-]+\.py", text)))
code = c.get("code_files") or [p for p in found if not p.startswith("tests/") and os.path.isfile(os.path.join(a.tree, p))]
code = [p for p in code if os.path.isfile(os.path.join(a.tree, p))]
tests = c.get("affected_tests") or re.findall(r"tests/[\w./-]+\.py(?:::[\w\[\]\-.]+)?", text)
added = c.get("test_files_added") or []
_h = open(a.hint, encoding="utf8", errors="replace").read() if a.hint and os.path.exists(a.hint) else ""
if not added and _h:
    added = [m for m in re.findall(r"^diff --git a/\S+ b/(\S+)[\r]?[\n]new file mode", _h, re.M) if re.search(r"(^|/)(test_[^/]*|[^/]*_test|conftest)\.py$", m) and "tests/" in m]
_t = open(a.testpatch, encoding="utf8", errors="replace").read() if a.testpatch and os.path.exists(a.testpatch) else ""
contract = bool(_t.strip())
if contract:  # тест-контракт из предыдущего прогона: новые файлы тестов в нём - тесты карточки, режим patch
    ta = re.findall(r"^diff --git a/\S+ b/(\S+)[\r]?[\n]new file mode", _t, re.M)
    added = list(dict.fromkeys(list(added) + ta))
# стык 2 (разбор E36 06.12): тест строки - готовый охранный тест verify_all (ветка factory-gates, verify/tests/verify/...), а не
# тест, который пишет модель (карточки звали несуществующие tests/verify/..., модель писала тест и код сама - заглушки, 0 из 9 строк
# закрыто при 100+ влитых PR). Файл теста карточки, которого нет в дереве, и недостающие помощники его папки (кит) кладутся в дерево
# новыми файлами правки. Поиск: путь карточки, затем имя файла, затем строка бэклога (test_v_<строка>.py), если тестов в карточке нет.
FG = "refs/remotes/origin/factory-gates"
def _git(args):
    try: r = subprocess.run(["git", "-C", a.tree] + args, capture_output=True, timeout=300)
    except Exception: return None
    return r.stdout if r.returncode == 0 else None
overlay = []
if not contract:
    want = list(dict.fromkeys([t.split("::")[0] for t in tests] + list(added)))
    missing = [t for t in want if t not in added and not os.path.isfile(os.path.join(a.tree, t))]
    row = re.sub(r"^ROW-", "", str(c.get("source_row") or ""))
    if (missing or (not want and row)) and _git(["fetch", "-q", "origin", "+refs/heads/factory-gates:" + FG]) is not None:
        fg = [x[len("verify/"):] for x in (_git(["ls-tree", "-r", "--name-only", FG, "verify/tests"]) or b"").decode("utf8", "replace").split()]
        byname = {}
        for x in fg: byname.setdefault(os.path.basename(x), []).append(x)
        def _find(t):
            if t in fg: return t
            b = byname.get(os.path.basename(t), [])
            return b[0] if len(b) == 1 else None
        got = {t: _find(t) for t in missing}
        if not want and row:
            got["row"] = _find("test_v_" + re.sub(r"[^A-Za-z0-9]+", "_", row).strip("_") + ".py")
        for t, q0 in got.items():
            if not q0: continue
            d = os.path.dirname(q0)
            for q in [q0] + [x for x in fg if os.path.dirname(x) == d and not os.path.basename(x).startswith("test_")]:
                dst = os.path.join(a.tree, q)
                if os.path.exists(dst): continue
                data = _git(["show", FG + ":verify/" + q])
                if data is None: continue
                os.makedirs(os.path.dirname(dst), exist_ok=True); open(dst, "wb").write(data); overlay.append(q)
            if t == "row": tests = tests + [q0]
            elif t != q0: tests = [q0 if x.split("::")[0] == t else x for x in tests]
    added = list(dict.fromkeys(list(added) + [q for q in overlay if os.path.basename(q).startswith("test_")]))
    if overlay: print("verify из factory-gates: " + ", ".join(overlay))
tfiles = list(dict.fromkeys([t.split("::")[0] for t in tests] + added))
# режим patch - только если тесты уже есть в дереве или приедут в патче (added); названный в тексте, но отсутствующий на базе тест - это тест, который ещё предстоит написать
have = [t for t in tfiles if t in added or os.path.isfile(os.path.join(a.tree, t))]
if contract: have = tfiles
if os.environ.get("OVERLAY_PATCH") or os.environ.get("PRE_PATCH"): have = tfiles  # слои ещё не наложены: тесты могут приехать из них
# частичный набор тестов (одни есть, других нет) - режим card: аудит 06.12, патч с недостижимой целью жёг до 100k токенов Aider
mode = "patch" if tfiles and len(have) == len(tfiles) else "card"
# без готового теста (нет ни в дереве, ни в подсказке, ни в verify) карточка модели не выдаётся: тест и код одной модели -
# заглушки (Codex и Gemini 06.12, ACCEPT_CHECK_0612). Исполнитель видит пустой список тестов: card:no_tests, PR нет
if mode == "card":
    print("card:no_independent_test " + ", ".join(tfiles))
    mode, tfiles = "none", []
test_path = f"{a.test_dir}/test_card_{re.sub(r'[^a-z0-9]+', '_', cid.lower()).strip('_')}.py"
hint = open(a.hint, encoding="utf8", errors="replace").read()[:30000] if a.hint and os.path.exists(a.hint) else ""
head = [f"Карточка {cid}: {c.get('title', '')}", "", str(c.get("description") or ""), "", str(c.get("details") or ""), "", "Проверка: " + str(c.get("testStrategy") or ""), ""]
NOTOOLS = "Ответ - только блоки SEARCH/REPLACE для файлов из чата. Не вызывай инструменты, не пиши разметку вызовов: работай с тем, что в чате."
if mode == "card":
    # пути tests/... из «Проверки», которых нет в дереве (Task Master называет будущие tests/verify/...): замер 05.12 19:15-19:57 UTC -
    # 7 из 8 неудач: тест карточки импортировал или звал через subprocess несуществующий tests/verify/... (ModuleNotFoundError, rc=2/1)
    miss = [t for t in tfiles if not os.path.isfile(os.path.join(a.tree, t))]
    MISS = (f"Пути {', '.join(miss)} из строки «Проверка» в дереве НЕТ - это только имена будущих проверок. Не импортируй их, не вызывай через subprocess или pytest.main и не ссылайся на них: "
            f"напиши всю проверку (подготовку, вызов настоящего кода проекта, assert) прямо в `{test_path}`; имя функции теста возьми из «Проверки».") if miss else ""
    t = head + ([MISS] if MISS else []) + [f"Напиши ОДИН новый файл pytest `{test_path}`: тест по строке «Проверка» выше. Тест проверяет поведение через настоящий код проекта (хост, функции), а не заглушку собственного изготовления; до правки кода он красный (нужного поведения ещё нет), после правки зелёный.",
                "Код проекта не меняй, других файлов не создавай. Используй фикстуры и помощники, которые видны в чате (conftest.py, тесты рядом); существующие функции, классы и фикстуры бери из чата и карты репозитория. Если проверяемого поведения в коде ещё нет, назови в тесте новую функцию или параметр в модуле проекта, который называет карточка (или самом близком по карте репозитория), - их создаст следующий шаг правки кода, поэтому тест сейчас и красный. Нужную новую фикстуру объявляй в самом файле теста: conftest.py и чужие тесты не меняй.",
                # разбор 06.12 04:33 (6 карточек, проверено вторым агентом): 5 из 6 тестов невыполнимы правкой кода - требовали
                # несуществующих файлов данных и состояния git, взаимоисключающих проверок или были шагом «сначала красный тест»
                "Тест должен стать зелёным только от правки кода проекта. Не требуй файлов данных, журналов, папок, секретов и состояния git (git ls-files, git status), которых нет в дереве и которые код проекта сам не создаёт: нужные данные собери в самом тесте (tmp_path, строки в коде теста). Проверки не должны противоречить друг другу: не требуй фразу и одновременно запрет её части, числа выводи из подготовленных данных. Если карточка - только шаг «сначала красный тест», пиши тест итогового поведения, которое она описывает.",
                # живой журнал 06.12 03:30: GigaChat вместо теста задавал уточняющие вопросы и просил файлы - 3 из 3 карточек card:no_test_written
                "Вопросов не задавай и уточнений не проси: ответить некому. При неясности выбери самое простое толкование «Проверки» и напиши тест.",
                # тест пишется форматом Aider whole (ghaw-echo-worker.md): ответ - файл целиком, блоков SEARCH/REPLACE нет
                "Ответ - весь файл теста целиком: строка с путём файла, затем блок кода. Не вызывай инструменты, не пиши разметку вызовов: работай с тем, что в чате."]
    open(a.task_test, "w", encoding="utf8").write("\n".join(t))
    tests_line = f"Тест карточки: {test_path} (уже написан, лежит в чате; его не меняй)."
else:
    open(a.task_test, "w", encoding="utf8").write("")
    tests_line = "Тесты карточки уже лежат в дереве и сейчас красные: им нужны имена и поведение, которых нет в коде. Файлы тестов: " + ", ".join(tfiles)
msg = head + [tests_line, "Правь только файлы кода в echo_sync/ и tools/ (новый модуль - тоже туда): файлы в корне репозитория и в других папках ворота отклонят (keep_path, tools/echo_cloud.keep). Тесты не меняй и не создавай. Минимальная правка без лишнего. Соседние тесты не должны покраснеть.",
              "Если тесту нужно имя, которого нет в дереве, добавь его в файл кода (новый файл - блоком SEARCH/REPLACE с пустым SEARCH). conftest.py и файлы тестов не меняй: такую правку очередь отклонит (allowed-files).",
              # живой журнал 06.12 03:45: шаг кода просил «добавьте echo_sync/journal.py» и ждал ответа
              "Вопросов не задавай и файлов не проси: ответить некому. Модули, которые импортирует тест, уже в чате; пустой файл - новый модуль, напиши его.", NOTOOLS]
keep_green = [str(x) for x in (c.get("keep_green") or [])]
if keep_green:  # соседние тесты, которые сломала прошлая попытка: сейчас зелёные, должны остаться зелёными (не смешивать с affected_tests)
    msg += ["", "Не сломай эти тесты (сейчас зелёные, после правки должны остаться зелёными): " + ", ".join(keep_green)]
old_tests = [{"path": str(o["path"]), "how": str(o.get("how") or "")} for o in (c.get("old_tests") or []) if isinstance(o, dict) and o.get("path")]
if old_tests:  # старые тесты вне tests/verify, которые правка карточки обязана переписать/снять/удалить (воркер даёт их Aider на правку, ворота diff_gate их пропускают)
    msg += ["", "Исключение из правила «тесты не меняй»: эти старые тесты можно менять только так (остальные тесты не трогай):"] + ["- %s: %s" % (o["path"], o["how"]) for o in old_tests]
if hint:
    msg += ["", "Подсказка: прежний патч для этой задачи на более старой базе (может не совпасть с текущим кодом; используй смысл, не копируй вслепую):", hint]
open(a.task_code, "w", encoding="utf8").write("\n".join(msg))
json.dump({"id": cid, "mode": mode, "code_files": code, "tests": tests, "test_files": tfiles, "test_files_added": added, "test_path": test_path, "has_hint": bool(hint), "has_contract": contract,
           "order": c.get("order"), "source_row": c.get("source_row"), "card_target": c.get("target"), "overlay": overlay, "keep_green": keep_green, "old_tests": old_tests}, open(a.meta, "w", encoding="utf8"), ensure_ascii=False)
