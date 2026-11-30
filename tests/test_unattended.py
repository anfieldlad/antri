"""Behaviour that matters when nobody is watching the terminal."""

from __future__ import annotations

import contextlib
import sys
from collections.abc import Iterator
from typing import Any

import pytest

from antri import awake, cli


class SpyNotifier:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str]] = []

    def info(self, title: str, message: str) -> None:
        self.calls.append(("info", title, message))

    def alert(self, title: str, message: str) -> None:
        self.calls.append(("alert", title, message))


def test_crash_is_pushed_as_an_alert(monkeypatch: pytest.MonkeyPatch) -> None:
    spy = SpyNotifier()
    monkeypatch.setattr(cli, "_build_notifier", lambda *_args, **_kwargs: spy)

    @contextlib.contextmanager
    def broken_browser(_options: Any) -> Iterator[None]:
        raise RuntimeError("browser failed to launch")
        yield

    monkeypatch.setattr("antri.browser.open_page", broken_browser)

    with pytest.raises(RuntimeError):
        cli.main(["run", "https://example.com", "--quiet", "--ntfy", "topic"])

    assert spy.calls[-1][:2] == ("alert", "antri stopped")
    assert "browser failed to launch" in spy.calls[-1][2]


def test_keep_awake_runs_caffeinate_on_macos(monkeypatch: pytest.MonkeyPatch) -> None:
    started: list[list[str]] = []

    class FakeProcess:
        terminated = False

        def __init__(self, argv: list[str], **_kwargs: Any) -> None:
            started.append(argv)

        def terminate(self) -> None:
            FakeProcess.terminated = True

    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr("shutil.which", lambda _name: "/usr/bin/caffeinate")
    monkeypatch.setattr("subprocess.Popen", FakeProcess)

    with awake.keep_awake():
        assert started[0][:2] == ["/usr/bin/caffeinate", "-i"]
        assert not FakeProcess.terminated
    assert FakeProcess.terminated


def test_keep_awake_is_a_no_op_elsewhere(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")

    def fail(*_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("should not start a process")

    monkeypatch.setattr("subprocess.Popen", fail)
    with awake.keep_awake():
        pass
