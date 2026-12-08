"""V6 E22.3 — «GPT-Live как быстрый запасной ответ при опоздании job» (L31710, D-8): job не успел к сроку (молчал NEXT_ROAD_S), подсказка берётся из текста GPT-Live, прошедшего тех же судей, за флагом, с поздней коррекцией. Приёмка: размеченные критические пары — 0 нового неверного числа, «не», адресата; парный замер с флагом и без; неподдерживаемые настройки GPT-Live не меняются. Охрана гонит настоящий ControlledMedia (rig ``call``): облако отвечает за молчащий job. Пока ``cm_route._cloud_for_late_job`` не влит, тест красный."""
from route_kit import LIVE, asked, call, cloud                              # noqa: F401
from echo_sync.reserve_text import NEXT_ROAD_S


CAPITAL = 'Какая столица Австралии вообще'
CLOUD_RIGHT = 'Столица Австралии — Канберра.'
JOB_RIGHT = 'Столица Австралии — Канберра, город на юго-востоке страны.'


def test_cloud_text_said_when_job_silent_for_next_road_s(call):
    """The job of the open question has said nothing for NEXT_ROAD_S and the cloud has a text for it: the cloud's text is weighed by the same judges as after a failure of the job and said if they pass."""
    rig = call(**LIVE)
    asked(rig, CAPITAL, uid='u1')
    rig.pump(NEXT_ROAD_S + 0.5)
    assert rig.said() == [], 'precondition: nothing is said while the job is silent and the cloud is mute'
    cloud(rig, 'a1', CLOUD_RIGHT)
    assert any('Канберра' in t for t in rig.said()), rig.said()


def test_cloud_text_that_came_early_is_weighed_on_the_tick_when_job_is_late(call):
    """The cloud's text came at once (1-1.5 s), the job is silent: no event of the cloud comes later, the tick weighs it when the job is NEXT_ROAD_S late."""
    rig = call(**LIVE)
    asked(rig, CAPITAL, uid='u1')
    cloud(rig, 'a1', CLOUD_RIGHT)
    assert rig.said() == [], 'precondition: set aside while the job has its time'
    rig.pump(NEXT_ROAD_S + 0.5)
    assert any('Канберра' in t for t in rig.said()), rig.said()


def test_late_job_does_not_break_in_on_cloud_portion_already_said(call):
    """After the cloud's text stood in for the silent job, the late job's answer does not get said again: the portion already said is not repeated."""
    rig = call(**LIVE)
    asked(rig, CAPITAL, uid='u1')
    rig.pump(NEXT_ROAD_S + 0.5)
    cloud(rig, 'a1', CLOUD_RIGHT)
    rig.pump(0.5)
    said_after_cloud = list(rig.said())
    assert said_after_cloud, 'precondition: the cloud stood in (fails until _cloud_for_late_job is merged)'
    rig.job_says(0, JOB_RIGHT)
    rig.job_ends(0)
    rig.pump(0.5)
    assert rig.said() == said_after_cloud, 'the late job does not break in on a portion that was said'
