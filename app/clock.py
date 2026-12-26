"""One place for "now", so tests can freeze time. All business dates are IST."""
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


class Clock:
    def __init__(self, fixed: datetime | None = None) -> None:
        self._fixed = fixed

    def now(self) -> datetime:
        return self._fixed or datetime.now(IST)

    def advance(self, minutes: float) -> None:
        self._fixed = self.now() + timedelta(minutes=minutes)
