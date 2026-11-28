# factory-backlog-id: U62.s2
import random
from tools.replay.stand import ask

def test_stand_end_to_end():
    # The engine must produce exact strings for the given seed.
    # If the environment (iPhone vs Linux) differs in random generation or string handling,
    # this will fail.
    rng = random.Random(42)
    
    # First call with seed 42
    q1 = ask(rng)
    assert q1.family == 'year'
    assert q1.params == (0,)
    assert q1.text == 'В каком году было крещение Руси?'
    
    # Second call
    q2 = ask(rng, last=q1)
    assert q2.family == 'money'
    assert q2.params == (60, 30)
    assert q2.text == 'Если у меня было 60 рублей и я потратил 30 рублей, сколько денег осталось?'
