from __future__ import annotations

from antri.milestones import MilestoneTracker


def test_first_position_never_reports() -> None:
    tracker = MilestoneTracker((1000, 500, 100))
    assert tracker.update(300) is None


def test_reports_each_threshold_once() -> None:
    tracker = MilestoneTracker((1000, 500, 100))
    assert tracker.update(1200) is None
    assert tracker.update(990) == 1000
    assert tracker.update(950) is None
    assert tracker.update(499) == 500


def test_big_jump_reports_lowest_threshold_crossed() -> None:
    tracker = MilestoneTracker((1000, 500, 100))
    tracker.update(1200)
    assert tracker.update(90) == 100
    assert tracker.update(10) is None


def test_thresholds_order_and_duplicates_do_not_matter() -> None:
    tracker = MilestoneTracker((100, 1000, 100, 500))
    tracker.update(2000)
    assert tracker.update(700) == 1000
    assert tracker.update(400) == 500
