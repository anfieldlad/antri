"""Take a page from "sale not open yet" to "it's your turn".

Phase 1, waiting for the opening: reload the event page every ``poll_interval``
seconds (plus jitter) until it turns into a waiting room or shows a ready phrase.

Phase 2, in the queue: never reload, since that can cost the place in line. Only
read the page, report progress, and raise the alarm once it stops looking like a
waiting room.
"""

from __future__ import annotations

import logging
import random
from collections.abc import Callable
from enum import Enum

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page

from antri.config import WatchOptions
from antri.detect import PageKind, PageSnapshot, PageState, classify
from antri.milestones import MilestoneTracker
from antri.notify import Notifier

log = logging.getLogger(__name__)

# Pages flicker while navigating. Require this many non-queue reads in a row before
# deciding we have left the waiting room.
LEFT_QUEUE_CONFIRMATIONS = 2
CHALLENGE_RECHECK_SECONDS = 3.0
AFTER_JOIN_CLICK_SECONDS = 5.0
JITTER_FRACTION = 0.3


class Outcome(Enum):
    TURN_REACHED = "turn_reached"
    """We were in a waiting room and have now left it."""
    SALE_OPEN = "sale_open"
    """There was no waiting room; a ready phrase appeared on the page."""


class Watcher:
    def __init__(
        self,
        page: Page,
        options: WatchOptions,
        notifier: Notifier,
        *,
        random_fraction: Callable[[], float] = random.random,
    ) -> None:
        self._page = page
        self._options = options
        self._notifier = notifier
        self._random_fraction = random_fraction

    def run(self) -> Outcome:
        self._goto(self._options.url)
        state = self._wait_for_opening()

        if state.kind is PageKind.READY:
            self._notifier.alert(
                "Sale is open",
                f"Found {state.matched_phrase!r} on the page. Continue in the browser.",
            )
            self._page.bring_to_front()
            return Outcome.SALE_OPEN

        self._notifier.info("Joined the queue", f"Position {_format_position(state.position)}")
        self._wait_in_queue(state)
        self._notifier.alert("It's your turn", f"Left the waiting room: {self._page.url}")
        self._page.bring_to_front()
        return Outcome.TURN_REACHED

    def _wait_for_opening(self) -> PageState:
        join_text = self._options.join_text
        clicked_join = False
        while True:
            state = self._read()
            if state.kind is PageKind.QUEUE:
                return state

            if join_text is not None:
                # With a join button configured, a ready phrase alone is not the
                # finish line: we still want to get into the queue.
                if not clicked_join and self._click_once(join_text):
                    clicked_join = True
                    continue
            elif state.kind is PageKind.READY:
                return state

            delay = self._options.poll_interval * (1 + JITTER_FRACTION * self._random_fraction())
            log.info("Not open yet. Checking again in %.0f s.", delay)
            self._sleep(delay)
            self._reload()

    def _wait_in_queue(self, first: PageState) -> None:
        log.info("In the queue. The page will not be reloaded from now on.")
        tracker = MilestoneTracker()
        if first.position is not None:
            tracker.update(first.position)
        last_position = first.position
        misses = 0

        while misses < LEFT_QUEUE_CONFIRMATIONS:
            self._sleep(self._options.queue_poll_interval)
            state = self._read()
            if state.kind is not PageKind.QUEUE:
                misses += 1
                continue
            misses = 0

            if state.position != last_position:
                eta = f" (ETA {state.eta})" if state.eta else ""
                log.info("Position %s%s", _format_position(state.position), eta)
                last_position = state.position

            if state.position is not None:
                crossed = tracker.update(state.position)
                if crossed is not None:
                    self._notifier.info(
                        "Queue is moving", f"Position {state.position:,}, below {crossed:,}"
                    )

    def _read(self) -> PageState:
        """Classify the current page, pausing while a CAPTCHA or similar is shown."""
        state = self._classify()
        if state.kind is not PageKind.CHALLENGE:
            return state

        self._notifier.alert("Human check", "Solve the challenge in the browser window.")
        self._page.bring_to_front()
        while state.kind is PageKind.CHALLENGE:
            self._sleep(CHALLENGE_RECHECK_SECONDS)
            state = self._classify()
        log.info("Challenge solved, carrying on.")
        return state

    def _classify(self) -> PageState:
        try:
            text = self._page.inner_text("body", timeout=5_000)
        except PlaywrightError:
            text = ""
        frames = tuple(f.url for f in self._page.frames if f is not self._page.main_frame)
        snapshot = PageSnapshot(url=self._page.url, text=text, frame_urls=frames)
        return classify(snapshot, self._options.ready_phrases)

    def _click_once(self, text: str) -> bool:
        button = self._page.get_by_text(text, exact=False).first
        try:
            if not button.is_visible():
                return False
            log.info("Clicking %r to join the queue.", text)
            button.click(timeout=5_000)
        except PlaywrightError:
            return False
        self._sleep(AFTER_JOIN_CLICK_SECONDS)
        return True

    def _goto(self, url: str) -> None:
        log.info("Opening %s", url)
        try:
            self._page.goto(url, wait_until="domcontentloaded", timeout=60_000)
        except PlaywrightError as exc:
            log.warning("First load failed (%s). Will keep trying.", type(exc).__name__)

    def _reload(self) -> None:
        try:
            self._page.reload(wait_until="domcontentloaded", timeout=30_000)
        except PlaywrightError as exc:
            log.warning("Reload failed (%s). Will try again.", type(exc).__name__)

    def _sleep(self, seconds: float) -> None:
        # Unlike time.sleep, this keeps Playwright's event loop running.
        self._page.wait_for_timeout(seconds * 1_000)


def _format_position(position: int | None) -> str:
    return f"{position:,}" if position is not None else "unknown"
