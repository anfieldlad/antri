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


def parse_clock(value: str) -> dt.time:
    """Parse ``HH:MM`` (24-hour clock)."""
    try:
        return dt.datetime.strptime(value.strip(), "%H:%M").time()
    except ValueError:
        raise ValueError(f"expected HH:MM in 24-hour time, got {value!r}") from None


def start_datetime(clock: dt.time, now: dt.datetime) -> dt.datetime:
    """Today's date at ``clock``. A time that has already passed is returned as is."""
    return now.replace(hour=clock.hour, minute=clock.minute, second=0, microsecond=0)
