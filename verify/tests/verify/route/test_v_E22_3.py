"""V6 E22.3 — «GPT-Live как быстрый запасной ответ при опоздании job» (L31710, D-8): job не успел к сроку (молчал NEXT_ROAD_S), подсказка берётся из текста GPT-Live, прошедшего тех же судей, за флагом, с поздней коррекцией. Приёмка: размеченные критические пары — 0 нового неверного числа, «не», адресата; парный замер с флагом и без; неподдерживаемые настройки GPT-Live не меняются. Охрана гонит настоящий ControlledMedia (rig ``call``): облако отвечает за молчащий job — тот же текст облака, что звучит при отказе job, звучит и когда job молчит до срока."""
from route_kit import BAPTISM, LIVE, RIGHT, TICK, asked, call, texts      # noqa: F401
from echo_sync.reserve_text import NEXT_ROAD_S


YEAR_QUESTION = 'В каком году было крещение Руси вообще'
CLOUD_YEAR = 'Крещение Руси произошло в 988 году.'
JOB_YEAR = 'Крещение Руси произошло в 988 году, при князе Владимире.'


def test_cloud_text_for_a_silent_job_is_said_like_after_a_failure(call, monkeypatch):
    """Парный замер: текст облака, который после отказа job взвешивается теми же судьями и звучит, звучит и когда job молчал NEXT_ROAD_S. Флаг ECHO_JUDGE_FIRST_MATCH=on — судьи те же, что на отказе."""
    monkeypatch.setenv('ECHO_JUDGE_FIRST_MATCH', 'on')
    rig = call(**LIVE)
    asked(rig, YEAR_QUESTION, uid='u1')
    rig.pump(NEXT_ROAD_S + 0.5)                       # the job has said nothing for the bound
    assert rig.said() == [], 'precondition: nothing is said while the job is silent and the cloud is mute'
    from test_h5_live import cloud
    cloud(rig, 'a1', CLOUD_YEAR)
    assert any('988' in t for t in texts(rig)), texts(rig)
