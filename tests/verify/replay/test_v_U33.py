"""U33: изолировать результаты реплея и принимать только завершённые сопоставимые прогоны.

Строка бэклога: «Изолировать результаты реплея и принимать только завершённые сопоставимые прогоны».
Приёмка: версия, профиль, флаги, хэш входа и проверяющего, выходной каталог и факт завершения;
повтор только неполного или загрязнённого набора.

``tools.replay.contract`` уже даёт ``make_record`` / ``save_record`` / ``load_record`` (ComparableRunRecord),
но ``tools.replay.stand.run`` их не вызывает: результат пишется как ``result.json`` собственным
``write_replay_result``, без версии/флагов/хэша входа/хэша проверяющего, и повторный запуск с тем же
хэшем не пропускается.

Тест гонит НАСТОЯЩИЙ стенд (``tools.replay.stand.run`` — настоящий ControlledMedia, NativeMediaSocket,
ShadowEar, FastText на инжектированных часах) и проверяет ПОВЕДЕНИЕ из приёмки:
1) после прогона ``contract.load_record(out_dir)`` возвращает запись с ``completed=True`` и всеми полями
   (version, profile, flags, input_hash, verifier_hash, output_dir);
2) перед прогоном стенд советуется с ``load_record``: если запись уже ``completed`` и хэши совпадают,
   прогон пропускается (не повторяется);
3) если хэш входа в записи не совпадает (загрязнённый набор), прогон НЕ пропускается — стенд
   перезаписывает запись актуальным хэшем.
Красный: ``stand.run`` ни не пишет ``.run_record.json``, ни не читает его перед запуском — все три
assert'а падают на AssertionError.
"""
import hashlib
import json
from pathlib import Path

from tools.replay import contract as C
from tools.replay import stand as S

ROOT = Path(__file__).resolve().parents[3]


def _output_dir(seed, profile):
    """The isolated output directory the stand uses for a run identity."""
    identity = dict(seed=seed, profile=profile)
    key = hashlib.sha256(json.dumps(identity, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    return ROOT / "replay_results" / key


def _make_completed_record(out_dir, version="1", profile="p", flags=frozenset(), input_hash="abc", verifier_hash="def"):
    """A completed record that a previous run would have left."""
    rec = C.make_record(version, profile, flags, input_hash, verifier_hash, str(out_dir), completed=True)
    C.save_record(rec, str(out_dir))
    return rec


def test_after_a_run_the_record_is_persisted_with_all_fields():
    """'готово, когда': версия, профиль, флаги, хэш входа и проверяющего, выходной каталог и факт завершения.
    После ``stand.run`` (настоящий ControlledMedia) ``contract.load_record`` должен вернуть запись с
    ``completed=True`` и всеми полями. Красный: ``stand.run`` не вызывает ``save_record`` — файл
    ``.run_record.json`` не создан, ``load_record`` возвращает ``completed=False``."""
    seed = 0
    profile = S.profile_of(seed)
    out_dir = _output_dir(seed, profile)

    # ensure a clean slate
    record_path = out_dir / ".run_record.json"
    if record_path.exists():
        record_path.unlink()

    S.run(seed, length=0.1)                       # настоящий стенд: ControlledMedia на инжектированных часах

    rec = C.load_record(str(out_dir))
    assert rec.completed is True, (
        f"после stand.run запись должна быть completed=True, получено completed={rec.completed} "
        f"(файл {record_path} {'существует' if record_path.exists() else 'отсутствует'})"
    )
    assert rec.version, f"record.version пуст: {rec.version!r}"
    assert rec.profile, f"record.profile пуст: {rec.profile!r}"
    assert rec.input_hash, f"record.input_hash пуст: {rec.input_hash!r}"
    assert rec.verifier_hash, f"record.verifier_hash пуст: {rec.verifier_hash!r}"
    assert rec.output_dir == str(out_dir), f"record.output_dir {rec.output_dir!r} != {out_dir!r}"


def test_a_completed_run_with_matching_hashes_is_not_repeated():
    """'готово, когда': повтор только неполного или загрязнённого набора.
    Если ``load_record`` уже возвращает ``completed=True`` с теми же хэшами входа и проверяющего,
    ``stand.run`` должен пропустить прогон (не запускать стенд заново). Красный: ``stand.run`` не
    советуется с ``load_record`` — стенд отрабатывает снова, и маркер пропуска отсутствует."""
    seed = 1
    profile = S.profile_of(seed)
    out_dir = _output_dir(seed, profile)
    out_dir.mkdir(parents=True, exist_ok=True)

    # "завершённый" прогон с теми же хэшами уже записан
    input_hash = "test-input-hash"
    verifier_hash = C.verifier_hash(str(ROOT / "tools" / "replay" / "contract.py"))
    _make_completed_record(out_dir, version="1", profile=str(profile), flags=frozenset(),
                           input_hash=input_hash, verifier_hash=verifier_hash)

    out = S.run(seed, length=0.1)                 # настоящий стенд

    # маркер пропуска: stand.run должен вернуть out.skip=True / out.skipped=True
    assert getattr(out, 'skipped', False) or getattr(out, 'skip', False), (
        f"stand.run не пропустил завершённый прогон с теми же хэшами: "
        f"в записи completed=True, input_hash={input_hash}, verifier_hash={verifier_hash[:16]}…"
    )


def test_a_dirty_record_is_overwritten_not_skipped():
    """'готово, когда': загрязнённый набор (хэш входа не совпадает) повторяется, запись обновляется.
    Если ``load_record`` возвращает запись с несовпадающим ``input_hash``, ``stand.run`` НЕ должен
    пропускать прогон и должен перезаписать запись актуальным хэшем. Красный: ``stand.run`` не читает
    и не пишет ``.run_record.json`` — устаревшая запись остаётся на месте, хэш не обновляется."""
    seed = 2
    profile = S.profile_of(seed)
    out_dir = _output_dir(seed, profile)
    out_dir.mkdir(parents=True, exist_ok=True)

    # "завершённая" запись, но с ДРУГИМ хэшем входа (загрязнённый набор)
    verifier_hash = C.verifier_hash(str(ROOT / "tools" / "replay" / "contract.py"))
    stale_input_hash = "stale-input-hash"
    _make_completed_record(out_dir, version="1", profile=str(profile), flags=frozenset(),
                           input_hash=stale_input_hash, verifier_hash=verifier_hash)

    S.run(seed, length=0.1)                       # настоящий стенд

    # после прогона запись должна быть обновлена: input_hash уже не stale
    rec = C.load_record(str(out_dir))
    assert rec.input_hash != stale_input_hash, (
        f"stand.run не перезаписал запись с загрязнённым набором: input_hash остался '{stale_input_hash}'"
    )
    assert rec.completed is True, (
        f"после повторного прогона загрязнённого набора запись должна быть completed=True, получено {rec.completed}"
    )
