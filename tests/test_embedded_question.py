def test_embedded_question():
    from echo_sync.classifier import _clause_question
    res = _clause_question("Но ведь причина есть, мы же договорились.", None, {}, False)
    assert res is None
    assert getattr(res, 'by_trigger', None) is not True
