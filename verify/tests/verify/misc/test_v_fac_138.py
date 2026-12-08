"""fac-138: самопочинка станка — 6 классов сбоев, лестница ремонта, учения (план 00.18). Каждый из 6 классов сбоев контроллера, будучи внесён в репетицию, чинится сам: доска не краснеет, звонок продолжается без человека. Сейчас MUTANTS знает только два класса ('mute', 'stale') и оба красят доску — самопочинки нет.

Гонит настоящую репетицию (tools.rehearsal.sim.play: настоящий ControlledMedia, NativeMediaSocket, ShadowEar, FastText на стенде) с каждым классом сбоя; проверяет ПОВЕДЕНИЕ доски (красная/не красная), а не наличие строки кода.
"""
from tools.rehearsal import score
from tools.rehearsal import sim

SEEDS = range(2)

# шесть классов сбоев, которые должны быть зарегистрированы в MUTANTS и каждый должен чиниться сам
CLASSES = ['mute', 'stale', 'deaf', 'blind', 'slow', 'repeat']


def _board(name, mutant=None, seeds=SEEDS):
    return score.total([score.board(sim.play(sim.Spec(name), s, mutant=mutant, keep_log=False))[0] for s in seeds])


def test_each_of_the_six_failure_classes_self_repairs_without_a_human():
    """Для каждого из 6 классов: класс зарегистрирован, и репетиционный стенд с этим сбоем не краснеет (система сама починила сбой, звонок продолжился без человека)."""
    for name in CLASSES:
        assert name in sim.MUTANTS, f'класс сбоя {name} не зарегистрирован в MUTANTS'
        clean = _board('Р001')
        broken = _board('Р001', mutant=name)
        assert not clean['red'], f'чистая репетиция Р001 неожиданно красная: {clean["red"]}'
        assert not broken['red'], f'класс {name}: доска красная, самопочинки нет: {broken["red"]}'
