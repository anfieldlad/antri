"""Command-line entry point: ``antri run``, ``antri login`` and ``antri test-alert``."""

from __future__ import annotations

import argparse
import datetime as dt
import logging
import time
from collections.abc import Sequence
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError

from antri import __version__
from antri.awake import keep_awake
from antri.config import (
    DEFAULT_PROFILE_DIR,
    MIN_POLL_INTERVAL,
    BrowserOptions,
    WatchOptions,
    parse_start,
)
from antri.detect import DEFAULT_READY_PHRASES
from antri.notify import ConsoleNotifier, DesktopNotifier, MultiNotifier, Notifier, NtfyNotifier

log = logging.getLogger("antri")

EXIT_INTERRUPTED = 130


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(message)s", datefmt="%H:%M:%S")

    try:
        if args.command == "run":
            return _run(args)
        if args.command == "login":
            return _login(args)
        return _test_alert(args)
    except KeyboardInterrupt:
        log.info("Stopped.")
        return EXIT_INTERRUPTED


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="antri",
        description="Hold your place in an online ticket waiting room and get alerted "
        "when it is your turn. antri never fills in forms or pays for you.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    browser = argparse.ArgumentParser(add_help=False)
    browser.add_argument(
        "--profile",
        type=Path,
        default=DEFAULT_PROFILE_DIR,
        help="browser profile directory, where logins are kept (default: %(default)s)",
    )
    browser.add_argument(
        "--chrome", action="store_true", help="use the installed Google Chrome instead of Chromium"
    )
    browser.add_argument("--headless", action="store_true", help=argparse.SUPPRESS)

    notify = argparse.ArgumentParser(add_help=False)
    notify.add_argument(
        "--ntfy", metavar="TOPIC", help="also push notifications to this ntfy.sh topic"
    )
    notify.add_argument(
        "--quiet", action="store_true", help="no desktop notifications or sounds, log only"
    )

    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    run = commands.add_parser(
        "run",
        parents=[browser, notify],
        help="wait for the queue to open, join it and alert when it is your turn",
    )
    run.add_argument("url", help="event or ticket page, e.g. https://example.com/tickets")
    run.add_argument(
        "--start",
        type=_start,
        metavar="WHEN",
        help="when to open the page: HH:MM today or 'YYYY-MM-DD HH:MM'; "
        "pick 30-60 min before the announced time",
    )
    run.add_argument(
        "--interval",
        type=_poll_interval,
        default=20.0,
        metavar="SECONDS",
        help=f"reload interval before the queue opens (default: %(default)s, "
        f"min: {MIN_POLL_INTERVAL:g})",
    )
    run.add_argument(
        "--queue-interval",
        type=_positive_float,
        default=15.0,
        metavar="SECONDS",
        help="seconds between position reads once queued (default: %(default)s)",
    )
    run.add_argument(
        "--ready-text",
        action="append",
        metavar="TEXT",
        help="text that means the sale is open on a site without a queue; repeatable",
    )
    run.add_argument(
        "--join-text",
        metavar="TEXT",
        help="text of a button to click once to enter the queue, e.g. 'Register now'",
    )

    login = commands.add_parser(
        "login",
        parents=[browser],
        help="open the antri browser profile to log in and save autofill data ahead of time",
    )
    login.add_argument("url", nargs="?", default="about:blank", help="page to open")

    commands.add_parser("test-alert", parents=[notify], help="fire a test alert and exit")
    return parser


def _run(args: argparse.Namespace) -> int:
    options = WatchOptions(
        url=args.url,
        poll_interval=args.interval,
        queue_poll_interval=args.queue_interval,
        ready_phrases=tuple(args.ready_text) if args.ready_text else DEFAULT_READY_PHRASES,
        join_text=args.join_text,
    )
    notifier = _build_notifier(args)
    if not args.ntfy:
        log.warning("Without --ntfy you only get alerts on this computer.")

    try:
        with keep_awake():
            if args.start is not None:
                notifier.info(
                    "antri is scheduled", f"Opening {args.url} at {args.start:%a %d %b %H:%M}."
                )
                _sleep_until(args.start)
            return _watch(args, options, notifier)
    except Exception as exc:
        # Nobody may be watching the terminal, so a crash has to reach the phone too.
        notifier.alert("antri stopped", f"{type(exc).__name__}: {exc}. Check the computer.")
        raise


def _watch(args: argparse.Namespace, options: WatchOptions, notifier: Notifier) -> int:
    # Imported lazily so `antri --help` and `antri test-alert` stay fast.
    from antri.browser import open_page, wait_until_closed
    from antri.watcher import Watcher

    with open_page(_browser_options(args)) as page:
        notifier.info("antri started", f"Watching {options.url}")
        try:
            Watcher(page, options, notifier).run()
        except PlaywrightError as exc:
            if "closed" not in str(exc).lower():
                raise
            notifier.alert("antri stopped", "The browser was closed before your turn came.")
            return 1

        log.info("Done. Fill in the form and pay in the browser yourself.")
        if not args.headless:
            log.info("The browser stays open until you close it.")
            wait_until_closed(page)
    return 0


def _login(args: argparse.Namespace) -> int:
    from antri.browser import open_page, wait_until_closed

    with open_page(_browser_options(args)) as page:
        page.goto(args.url)
        log.info("Log in and save your details, then close the browser window.")
        wait_until_closed(page)
    return 0


def _test_alert(args: argparse.Namespace) -> int:
    _build_notifier(args, alert_repeats=2).alert(
        "antri test", "If you can see or hear this, alerts work."
    )
    return 0


def _build_notifier(args: argparse.Namespace, alert_repeats: int = 4) -> Notifier:
    notifiers: list[Notifier] = [ConsoleNotifier()]
    if not args.quiet:
        notifiers.append(DesktopNotifier(alert_repeats=alert_repeats))
    if args.ntfy:
        notifiers.append(NtfyNotifier(args.ntfy))
    return MultiNotifier(notifiers)


def _browser_options(args: argparse.Namespace) -> BrowserOptions:
    return BrowserOptions(profile_dir=args.profile, use_chrome=args.chrome, headless=args.headless)


def _sleep_until(target: dt.datetime) -> None:
    remaining = (target - dt.datetime.now()).total_seconds()
    if remaining <= 0:
        log.info("%s has already passed, starting now.", f"{target:%H:%M}")
        return
    log.info(
        "Waiting until %s to open the page. Press Ctrl+C to cancel.", f"{target:%a %d %b %H:%M}"
    )
    while remaining > 0:
        time.sleep(min(remaining, 60.0))
        remaining = (target - dt.datetime.now()).total_seconds()
        if remaining >= 60:
            log.info("%d min to go", remaining // 60)


def _start(value: str) -> dt.datetime:
    try:
        return parse_start(value, dt.datetime.now())
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None


def _positive_float(value: str) -> float:
    try:
        number = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a number: {value!r}") from None
    if number <= 0:
        raise argparse.ArgumentTypeError("must be greater than 0")
    return number


def _poll_interval(value: str) -> float:
    number = _positive_float(value)
    if number < MIN_POLL_INTERVAL:
        raise argparse.ArgumentTypeError(
            f"must be at least {MIN_POLL_INTERVAL:g} seconds to avoid hammering the site"
        )
    return number
