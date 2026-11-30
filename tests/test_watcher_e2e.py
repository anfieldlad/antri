from __future__ import annotations

import dataclasses
from collections.abc import Iterator
from typing import Any

import pytest
from playwright.sync_api import Browser, Page, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from antri import watcher
from antri.config import WatchOptions
from antri.watcher import Outcome, Watcher

from .fake_site import FakeTicketSite

pytestmark = pytest.mark.e2e


class RecordingNotifier:
    def __init__(self) -> None:
        self.events: list[tuple[str, str]] = []

    def info(self, title: str, message: str) -> None:
        self.events.append(("info", title))

    def alert(self, title: str, message: str) -> None:
        self.events.append(("alert", title))


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True)
        except PlaywrightError as exc:
            pytest.skip(f"Chromium is not installed ({exc.message.splitlines()[0]})")
        yield browser
        browser.close()


@pytest.fixture
def page(browser: Browser) -> Iterator[Page]:
    context = browser.new_context()
    yield context.new_page()
    context.close()


@pytest.fixture(autouse=True)
def fast_join_click(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(watcher, "AFTER_JOIN_CLICK_SECONDS", 0.3)


def run_against(
    site: FakeTicketSite, page: Page, **overrides: Any
) -> tuple[Outcome, list[tuple[str, str]]]:
    site.start()
    try:
        options = WatchOptions(url=site.url, poll_interval=0.3, queue_poll_interval=0.2)
        options = dataclasses.replace(options, **overrides)
        notifier = RecordingNotifier()
        outcome = Watcher(page, options, notifier, random_fraction=lambda: 0.0).run()
        return outcome, notifier.events
    finally:
        site.stop()


def test_waits_for_redirect_to_queue_then_alerts_on_turn(page: Page) -> None:
    outcome, events = run_against(FakeTicketSite(), page)

    assert outcome is Outcome.TURN_REACHED
    assert events[0] == ("info", "Joined the queue")
    assert events[-1] == ("alert", "It's your turn")
    assert page.url.endswith("/form")


def test_clicks_join_button_once(page: Page) -> None:
    outcome, events = run_against(FakeTicketSite(join_button=True), page, join_text="Register now")

    assert outcome is Outcome.TURN_REACHED
    assert events[-1] == ("alert", "It's your turn")


def test_site_without_queue_alerts_when_ready_text_appears(page: Page) -> None:
    outcome, events = run_against(FakeTicketSite(has_queue=False), page)

    assert outcome is Outcome.SALE_OPEN
    assert events == [("alert", "Sale is open")]
    assert page.url.endswith("/event")
