import os
from datetime import date, datetime
from zoneinfo import ZoneInfo

ZONE = ZoneInfo(os.environ.get("TZ") or "Europe/Zurich")


def now() -> datetime:
    return datetime.now(ZONE)


def today() -> date:
    return now().date()


def parse(text) -> date | None:
    try:
        return date.fromisoformat(text) if text else None
    except ValueError:
        return None
