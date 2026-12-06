from urllib.parse import urlsplit

CODEX_HOST = 'chatgpt.com'
CODEX_BASE = 'https://' + CODEX_HOST + '/backend-api/codex'
FAST_URL = CODEX_BASE + '/responses'
WS_URL = 'wss://' + CODEX_HOST + '/backend-api/codex/responses'
PING_URL = 'https://' + CODEX_HOST + '/cdn-cgi/trace'


def official_codex(url):
    try:
        p = urlsplit(str(url or ''))
        return p.scheme == 'https' and p.hostname == CODEX_HOST and p.port in (None, 443) and p.path.rstrip('/') == '/backend-api/codex' and not p.username and not p.password
    except ValueError:
        return False
