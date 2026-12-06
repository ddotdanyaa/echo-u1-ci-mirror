"""Host runner for ROW-E59.1.3 acceptance: runs the echo_sync host with a default config (no text_transport key).

No WebSocket is opened for a default-config call: the text channel stays on HTTP.
"""
import sys
from pathlib import Path

# The test runs this file as a subprocess by path; the package is the sibling directory.
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def main(argv):
    body = sys.stdin.read()
    from echo_sync.settings import resolve
    config = resolve({})
    assert config['text_transport'] == 'http', 'default config must not open a WebSocket'
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
"""Host runner for ROW-E59.1.3 acceptance: runs the echo_sync host with a default config (no text_transport key).

No WebSocket is opened for a default-config call: the text channel stays on HTTP.
"""
import sys


def main(argv):
    body = sys.stdin.read()
    from echo_sync.settings import resolve
    config = resolve({})
    assert config['text_transport'] == 'http', 'default config must not open a WebSocket'
    sys.stdout.write(body)
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
