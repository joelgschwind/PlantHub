"""Care rules. Pure functions only: no database, no network, so they are easy to test."""
import calendar
from dataclasses import dataclass
from datetime import date, timedelta

LEARN_LONGER = 1.10   # answer "noch feucht"
LEARN_SHORTER = 0.85  # answer "zu trocken"
REPOT_FEED_PAUSE = 42
NEW_FEED_PAUSE = 28
RAIN_MM = 5.0
HEAT_C = 30.0

WINDOW_LIGHT = {"S": 5, "W": 4, "O": 4, "N": 3, "-": 1}
LIGHT_LABELS = {1: "dunkel", 2: "halbschattig", 3: "mässig hell", 4: "hell", 5: "volle Sonne"}


def winter_weight(day: date) -> float:
    """0 = summer (Apr-Sep), 1 = winter (Nov-Feb), linear blend in March and October."""
    if day.month in (11, 12, 1, 2):
        return 1.0
    days = calendar.monthrange(day.year, day.month)[1]
    if day.month == 3:
        return 1 - (day.day - 1) / days
    if day.month == 10:
        return day.day / days
    return 0.0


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
    if light is not None and light <= 2:
        f *= 1.3
    elif light == 5 or heater:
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


def estimate_light(window: str, distance_cm, curtain=False, outdoor=False, covered=False) -> int:
    if outdoor:
        return max(1, WINDOW_LIGHT.get(window, 4) - (1 if covered else 0)) if window != "-" else 3
    light = WINDOW_LIGHT.get(window, 1)
    d = distance_cm or 0
    light -= 0 if d <= 50 else 1 if d <= 120 else 2 if d <= 220 else 3
    if curtain:
        light -= 1
    return max(1, light)


def spot_problems(light, light_min, light_max, place_min_temp, plant_min_temp) -> list[str]:
    out = []
    if light and light_min and light < light_min:
        out.append(f"Zu dunkel: Platz ist {LIGHT_LABELS[light]}, "
                   f"gewünscht ist mindestens {LIGHT_LABELS[light_min]}.")
    if light and light_max and light > light_max:
        out.append(f"Zu sonnig: Platz hat {LIGHT_LABELS[light]}, "
                   f"höchstens {LIGHT_LABELS[light_max]} ist gut.")
    if place_min_temp is not None and plant_min_temp is not None and place_min_temp < plant_min_temp:
        out.append(f"Im Winter zu kalt: Platz fällt auf {place_min_temp:g} °C, "
                   f"die Pflanze verträgt {plant_min_temp:g} °C.")
    return out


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
