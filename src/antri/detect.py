"""Decide what kind of page the browser is showing.

Everything in this module works on a :class:`PageSnapshot` (URL, visible text and
child-frame URLs), so it can be tested without a browser.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum
from urllib.parse import urlparse

# Phrases that in practice only appear on waiting-room pages. A bare "queue" or
# "antrian" is not enough: event landing pages mention the queue before it opens.
QUEUE_PHRASES: tuple[str, ...] = (
    "your position",
    "you are now in line",
    "you are in the queue",
    "people ahead of you",
    "estimated wait",
    "waiting room",
    "posisi anda",
    "posisi kamu",
    "nomor antrian",
    "ruang tunggu",
    "antrian sudah penuh",
    "dimasukkan ke antrian",
    "sedang dalam antrian",
)
QUEUE_HOST_HINTS: tuple[str, ...] = ("queue-it", "queue.", "waitingroom", "waiting-room")

CHALLENGE_PHRASES: tuple[str, ...] = (
    "verify you are human",
    "i'm not a robot",
    "complete the captcha",
    "saya bukan robot",
    "verifikasi bahwa anda manusia",
)
CHALLENGE_FRAME_HINTS: tuple[str, ...] = (
    "recaptcha",
    "hcaptcha",
    "challenges.cloudflare.com",
    "turnstile",
    "captcha",
)

DEFAULT_READY_PHRASES: tuple[str, ...] = (
    "register now",
    "buy tickets",
    "buy ticket",
    "get tickets",
    "daftar sekarang",
    "beli tiket",
)

_POSITION_RE = re.compile(
    r"(?:your position|position in line|people ahead of you|posisi anda|posisi kamu|nomor antrian)"
    r"\D{0,40}?(\d{1,3}(?:[.,]\d{3})+|\d+)",
    re.IGNORECASE,
)
# The value must start on the same line as the label; "ETA:" followed by a newline
# means the site has no estimate yet.
_ETA_RE = re.compile(r"\b(?:eta|estimasi|perkiraan)\b[ \t]*:?[ \t]*([^\s:][^\n]{0,39})", re.I)


class PageKind(Enum):
    CHALLENGE = "challenge"
    QUEUE = "queue"
    READY = "ready"
    OTHER = "other"


@dataclass(frozen=True)
class PageSnapshot:
    url: str
    text: str
    frame_urls: tuple[str, ...] = ()


@dataclass(frozen=True)
class PageState:
    kind: PageKind
    position: int | None = None
    eta: str | None = None
    matched_phrase: str | None = None


def parse_position(text: str) -> int | None:
    match = _POSITION_RE.search(text)
    if match is None:
        return None
    return int(re.sub(r"[.,]", "", match.group(1)))


def parse_eta(text: str) -> str | None:
    match = _ETA_RE.search(text)
    return match.group(1).strip() if match else None


def classify(
    snapshot: PageSnapshot, ready_phrases: Iterable[str] = DEFAULT_READY_PHRASES
) -> PageState:
    """Classify a page. Precedence: challenge, then queue, then ready, then other."""
    text = snapshot.text.lower()

    if _is_challenge(snapshot, text):
        return PageState(PageKind.CHALLENGE)

    position = parse_position(snapshot.text)
    if position is not None or _looks_like_queue(snapshot.url, text):
        return PageState(PageKind.QUEUE, position=position, eta=parse_eta(snapshot.text))

    for phrase in ready_phrases:
        if phrase.lower() in text:
            return PageState(PageKind.READY, matched_phrase=phrase)

    return PageState(PageKind.OTHER)


def _is_challenge(snapshot: PageSnapshot, lowered_text: str) -> bool:
    if any(phrase in lowered_text for phrase in CHALLENGE_PHRASES):
        return True
    return any(
        hint in frame_url.lower()
        for frame_url in snapshot.frame_urls
        for hint in CHALLENGE_FRAME_HINTS
    )


def _looks_like_queue(url: str, lowered_text: str) -> bool:
    host = urlparse(url).netloc.lower()
    if any(hint in host for hint in QUEUE_HOST_HINTS):
        return True
    return any(phrase in lowered_text for phrase in QUEUE_PHRASES)
