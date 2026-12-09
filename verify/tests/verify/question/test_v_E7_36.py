"""V2 E7-36: A question split by the provider must preserve its head part.

This test ensures that when a user asks a question in two turns, the system combines them
correctly without losing the head, even if a plan is waiting.
"""
import pytest
from question_kit import ACCOUNT, MATERIALS, LIVE_RULES, call, plan, user_turn

def test_split_question_preserves_head(call):
    """Test that a split question preserves the head during a plan."""
    rig = call(**LIVE_RULES)
    plan(rig, asked=ACCOUNT, answer=MATERIALS)
    
    # Simulate split question turns
    user_turn(rig, 'u1', 'Что такое')
    user_turn(rig, 'u2', 'налоговый вычет')
    
    # Pump to let processing happen
    rig.pump(2.0)
    
    # Check the latest question asked to the job
    assert rig.fake.runs, "No job was asked"
    asked = rig.fake.runs[-1].question
    
    assert 'Что такое' in asked, f"Head lost in: {asked}"
    assert 'налоговый вычет' in asked, f"Tail lost in: {asked}"
