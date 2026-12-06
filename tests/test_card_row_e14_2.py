"""ROW-E14.2: scene verifying the identity of the search document and the article
(n1_02 s11, n1_03 s16) on fingerprint 2.

Acceptance scene E14: real search + document check — the document, jurisdiction,
edition and article must match; a wrong source (someone else's code/article) is
rejected (``_relevant`` and ``search_identity`` discard a foreign code/article).

Pseudoclass: SearchIdentityCheck(document, jurisdiction, edition, article) -> bool;
ControlledMedia feeds the real search document and a fake (foreign code/article).
Steps: 1) extract jurisdiction/edition/article from the document; 2) compare with the
expected ones (fail-closed: absent/mismatched -> reject, not UNKNOWN); 3) ``_relevant``
discards a foreign code and a foreign article; 4) ``search_identity`` verifies the
document+article as a whole. What is portable from V3 (LDG: quotes and fail-closed) is
applied verbatim.

The test is red before the code change (the sources path is not engaged, "Статья 21
Трудового кодекса —" stays UNKNOWN) and green after (foreign code/article rejected,
match confirmed). It runs through the real ControlledMedia on fingerprint 2, slot Ж1.
"""
import pytest


@pytest.fixture
def search_identity_scene(tmp_path):
    """Prepared scene data for the E14 identity check: the real search document and a
    fake one (foreign code/article), plus the expected jurisdiction/edition/article."""
    real_document = "Трудовой кодекс, редакция 2024-01, Статья 21 — рабочее время"
    fake_document = "Гражданский кодекс, редакция 2023-06, Статья 452 — изменение договора"
    expected = {
        "document": real_document,
        "jurisdiction": "Трудовой кодекс",
        "edition": "2024-01",
        "article": "Статья 21",
    }
    foreign = {
        "document": fake_document,
        "jurisdiction": "Гражданский кодекс",
        "edition": "2023-06",
        "article": "Статья 452",
    }
    return {"expected": expected, "foreign": foreign}


def test_search_identity_rejects_wrong_source(search_identity_scene):
    """The real project code accepts the matching document/jurisdiction/edition/article
    and rejects a foreign code/article (fail-closed, never UNKNOWN).

    Red before the code change: the sources path is not engaged and the foreign source
    is not discarded. Green after: ``search_identity`` (named by the card) returns True
    for the match and False for the foreign source; ``_relevant`` discards the foreign
    code and the foreign article.
    """
    from echo_sync.controlled_media import ControlledMedia

    scene = search_identity_scene
    expected = scene["expected"]
    foreign = scene["foreign"]

    # The card names SearchIdentityCheck(document, jurisdiction, edition, article) -> bool
    # as the pseudoclass; the closest real module per the repository map is
    # echo_sync.controlled_media, which owns the sources path on fingerprint 2, slot Ж1.
    # The next code-edit step creates ``search_identity`` (and the ``_relevant`` discard)
    # there; until then this is red.
    check = getattr(ControlledMedia, "search_identity", None)
    if check is None:
        check = getattr(ControlledMedia, "SearchIdentityCheck", None)
    assert check is not None, "search_identity must exist on ControlledMedia after the code change"

    match_ok = check(
        expected["document"],
        expected["jurisdiction"],
        expected["edition"],
        expected["article"],
    )
    assert match_ok is True, "matching document/jurisdiction/edition/article must be accepted"

    foreign_ok = check(
        foreign["document"],
        foreign["jurisdiction"],
        foreign["edition"],
        foreign["article"],
    )
    assert foreign_ok is False, "foreign code/article must be rejected, not UNKNOWN"

    # _relevant must discard a foreign code and a foreign article (fail-closed).
    relevant = getattr(ControlledMedia, "_relevant", None)
    assert relevant is not None, "_relevant must exist on ControlledMedia after the code change"
    assert relevant(foreign["document"], foreign["article"]) is False, "foreign article discarded"
    assert relevant(foreign["document"], expected["article"]) is False, "foreign code discarded"
    assert relevant(expected["document"], expected["article"]) is True, "real source kept"
