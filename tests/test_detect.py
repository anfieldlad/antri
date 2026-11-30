from __future__ import annotations

import pytest

from antri.detect import PageKind, PageSnapshot, classify, parse_eta, parse_position

# Text captured from a real waiting room (registrasi.run.id, BFI Run 2027).
QUEUE_FULL = """Pastikan tidak menutup browser supaya tidak kehilangan antrian.
Cut-off time BFI Run 2027:
HM, 3 jam
Antrian sudah penuh
Silakan menunggu. Anda akan dimasukkan ke antrian jika spot tersedia."""

QUEUE_WITH_ETA = """Slot HM, masih tersedia
Slot 5K SOLD OUT
POSISI ANDA
5397
Approximately 55 minutes
ETA: 2:49 PM
Pastikan browser tetap terbuka."""

QUEUE_WITHOUT_ETA = """POSISI ANDA
17083
More than an hour
ETA:
Pastikan browser tetap terbuka."""


def snap(
    text: str, url: str = "https://tickets.example.com/", frames: tuple[str, ...] = ()
) -> PageSnapshot:
    return PageSnapshot(url=url, text=text, frame_urls=frames)


class TestParsePosition:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            (QUEUE_WITH_ETA, 5397),
            ("Your position in line: 12", 12),
            ("Posisi anda: 17.506", 17506),
            ("Your position is 1,204", 1204),
            ("There are 431 people ahead of you", None),
            ("People ahead of you: 431", 431),
            ("No numbers here", None),
        ],
    )
    def test_parses(self, text: str, expected: int | None) -> None:
        assert parse_position(text) == expected


class TestParseEta:
    def test_value_on_same_line(self) -> None:
        assert parse_eta(QUEUE_WITH_ETA) == "2:49 PM"

    def test_empty_label_is_none(self) -> None:
        assert parse_eta(QUEUE_WITHOUT_ETA) is None

    def test_ignores_words_containing_eta(self) -> None:
        assert parse_eta("See the beta details below") is None


class TestClassify:
    def test_full_queue_page_is_queue(self) -> None:
        state = classify(snap(QUEUE_FULL))
        assert state.kind is PageKind.QUEUE
        assert state.position is None

    def test_queue_with_position_and_eta(self) -> None:
        state = classify(snap(QUEUE_WITH_ETA))
        assert state.kind is PageKind.QUEUE
        assert state.position == 5397
        assert state.eta == "2:49 PM"

    def test_landing_page_that_mentions_the_queue_is_not_a_queue(self) -> None:
        text = "BFI Run 2027. Registration opens at 11:00. Info antrian akan diumumkan."
        assert classify(snap(text)).kind is PageKind.OTHER

    def test_queue_host_without_known_text(self) -> None:
        state = classify(snap("Please wait", url="https://shop.queue-it.net/?c=x"))
        assert state.kind is PageKind.QUEUE

    def test_ready_phrase(self) -> None:
        state = classify(snap("Tickets are live. Buy tickets"))
        assert state.kind is PageKind.READY
        assert state.matched_phrase == "buy tickets"

    def test_custom_ready_phrases_replace_defaults(self) -> None:
        page = snap("Buy tickets")
        assert classify(page, ready_phrases=("Checkout",)).kind is PageKind.OTHER
        assert classify(snap("Go to Checkout"), ready_phrases=("Checkout",)).kind is PageKind.READY

    def test_captcha_frame_is_a_challenge(self) -> None:
        page = snap(QUEUE_WITH_ETA, frames=("https://www.google.com/recaptcha/api2/anchor?k=1",))
        assert classify(page).kind is PageKind.CHALLENGE

    def test_challenge_text_beats_ready_phrase(self) -> None:
        page = snap("Verify you are human before you buy tickets")
        assert classify(page).kind is PageKind.CHALLENGE
