"""Launching the browser.

antri uses a persistent profile so that logins and autofill entries made with
``antri login`` are still there on the day of the sale.
"""

from __future__ import annotations

import contextlib
from collections.abc import Iterator

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, sync_playwright

from antri.config import BrowserOptions


@contextlib.contextmanager
def open_page(options: BrowserOptions) -> Iterator[Page]:
    profile_dir = options.profile_dir.expanduser()
    profile_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(
            user_data_dir=str(profile_dir),
            channel="chrome" if options.use_chrome else None,
            headless=options.headless,
            no_viewport=True,
            args=["--start-maximized"],
        )
        try:
            yield context.pages[0] if context.pages else context.new_page()
        finally:
            # The user may already have closed the window.
            with contextlib.suppress(PlaywrightError):
                context.close()


def wait_until_closed(page: Page) -> None:
    page.wait_for_event("close", timeout=0)
