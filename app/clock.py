from datetime import date, datetime

from . import where


def now() -> datetime:
    return datetime.now(where.current.zone)


def today() -> date:
    return now().date()


def parse(text) -> date | None:
    try:
        return date.fromisoformat(text) if text else None
    except ValueError:
        return None
