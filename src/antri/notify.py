"""Ways to tell the user something happened."""

from __future__ import annotations

import logging
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from collections.abc import Sequence
from typing import Protocol

log = logging.getLogger(__name__)


class Notifier(Protocol):
    def info(self, title: str, message: str) -> None:
        """Something worth knowing, but no action needed."""

    def alert(self, title: str, message: str) -> None:
        """The user needs to act now."""


class ConsoleNotifier:
    def info(self, title: str, message: str) -> None:
        log.info("%s: %s", title, message)

    def alert(self, title: str, message: str) -> None:
        log.warning("%s: %s", title.upper(), message)


class DesktopNotifier:
    """System notification plus sound. Full support on macOS, best effort on Linux."""

    def __init__(self, alert_repeats: int = 4, repeat_delay: float = 1.5) -> None:
        self._alert_repeats = alert_repeats
        self._repeat_delay = repeat_delay

    def info(self, title: str, message: str) -> None:
        self._show(title, message)
        self._chime()

    def alert(self, title: str, message: str) -> None:
        self._show(title, message)
        self._say(title)
        for i in range(self._alert_repeats):
            if i:
                time.sleep(self._repeat_delay)
            self._chime()

    def _show(self, title: str, message: str) -> None:
        if sys.platform == "darwin":
            body, heading = _applescript_str(message), _applescript_str(title)
            _spawn("osascript", "-e", f"display notification {body} with title {heading}")
        else:
            _spawn("notify-send", "--urgency=critical", title, message)

    def _chime(self) -> None:
        if sys.platform == "darwin":
            _spawn("afplay", "/System/Library/Sounds/Glass.aiff")
        else:
            sys.stdout.write("\a")
            sys.stdout.flush()

    def _say(self, text: str) -> None:
        if sys.platform == "darwin":
            _spawn("say", text)


class NtfyNotifier:
    """Push to a phone through https://ntfy.sh (or a self-hosted ntfy server).

    ntfy topics are public: anyone who knows the name can read the messages, so use
    a long random topic name.
    """

    def __init__(self, topic: str, server: str = "https://ntfy.sh", timeout: float = 10.0) -> None:
        self._url = f"{server.rstrip('/')}/{urllib.parse.quote(topic, safe='')}"
        self._timeout = timeout

    def info(self, title: str, message: str) -> None:
        self._send(title, message, priority="default")

    def alert(self, title: str, message: str) -> None:
        self._send(title, message, priority="urgent")

    def _send(self, title: str, message: str, priority: str) -> None:
        request = urllib.request.Request(
            self._url,
            data=message.encode(),
            headers={"Title": title.encode("ascii", "replace").decode(), "Priority": priority},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                response.read()
        except OSError as exc:
            # A failed push must never stop the watcher.
            log.warning("Could not send ntfy notification: %s", exc)


class MultiNotifier:
    def __init__(self, notifiers: Sequence[Notifier]) -> None:
        self._notifiers = tuple(notifiers)

    def info(self, title: str, message: str) -> None:
        for notifier in self._notifiers:
            notifier.info(title, message)

    def alert(self, title: str, message: str) -> None:
        for notifier in self._notifiers:
            notifier.alert(title, message)


def _applescript_str(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _spawn(program: str, *args: str) -> None:
    """Start a helper program without waiting for it. Missing programs are ignored."""
    path = shutil.which(program)
    if path is None:
        return
    subprocess.Popen(
        [path, *args],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
