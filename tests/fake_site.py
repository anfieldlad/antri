"""A tiny ticket site with a waiting room, for end-to-end tests.

Timeline: the event page says "not open yet" for ``opens_after`` seconds. Then it
either redirects to the queue, shows a join button that links to it, or (when
``has_queue`` is false) simply shows "Buy tickets". In the queue, the position
drops by ``rate`` per second, updated by the page's own JavaScript like real
waiting rooms do, and the page moves itself to /form when it reaches zero.
"""

from __future__ import annotations

import http.server
import json
import threading
import time
from dataclasses import dataclass, field

_QUEUE_PAGE = """<!doctype html><title>Waiting room</title>
<p>Keep this tab open.</p><div>POSISI ANDA</div><div id="pos">...</div>
<div>ETA:</div>
<script>
setInterval(async () => {
  const {position} = await (await fetch('/status')).json();
  if (position <= 0) { location = '/form'; return; }
  document.getElementById('pos').textContent = position;
}, 150);
</script>"""


@dataclass
class FakeTicketSite:
    opens_after: float = 1.0
    start_position: int = 40
    rate: float = 40.0
    has_queue: bool = True
    join_button: bool = False
    _start: float = field(default_factory=time.monotonic, init=False)
    _queued_at: float | None = field(default=None, init=False)
    _server: http.server.ThreadingHTTPServer | None = field(default=None, init=False)

    @property
    def url(self) -> str:
        assert self._server is not None, "site not started"
        return f"http://127.0.0.1:{self._server.server_address[1]}/event"

    def start(self) -> None:
        site = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                site._handle(self)

            def log_message(self, format: str, *args: object) -> None:
                pass

        self._start = time.monotonic()
        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()

    def _is_open(self) -> bool:
        return time.monotonic() - self._start >= self.opens_after

    def _position(self) -> int:
        if self._queued_at is None:
            return self.start_position
        elapsed = time.monotonic() - self._queued_at
        return max(0, int(self.start_position - elapsed * self.rate))

    def _handle(self, request: http.server.BaseHTTPRequestHandler) -> None:
        if request.path == "/event":
            if not self._is_open():
                self._html(request, "<h1>Fun Run</h1><p>Opens at 11:00. Info antrian menyusul.</p>")
            elif not self.has_queue:
                self._html(request, "<h1>Fun Run</h1><a href='/form'>Buy tickets</a>")
            elif self.join_button:
                self._html(request, "<h1>Fun Run</h1><a href='/queue'>Register now</a>")
            else:
                request.send_response(302)
                request.send_header("Location", "/queue")
                request.end_headers()
        elif request.path == "/queue":
            if self._queued_at is None:
                self._queued_at = time.monotonic()
            self._html(request, _QUEUE_PAGE)
        elif request.path == "/status":
            body = json.dumps({"position": self._position()}).encode()
            self._send(request, body, "application/json")
        elif request.path == "/form":
            self._html(
                request,
                "<h1>Registration</h1><input name=name><input name=id><button>Next</button>",
            )
        else:
            request.send_response(404)
            request.end_headers()

    def _html(self, request: http.server.BaseHTTPRequestHandler, body: str) -> None:
        self._send(request, body.encode(), "text/html; charset=utf-8")

    @staticmethod
    def _send(request: http.server.BaseHTTPRequestHandler, body: bytes, content_type: str) -> None:
        request.send_response(200)
        request.send_header("Content-Type", content_type)
        request.send_header("Content-Length", str(len(body)))
        request.end_headers()
        request.wfile.write(body)
