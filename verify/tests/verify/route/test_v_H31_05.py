"""V6 H31-05: «the controller reads the flag replaces: the provisional refusal is lifted when the real text has come; a refusal is not glued to an answer»."""
from route_kit import BAPTISM, LIVE, RIGHT, asked, call, texts, cloud      # noqa: F401
from echo_sync.tail_guard import GIVE_UP_S


def test_after_the_refusal_the_cloud_text_replaces_it_and_is_not_glued(call):
    rig = call(**{**LIVE, 'tail_guard': 'on'})
    asked(rig, BAPTISM, uid='u1')
    rig.pump(GIVE_UP_S + 1.0)

    said_before = texts(rig)
    assert any('Ответа пока нет' in t for t in said_before), f'the refusal was never said: {said_before}'

    cloud(rig, 'a1', RIGHT)
    rig.pump(1.0)

    said = texts(rig)
    assert any('988' in t for t in said), f'the answer never reached the ear: {said}'
    assert not any('Ответа пока нет' in t for t in said), f'the refusal was not lifted: {said}'
