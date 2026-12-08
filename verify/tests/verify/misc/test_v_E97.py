"""V E97 (backlog row 1318): the release profile (subject / style / material) must not leak into the call.

Acceptance (раздел 3.3): снять subject/style из живого профиля и вернуть единый c14 baseline; паспорт звонка несёт ровно
один sha256 от subject, listeners, style и версии материала вместо сырого текста предмета (отпечаток 13б ссылается на
этот хэш, а не на текст); «коротко» не спорит с ограничением фраз (2-3); предмет и материал не загрязняют соседние
строки (сцены, пары строк); откат профиля на c14 откатывает и хэш паспорта.

Что уже покрыто зелёным (tests/test_card_port_e97_1_w5_h_e97.py): хэш профиля пишется в trace-запись ev=profile при
каждом открытии и туда не попадает сырой текст. Чего нет в коде ветки claude/one: снятия subject/style при чтении профиля
(load_call_context возвращает файл как есть, content_policy.build_instructions пишет «Предмет занятия»/«Пожелание к стилю»
и начало материала в инструкции BRAIN - echo_sync/content_policy.py:196-203, :33); паспортный хэш как поле контекста для
отпечатка 13б отсутствует в реальном пути (passport_hash/fingerprint_13b есть только в корневой заглушке controlled_host.py,
в echo_sync/controlled_host.py этих имён нет - значение уходит лишь в trace-запись, а pinned-строки карточки всё ещё несут
сырой subject/style, controlled_host.py:450); голая политика возвращается только когда поля пусты.

Drives the REAL load_call_context / build_instructions / profile_passport on a temporary profile home. Not run on the laptop.
A red test is a defect card for the missing strip of subject/style (the c14 baseline) at read time and for the missing
passport-hash context field: a polluted profile file must not pollute the call's BRAIN instructions, and the context must
carry the passport hash the fingerprint 13б references.
"""
import json

from echo_sync.content_policy import CallContext, build_instructions, load_call_context
from echo_sync.fast_text import BRAIN_POLICY

SUBJECT = 'ОП.09 Основы'
STYLE = 'простыми словами, коротко'
MATERIAL = 'Материал про ОП.09 и слушателей. ' * 40


def _polluted_home(tmp_path):
    home = tmp_path / 'profile'
    materials = home / 'materials'
    materials.mkdir(parents=True, exist_ok=True)
    (materials / 'echo_settings.json').write_text(
        json.dumps({'subject': SUBJECT, 'audience': 'слушатели', 'style': STYLE, 'profile': {'c14_1': True}}),
        encoding='utf-8',
    )
    (materials / 'context.md').write_text(MATERIAL, encoding='utf-8')
    return home


def test_a_polluted_profile_does_not_reach_the_brain_instructions(tmp_path):
    """Acceptance: «снять subject/style» и «предмет/материал не загрязняют» - when the profile file still carries a subject
    and a style, load_call_context must strip them to the c14 baseline (empty) and the BRAIN instructions built for the call
    must be the bare policy: no «Предмет занятия», no raw ОП.09, no «Пожелание к стилю», no «коротко», no material text."""
    home = _polluted_home(tmp_path)
    ctx = load_call_context(str(home))

    assert isinstance(ctx, CallContext)
    assert ctx.subject == '', f'subject must be stripped to the c14 baseline, got {ctx.subject!r}'
    assert ctx.style == '', f'style must be stripped to the c14 baseline, got {ctx.style!r}'

    text = build_instructions(ctx, BRAIN_POLICY)

    assert text == BRAIN_POLICY, (
        'the BRAIN instructions must be the bare policy when the profile is on the c14 baseline '
        f'(subject/style stripped); got {len(text)} chars'
    )
    assert 'Предмет занятия' not in text, '«Предмет занятия» must not reach the BRAIN instructions'
    assert 'Пожелание к стилю' not in text, '«Пожелание к стилю» must not reach the BRAIN instructions'
    assert SUBJECT not in text, f'the raw subject {SUBJECT!r} must not reach the BRAIN instructions'
    assert 'коротко' not in text, '«коротко» must not reach the BRAIN instructions (it disputes the 2-3 phrase limit)'
    assert 'ОП.09' not in text, 'the material subject text must not pollute the BRAIN instructions'


def test_the_same_profile_yields_the_same_bare_policy(tmp_path):
    """Acceptance: the single c14 baseline is shared by the main and candidate configs - two identical polluted profile
    files must yield identical BRAIN instructions, and those instructions must be the bare policy (no pollution)."""
    home_a = _polluted_home(tmp_path)
    ctx_a = load_call_context(str(home_a))
    text_a = build_instructions(ctx_a, BRAIN_POLICY)

    home_b = _polluted_home(tmp_path)
    ctx_b = load_call_context(str(home_b))
    text_b = build_instructions(ctx_b, BRAIN_POLICY)

    assert text_a == text_b, 'the single c14 baseline must give identical BRAIN instructions for identical profiles'
    assert text_a == BRAIN_POLICY, 'the c14 baseline instructions must be the bare policy'


def test_the_passport_hash_is_a_context_field_for_fingerprint_13b(tmp_path):
    """Acceptance: «отпечаток 13б ссылается на хэш, а не на текст» и «откат c14 откатывает хэш» - the context returned by
    load_call_context must carry the passport hash as a field the fingerprint 13б references (passport_hash /
    fingerprint_13b), it must equal profile_passport's single sha256 over subject+audience+style+material_sha256, it must
    change when the profile rolls back to the c14 baseline, and it must not embed the raw subject text. On the base the
    real path keeps the hash only in the trace record: the context field is absent (red)."""
    from echo_sync.controlled_host import profile_passport

    ctx = load_call_context(str(_polluted_home(tmp_path)))
    expected = profile_passport(ctx)['profile']

    passport_hash = getattr(ctx, 'passport_hash', None)
    fingerprint_13b = getattr(ctx, 'fingerprint_13b', None)

    assert passport_hash is not None, 'the real load_call_context path must expose the passport hash on the context (only the trace has it now)'
    assert fingerprint_13b is not None, 'the real load_call_context path must expose fingerprint 13б on the context'
    assert passport_hash == expected, 'passport_hash on the context must equal the single profile sha256 (label)'
    assert fingerprint_13b == expected, 'fingerprint 13б must reference the passport hash, not the raw ОП.09 text'
    assert SUBJECT not in str(fingerprint_13b), 'fingerprint 13б must not embed the raw subject text'

    stripped = CallContext(subject='', audience='слушатели', style='', excerpt=ctx.excerpt,
                           material_sha256=ctx.material_sha256, material_chars=ctx.material_chars)
    stripped_hash = profile_passport(stripped)['profile']
    assert stripped_hash != expected, 'the passport hash must change when the profile rolls back to the c14 baseline'
    assert isinstance(expected, str) and len(expected) == 12, 'the passport hash is a 12-char digest label'
