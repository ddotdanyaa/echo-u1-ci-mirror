def is_enabled(name):
    """Return whether a feature flag is enabled. Defaults to False."""
    import os
    if name == 'ws_text_transport':
        val = os.environ.get('WS_TEXT_TRANSPORT', '1').lower()
        return val in ('1', 'true', 'yes', 'on')
    return False
