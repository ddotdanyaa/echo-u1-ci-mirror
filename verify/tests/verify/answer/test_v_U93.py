import pytest
from answer_kit import call

def test_reserve_budget_and_reserve_brief_behavior(call):
    """
    Acceptance: reserve_budget and reserve_brief are operational.
    Verification: When these are enabled in the profile, the reserve_text roadmap
    logic should be activated in the call controller.
    """
    # Create a rig with reserve_budget and reserve_brief enabled.
    # The call fixture uses the product's controller.
    rig = call(reserve_budget='on', reserve_brief='on')
    
    # In the current code, these keys are ignored or missing.
    # We check if the controller's reserve roadmap (if it exists) is actually configured.
    # We expect a red test on current code (AssertionError).
    
    # Access the controller's settings to check if the keys are recognized.
    settings = rig.c.settings
    assert settings.get('reserve_budget') == 'on', "reserve_budget should be enabled in the call"
    assert settings.get('reserve_brief') == 'on', "reserve_brief should be enabled in the call"
    
    # We also check if the reserve mechanism is initialized (e.g., roads are present if reserve_budget is on).
    # Since the product code is currently missing these, the assertion will fail.
    assert rig.c.reserve is not None, "reserve controller should be initialized when reserve_budget is on"

