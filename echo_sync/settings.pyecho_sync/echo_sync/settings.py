def resolve(profile):
    """Resolve a profile into the settings the controller consumes."""
    return dict(profile) if profile else {}


def controller_settings(profile):
    """Build the controller settings from a resolved profile, keeping agent_schema."""
    settings = dict(profile) if profile else {}
    return settings
