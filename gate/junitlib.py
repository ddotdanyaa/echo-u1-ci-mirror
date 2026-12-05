"""Общий разбор junit (pytest) для verdict.py и junit2base.py. Только stdlib."""
import glob
import os
import re
import xml.etree.ElementTree as ET

_TIMEOUT = re.compile(r"Timeout\s*\(>\s*[\d.]+\s*s\)\s*from pytest-timeout|\+{3,}\s*Timeout\s*\+{3,}")
_FRAME = re.compile(r"([\w./\\\-]+\.py):(\d+)")


def nodeid(tc):
    f = tc.get("file")
    cls = tc.get("classname") or ""
    name = tc.get("name") or ""
    if f:
        parts = [p for p in cls.split(".") if p[:1].isupper()]
        return "::".join([f.replace("\\", "/")] + parts + [name])
    if not cls:
        # ошибка сбора: name вида `tests.verify.x` без `::` -> `tests/verify/x.py`
        if ("::" not in name and "/" not in name and "\\" not in name and "." in name
                and not name.endswith(".py") and re.fullmatch(r"[\w.\-]+", name)):
            return name.replace(".", "/") + ".py"
        return name
    ps = cls.split(".")
    i = 0
    while i < len(ps) and not ps[i][:1].isupper():
        i += 1
    mod, classes = ps[:i], ps[i:]
    return "::".join(["/".join(mod) + ".py"] + classes + [name])


def signature(el):
    """(exc, where): exc = тип исключения, where = последний кадр 'файл.py:строка'."""
    text = (el.text or "") + "\n" + (el.get("message") or "")
    if _TIMEOUT.search(text):  # pytest-timeout: место случайное, подпись одна
        return "Timeout", ""
    exc = el.get("type") or ""
    if not exc:
        m = re.search(r"^E\s+([A-Za-z_][\w.]*)", text, re.M)
        exc = m.group(1) if m else (el.get("message") or "").split(":")[0].strip()
    exc = exc.rsplit(".", 1)[-1]
    frames = _FRAME.findall(text)
    where = "%s:%s" % frames[-1] if frames else ""
    return exc, where.replace("\\", "/")


def same_place(a, b):
    """Место совпадает по файлу (номер строки при правке кода сдвигается)."""
    return a.rsplit(":", 1)[0] == b.rsplit(":", 1)[0]


def sig_match(base, cand):
    """base, cand = {exc, where}. Новым красным подпись считается только при смене КЛАССА ошибки
    (AssertionError -> ImportError/NameError/AttributeError/TypeError...): сообщение и строка того же класса не важны.
    Мягкие классы (утверждение, тайм-аут, общий Failed) между собой не различаются: это случайные или медленные падения."""
    be, ce = base.get("exc"), cand.get("exc")
    if be == ce:
        return True
    if be in SOFT and ce in SOFT:
        return True
    # повтор упавшего теста (rerunfailures) на втором заходе валится внутри pytest: AssertionError в _pytest/fixtures.py
    # вместо настоящей причины - след режима прогона, не изменение теста
    if be == "AssertionError" and "/_pytest/" in (base.get("where") or "") and ce != "Timeout":
        return True
    if ce == "AssertionError" and "/_pytest/" in (cand.get("where") or "") and be != "Timeout":
        return True
    return False


SOFT = ("AssertionError", "Timeout", "Failed")


def load_dir(d):
    """-> {'tests': {nodeid: status}, 'failed': {nodeid: {exc, where}}, 'skipped': set}.
    Бросает FileNotFoundError, если junit нет, ET.ParseError на битом XML."""
    files = sorted(glob.glob(os.path.join(d, "*.xml")) + glob.glob(os.path.join(d, "**", "*.xml"), recursive=True))
    files = sorted(set(files))
    if not files:
        raise FileNotFoundError("нет junit в " + d)
    return load_files(files)


def load_files(files):
    tests, failed, skipped = {}, {}, set()
    for f in files:
        root = ET.parse(f).getroot()
        for tc in root.iter("testcase"):
            nid = nodeid(tc)
            bad = tc.find("failure")
            if bad is None:
                bad = tc.find("error")
            if bad is not None:  # errors считаются упавшими (Р3)
                exc, where = signature(bad)
                failed[nid] = {"exc": exc, "where": where}
                tests[nid] = "failed"
                skipped.discard(nid)
            elif tc.find("skipped") is not None:
                if nid not in failed:
                    skipped.add(nid)
                    tests[nid] = tests.get(nid) or "skipped"
            else:
                tests.setdefault(nid, "passed")
    return {"tests": tests, "failed": failed, "skipped": skipped}
