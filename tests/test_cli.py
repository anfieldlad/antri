from __future__ import annotations

import datetime as dt

import pytest

from antri.cli import build_parser
from antri.config import parse_clock, start_datetime


class TestParseClock:
    def test_valid(self) -> None:
        assert parse_clock("10:15") == dt.time(10, 15)
        assert parse_clock(" 9:05 ") == dt.time(9, 5)

    @pytest.mark.parametrize("value", ["25:00", "10", "10:61", "ten"])
    def test_invalid(self, value: str) -> None:
        with pytest.raises(ValueError, match="HH:MM"):
            parse_clock(value)


def test_start_datetime_is_today() -> None:
    now = dt.datetime(2026, 11, 30, 9, 41, 12)
    assert start_datetime(dt.time(10, 15), now) == dt.datetime(2026, 11, 30, 10, 15)


class TestParser:
    def test_run_defaults(self) -> None:
        args = build_parser().parse_args(["run", "https://example.com"])
        assert args.url == "https://example.com"
        assert args.start is None
        assert args.interval == 20.0
        assert args.ready_text is None

    def test_run_options(self) -> None:
        args = build_parser().parse_args(
            [
                "run",
                "https://example.com",
                "--start",
                "10:15",
                "--interval",
                "30",
                "--ready-text",
                "Buy",
                "--ready-text",
                "Daftar",
                "--join-text",
                "Register now",
                "--ntfy",
                "topic",
            ]
        )
        assert args.start == dt.time(10, 15)
        assert args.interval == 30.0
        assert args.ready_text == ["Buy", "Daftar"]
        assert args.join_text == "Register now"
        assert args.ntfy == "topic"

    @pytest.mark.parametrize(
        "argv",
        [
            ["run"],
            ["run", "https://example.com", "--interval", "2"],
            ["run", "https://example.com", "--queue-interval", "0"],
            ["run", "https://example.com", "--start", "noon"],
        ],
    )
    def test_rejects_bad_input(self, argv: list[str], capsys: pytest.CaptureFixture[str]) -> None:
        with pytest.raises(SystemExit) as excinfo:
            build_parser().parse_args(argv)
        assert excinfo.value.code == 2
        assert "error" in capsys.readouterr().err

    def test_command_is_required(self) -> None:
        with pytest.raises(SystemExit):
            build_parser().parse_args([])
