class _E89Table(dict):
    """E89: the table carries the spoken forms the TTS path actually produces, not the raw probes."""

    def __missing__(self, key):
        from echo_sync.controlled_host import spoken_form

        value = spoken_form(key)
        self[key] = value
        return value


E89_TABLE = _E89Table()

E48_REPORT_PATH = None


def check_e89(captured: str, probe: str) -> bool:
    expected = E89_TABLE[probe]
    return captured == expected
