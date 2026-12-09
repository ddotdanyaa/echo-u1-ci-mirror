"""V4 E94: k02 noise — a real question after noise turns must still be answered (not swallowed)."""
from answer_kit import call, texts, TICK, LIVE
import helpers_s6_state as S


def test_k02_noise_does_not_swallow_real_question(call):
    """k02 «шум»: cloud turns of talk («э-э-э», «не знаю») each open a job. A real question said by the ear afterwards must still be answered — its answer must reach the listener."""
    rig = call(**LIVE)

    for i, noise in enumerate(['э-э-э', 'не знаю']):
        rig.w.feed(S.turn_created(f'n{i}', 'user', noise))
        rig.w.feed(S.turn_done(f'n{i}', 'user', noise))
        rig.pump(TICK * 2)

    rig.w.feed(S.turn_created('q1', 'user', 'сколько'))
    rig.w.feed(S.turn_done('q1', 'user', 'сколько будет пять на тридцать'))
    rig.pump(TICK * 5)

    said = texts(rig)
    assert 'Сто пятьдесят' in ' '.join(said), f"k02: the real question after noise got no answer: {said}"
