"""Settings shared by the CLI, the browser launcher and the watcher."""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path

from antri.detect import DEFAULT_READY_PHRASES

DEFAULT_PROFILE_DIR = Path("~/.antri/profile")

# Reloading a site faster than this looks like abuse and risks a block.
MIN_POLL_INTERVAL = 10.0


@dataclass(frozen=True)
class BrowserOptions:
    profile_dir: Path = DEFAULT_PROFILE_DIR
    use_chrome: bool = False
    headless: bool = False


@dataclass(frozen=True)
class WatchOptions:
    url: str
    poll_interval: float = 20.0
    """Seconds between reloads while waiting for the queue to open."""
    queue_poll_interval: float = 15.0
    """Seconds between reads of the position once in the queue. The page is never reloaded."""
    ready_phrases: tuple[str, ...] = field(default=DEFAULT_READY_PHRASES)
    join_text: str | None = None
    """Text of a button to click once to enter the queue, if the site needs one."""


def parse_start(value: str, now: dt.datetime) -> dt.datetime:
    """Parse ``YYYY-MM-DD HH:MM``, or ``HH:MM`` for today (24-hour clock).

    A time of day that has already passed today is returned as is, so the run
    starts straight away. A full date and time in the past is an error, because it
    is almost certainly a typo.
    """
    text = " ".join(value.split())
    if ":" in text and " " not in text:
        try:
            clock = dt.datetime.strptime(text, "%H:%M").time()
        except ValueError:
            pass
        else:
            return now.replace(hour=clock.hour, minute=clock.minute, second=0, microsecond=0)

    try:
        start = dt.datetime.strptime(text, "%Y-%m-%d %H:%M")
    except ValueError:
        raise ValueError(f"expected HH:MM or YYYY-MM-DD HH:MM, got {value!r}") from None
    if start < now:
        raise ValueError(f"{start:%Y-%m-%d %H:%M} is in the past")
    return start
