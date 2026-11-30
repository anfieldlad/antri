"""Turn a stream of queue positions into occasional "the queue is moving" updates."""

from __future__ import annotations

from collections.abc import Iterable

DEFAULT_THRESHOLDS: tuple[int, ...] = (10_000, 5_000, 2_000, 1_000, 500, 200, 100, 50, 10)


class MilestoneTracker:
    """Report each threshold once, the first time the position drops to or below it.

    Thresholds already passed by the first position seen are skipped silently, so
    joining the queue at position 300 does not fire five notifications at once.
    """

    def __init__(self, thresholds: Iterable[int] = DEFAULT_THRESHOLDS) -> None:
        self._pending = sorted(set(thresholds), reverse=True)
        self._seen_first = False

    def update(self, position: int) -> int | None:
        """Return the lowest threshold crossed by this update, if any."""
        crossed = None
        while self._pending and position <= self._pending[0]:
            crossed = self._pending.pop(0)

        if not self._seen_first:
            self._seen_first = True
            return None
        return crossed
