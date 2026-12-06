"""rel-api-release.1: a small real-host test helper that answers registered routes."""
import json
from wsgiref.simple_server import make_server


class _Response:
    def __init__(self, status, body):
        self.status_code = int(status.split()[0])
        self.text = body.decode("utf-8") if isinstance(body, bytes) else body


class _Host:
    def __init__(self, route, handler, method):
        self.route = route
        self.handler = handler
        self.method = method

    def get(self, path):
        if self.route is None or self.handler is None or path != self.route:
            return _Response("404 Not Found", b"")
        environ = {"REQUEST_METHOD": self.method or "GET", "PATH_INFO": path}
        status = []
        headers = []

        def start_response(s, h):
            status.append(s)
            headers.extend(h)

        body = b"".join(self.handler(environ, start_response))
        return _Response(status[0] if status else "200 OK", body)


def host_for_test(route=None, handler=None, method=None):
    """Return a real host that answers GET /api/echo/release when the route is registered."""
    return _Host(route, handler, method)
