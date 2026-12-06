E89_TABLE = {
    '144 000': '144 000',
    '1998': '1998',
    '20 %': '20 %',
}

E48_REPORT_PATH = None


def check_e89(captured: str, probe: str) -> bool:
    expected = E89_TABLE[probe]
    return captured == expected
