"""V2 E7-36: A question split by the provider must preserve its head part.

This test ensures that when a user asks a question in two turns, the system combines them
correctly without losing the head, even if a plan is waiting.
"""
import pytest
import helpers_s6_state as S
from question_kit import ACCOUNT, MATERIALS, LIVE_RULES, call, plan, job_text

def test_split_question_preserves_head_over_plan(call):
    """A question split by the provider must preserve its head part,
    even if a plan is waiting.
    """
    rig = call(**LIVE_RULES)
    
    # Establish a context with a plan
    plan(rig, asked=ACCOUNT, answer=MATERIALS)
    rig.pump(1.0)
    
    # User asks a split question
    # Turn 1: Head
    rig.w.feed(S.turn_created('u1', 'user', ''))
    rig.pump(0.3)
    rig.w.feed(S.turn_done('u1', 'user', 'Что такое'))
    rig.pump(0.5)
    
    # Turn 2: Tail
    rig.w.feed(S.turn_created('u2', 'user', ''))
    rig.pump(0.3)
    rig.w.feed(S.turn_done('u2', 'user', 'налоговый вычет'))
    rig.pump(2.0)
    
    # Check that a job was asked
    assert rig.fake.runs, "No job was asked"
    
    # Use job_text to get the actual question sent to the job
    # The last run should be the one for the combined question
    asked = job_text(rig, -1)
    
    assert 'Что такое' in asked, f"Head 'Что такое' lost. Job got: {asked!r}"
    assert 'налоговый вычет' in asked, f"Tail 'налоговый вычет' lost. Job got: {asked!r}"
    # Ensure it didn't just use the ACCOUNT text as the head
    # ACCOUNT = 'Как отразить покупку материалов'
    assert ACCOUNT not in asked, f"Context used as head: {asked!r}"
