"""Where the household lives. Decides seasons, sunlight, time zone and weather."""
import os
from dataclasses import dataclass
from datetime import date
from zoneinfo import ZoneInfo

from . import sun


@dataclass(frozen=True)
class Location:
    name: str = ""
    lat: float = 47.4  # used until a location is chosen
    lon: float = 8.5
    tz: str = ""
    country: str = ""

    @property
    def zone(self):
        try:
            return ZoneInfo(self.tz or os.environ.get("TZ") or "Europe/Zurich")
        except (KeyError, ValueError):
            return ZoneInfo("UTC")

    @property
    def tropical(self):
        """No season is dark enough to count as winter."""
        return max(sun.winter_weight(self.lat, date(2027, m, 21)) for m in (6, 12)) < 0.5

    def northern_month(self, month: int) -> int:
        """The month that has the same season in the northern hemisphere."""
        return month if self.lat >= 0 else (month + 5) % 12 + 1


current = Location()


def load(town: dict | None):
    """Called at start and whenever the location changes."""
    global current
    if not town:
        current = Location()
        return
    country = town.get("country") or ""
    if not country and ", " in town["name"]:  # saved by an older version as "Basel, Basel-Stadt, CH"
        last = town["name"].rsplit(", ", 1)[1]
        country = last if len(last) == 2 and last.isupper() else ""
    current = Location(town["name"], town["lat"], town["lon"], town.get("tz") or "", country)
