from __future__ import annotations

import datetime as dt

import pytest

from antri.cli import build_parser
from antri.config import parse_start

NOW = dt.datetime(2026, 11, 30, 9, 41, 12)


class TestParseStart:
    def test_clock_is_today(self) -> None:
        assert parse_start("10:15", NOW) == dt.datetime(2026, 11, 30, 10, 15)
        assert parse_start(" 9:05 ", NOW) == dt.datetime(2026, 11, 30, 9, 5)

    def test_clock_that_has_passed_is_kept(self) -> None:
        assert parse_start("08:00", NOW) == dt.datetime(2026, 11, 30, 8, 0)

    def test_date_and_time(self) -> None:
        assert parse_start("2026-12-07 10:15", NOW) == dt.datetime(2026, 12, 7, 10, 15)
        assert parse_start("2026-12-07   10:15", NOW) == dt.datetime(2026, 12, 7, 10, 15)

    def test_date_in_the_past_is_rejected(self) -> None:
        with pytest.raises(ValueError, match="in the past"):
            parse_start("2026-11-29 10:15", NOW)

    @pytest.mark.parametrize("value", ["25:00", "10", "10:61", "ten", "2026-12-07", "07-12 10:15"])
    def test_invalid(self, value: str) -> None:
        with pytest.raises(ValueError, match="HH:MM"):
            parse_start(value, NOW)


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
                "2099-12-07 10:15",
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
        assert args.start == dt.datetime(2099, 12, 7, 10, 15)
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
            ["run", "https://example.com", "--start", "2020-01-01 10:00"],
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
