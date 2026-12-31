"""Care rules. Pure functions only: no database, no network, so they are easy to test."""
from dataclasses import dataclass
from datetime import date, timedelta

from . import sun, where

LEARN_LONGER = 1.10   # answer "noch feucht"
LEARN_SHORTER = 0.85  # answer "zu trocken"
REPOT_FEED_PAUSE = 42
NEW_FEED_PAUSE = 28
RAIN_MM = 5.0
HEAT_C = 30.0

LIGHT_LABELS = {1: "schattig", 2: "halbschattig", 3: "hell", 4: "sonnig"}


def winter_weight(day: date) -> float:
    """0 = summer interval, 1 = winter interval, following the length of the day at home."""
    return sun.winter_weight(where.current.lat, day)


def season(growing=True, short=False) -> str:
    """The growing months at home, or the darker rest. Empty when there is no such season."""
    months = [m for m in range(1, 13) if (winter_weight(date(2027, m, 15)) < 0.5) == growing]
    return month_span(months, short)


def is_dormant(winter, day: date) -> bool:
    """Seasonal plants (no winter interval) are silent in the colder half of the blend."""
    return winter is None and winter_weight(day) >= 0.5


def water_interval(summer: float, winter, day: date) -> int:
    w = 0.0 if winter is None else winter_weight(day)
    return max(1, round(summer * (1 - w) + (winter or 0) * w))


def start_factor(pot_cm=None, material=None, light=None, heater=False) -> float:
    """Adjusts a category's interval to the real pot and spot."""
    f = 1.0
    if pot_cm:
        f *= 0.75 if pot_cm < 12 else 1.3 if pot_cm > 25 else 1.0
    if material == "ton":
        f *= 0.8
    if light is not None and light == 1:
        f *= 1.3
    elif light == 4 or heater:
        f *= 0.8
    return f


def scaled(days, factor):
    return None if days is None else max(1.0, round(days * factor, 1))


@dataclass
class WaterResult:
    summer: float
    winter: float | None
    next_check: date
    at_limit: bool


def answer_check(answer: str, day: date, due: date | None, summer, winter,
                 base_summer, base_winter) -> WaterResult:
    """answer: ok | moist | dry. Only the season that currently dominates is changed."""
    in_winter = winter is not None and winter_weight(day) >= 0.5
    value, base = (winter, base_winter) if in_winter else (summer, base_summer)
    factor = {"ok": 1.0, "moist": LEARN_LONGER, "dry": LEARN_SHORTER}[answer]
    # Testing the soil ahead of time and finding it moist says nothing about the interval.
    if answer == "moist" and due and day < due:
        factor = 1.0
    wanted = value * factor
    low, high = max(1.0, base * 0.5), base * 2
    new = round(min(max(wanted, low), high), 2)
    at_limit = factor != 1.0 and not (low < wanted < high)
    if in_winter:
        winter = new
    else:
        summer = new
    interval = water_interval(summer, winter, day)
    if answer == "moist":
        # Quarter of the interval, at least 2 days, but never longer than the interval itself.
        step = min(max(2, round(interval / 4)), interval)
        nxt = day + timedelta(days=step)
        if due and day < due:
            nxt = max(nxt, due)
    else:
        nxt = day + timedelta(days=interval)
    return WaterResult(summer, winter, nxt, at_limit)


def month_list(text) -> list[int]:
    return [int(m) for m in (text or "").split(",") if m.strip()]


def next_in_months(day: date, months) -> date:
    """First day on or after `day` that lies in an active month."""
    if not months or day.month in months:
        return day
    y, m = day.year, day.month
    for _ in range(12):
        m += 1
        if m > 12:
            y, m = y + 1, 1
        if m in months:
            return date(y, m, 1)
    return day


def next_task_due(done: date, interval: int, months) -> date:
    return next_in_months(done + timedelta(days=max(1, interval)), months)


def feed_pause(day: date, status, repotted_on, acquired_on):
    """Returns (reason, until) while feeding should wait, else None. `until` may be None."""
    if status == "krank":
        return "Pflanze ist als krank markiert", None
    for since, pause, text in ((repotted_on, REPOT_FEED_PAUSE, "frisch umgetopft"),
                               (acquired_on, NEW_FEED_PAUSE, "neu gekauft")):
        if since and timedelta(0) <= day - since < timedelta(days=pause):
            return text, since + timedelta(days=pause)
    return None


MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
          "November", "Dezember"]


def month_span(months, short=False) -> str:
    """[11, 12, 1, 2] -> "November bis Februar", or "Nov–Feb"."""
    months = sorted(set(months))
    if len(months) in (0, 12):
        return "das ganze Jahr" if months else ""
    runs = []
    for m in months:
        if runs and runs[-1][-1] == m - 1:
            runs[-1].append(m)
        else:
            runs.append([m])
    if len(runs) > 1 and runs[0][0] == 1 and runs[-1][-1] == 12:
        runs[0] = runs.pop() + runs[0]
    if short:
        return ", ".join("–".join(dict.fromkeys((MONTHS[r[0] - 1][:3], MONTHS[r[-1] - 1][:3]))) for r in runs)
    return " und ".join(MONTHS[r[0] - 1] + (f" bis {MONTHS[r[-1] - 1]}" if len(r) > 1 else "") for r in runs)


def light_text(months) -> str:
    """"Halbschattig, November bis Januar schattig"."""
    main = sun.main_level(months)
    out = [LIGHT_LABELS[main].capitalize()]
    for level, label in LIGHT_LABELS.items():
        span = [m["month"] for m in months if m["level"] == level]
        if level != main and span:
            out.append(f"{month_span(span)} {label}")
    return ", ".join(out)


def fit(needs: dict, months: list, outdoor=False, place_min_temp=None, heater=False):
    """Compares a plant with a place. Returns (cost, problems); cost 0 means it fits well.

    needs: light_min, light_max, min_temp, cat_key. months: light profile of the place.
    """
    low, high = needs["light_min"] or 1, needs["light_max"] or 4
    if outdoor and low == 3:
        low = 2  # outside there is no "hell", half shade is bright enough
    main, cost, out = sun.main_level(months), 0.0, []
    if main < low:
        cost += low - main
        out.append(f"Zu dunkel: Der Platz ist meist {LIGHT_LABELS[main]}, "
                   f"gewünscht ist mindestens {LIGHT_LABELS[low]}.")
    elif not outdoor:
        # Plants cope with one level less in winter, but not with two.
        dark = [m["month"] for m in months if not m["summer"] and m["level"] < low - 1]
        if dark:
            cost += 0.5
            out.append(f"Zu dunkel von {month_span(dark)}. Eine Pflanzenlampe oder ein hellerer "
                       "Platz hilft.")
    if main > high:
        cost += main - high
        bright = [m["month"] for m in months if m["level"] > high]
        out.append(f"Zu sonnig ({month_span(bright)}): höchstens {LIGHT_LABELS[high]} ist gut. "
                   + ("Halbschatten hilft." if outdoor else "Ein dünner Vorhang oder mehr Abstand hilft."))
    cold = needs["min_temp"]
    if not outdoor and place_min_temp is not None and cold is not None and place_min_temp < cold:
        cost += 2
        out.append(f"Im Winter zu kalt: Der Platz fällt auf {place_min_temp:g} °C, "
                   f"die Pflanze verträgt {cold:g} °C.")
    if heater and needs.get("cat_key") == "feucht":
        cost += 0.5
        out.append("Trockene Heizungsluft: Diese Pflanze mag es feucht.")
    return cost, out


def weather_shift(next_check: date, last_watered, day: date, covered: bool,
                  rain_mm=None, tmax=None):
    """New check date for an outside plant, plus the reason. None when nothing changes."""
    if not covered and rain_mm is not None and rain_mm >= RAIN_MM and next_check <= day:
        return day + timedelta(days=1), f"{rain_mm:.0f} mm Regen"
    if tmax is not None and tmax <= 0 and next_check <= day:
        return day + timedelta(days=1), "Dauerfrost, nicht giessen"
    if tmax is not None and tmax >= HEAT_C and next_check > day and \
            (last_watered is None or last_watered < day) and \
            not (not covered and rain_mm is not None and rain_mm >= RAIN_MM):
        return day, f"Hitze, bis {tmax:.0f} °C"
    return None
