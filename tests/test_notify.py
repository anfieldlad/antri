from __future__ import annotations

import http.server
import threading
from collections.abc import Iterator
from typing import ClassVar

import pytest

from antri.notify import MultiNotifier, NtfyNotifier


class _Recorder(http.server.BaseHTTPRequestHandler):
    received: ClassVar[list[tuple[str, dict[str, str], bytes]]] = []

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.received.append((self.path, dict(self.headers), body))
        self.send_response(200)
        self.end_headers()

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def ntfy_server() -> Iterator[str]:
    _Recorder.received = []
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Recorder)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def test_ntfy_sends_title_priority_and_body(ntfy_server: str) -> None:
    NtfyNotifier("my topic", server=ntfy_server).alert("It's your turn", "Go now")

    [(path, headers, body)] = _Recorder.received
    assert path == "/my%20topic"
    assert headers["Title"] == "It's your turn"
    assert headers["Priority"] == "urgent"
    assert body == b"Go now"


def test_ntfy_failure_is_logged_not_raised(caplog: pytest.LogCaptureFixture) -> None:
    NtfyNotifier("t", server="http://127.0.0.1:9", timeout=1).info("x", "y")
    assert "Could not send ntfy notification" in caplog.text


class _Spy:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str]] = []

    def info(self, title: str, message: str) -> None:
        self.calls.append(("info", title, message))

    def alert(self, title: str, message: str) -> None:
        self.calls.append(("alert", title, message))


def test_multi_notifier_fans_out() -> None:
    first, second = _Spy(), _Spy()
    multi = MultiNotifier([first, second])
    multi.info("a", "b")
    multi.alert("c", "d")
    assert first.calls == second.calls == [("info", "a", "b"), ("alert", "c", "d")]
