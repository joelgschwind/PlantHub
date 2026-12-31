"""Sun position, day length and light per month for any place on earth. No network, no dependencies.

The light of a place is estimated as a daily light sum (mol per m² and day). Clouds are included as a
rough average; bright walls and reflections are not. Months set by hand always win.
"""
from datetime import date
from functools import lru_cache
from math import acos, asin, atan2, cos, degrees, exp, pi, radians, sin, tan

DIRECTIONS = {"N": 0, "NO": 45, "O": 90, "SO": 135, "S": 180, "SW": 225, "W": 270, "NW": 315}
WINTER_DAY, SUMMER_DAY = 10.25, 12.0  # hours of daylight: full winter below, full summer above

GLASS = 0.7
SKY_SHARE = 0.55       # part of the light that comes from the whole sky instead of straight from the sun
PLANT_TOP = 0.8  # metres
# Upper edge, half the width, and the distance in metres at which the light of the sky has halved.
ORDINARY, LARGE = (2.2, 1.0, 1.0), (2.4, 2.5, 2.0)
MARGIN = 0.15          # the estimate is not more exact than this
# Levels as on plant labels: 1 schattig, 2 halbschattig, 3 hell, 4 sonnig. Outside, "halbschattig" means about
# three to six hours of sun and "sonnig" more; "hell" is a word for rooms only.
INDOOR_LEVELS = (0.7, 4.2, 9.0)
OUTDOOR_LEVELS = (10.5, 19.0)


def _declination(n: int) -> float:
    g = 2 * pi / 365 * (n - 1)
    return (0.006918 - 0.399912 * cos(g) + 0.070257 * sin(g) - 0.006758 * cos(2 * g)
            + 0.000907 * sin(2 * g) - 0.002697 * cos(3 * g) + 0.00148 * sin(3 * g))


def _half_day(lat: float, n: int, height=0.0) -> float:
    d, f = _declination(n), radians(max(-89.9, min(89.9, lat)))
    return acos(max(-1.0, min(1.0, (sin(radians(height)) - sin(f) * sin(d)) / (cos(f) * cos(d)))))


def day_length(lat: float, day: date) -> float:
    """Hours between sunrise and sunset, including refraction."""
    return 24 / pi * _half_day(lat, day.timetuple().tm_yday, -0.833)


def winter_weight(lat: float, day: date) -> float:
    """0 = summer, 1 = winter. Near the equator it is always summer."""
    return min(1.0, max(0.0, (SUMMER_DAY - day_length(lat, day)) / (SUMMER_DAY - WINTER_DAY)))


def position(lat: float, n: int, hour: float) -> tuple[float, float]:
    """Height above the horizon and compass direction in degrees, for solar time."""
    f, d, h = radians(lat), _declination(n), radians(15 * (hour - 12))
    height = asin(sin(f) * sin(d) + cos(f) * cos(d) * cos(h))
    compass = atan2(-cos(d) * sin(h), cos(f) * sin(d) - sin(f) * cos(d) * cos(h))
    return degrees(height), degrees(compass) % 360


def _open_sky(lat: float, n: int) -> float:
    """Average daily light outside (mol per m²), clouds included."""
    f, d, w = radians(lat), _declination(n), _half_day(lat, n)
    top = 37.6 * (1 + 0.033 * cos(2 * pi * n / 365)) * (w * sin(f) * sin(d) + cos(f) * cos(d) * sin(w))
    return max(0.0, top) * 0.45 * 2.04


@lru_cache(maxsize=2000)
def _month(lat, n, window, distance, curtain, outdoor, covered, large):
    """Light sum and hours of possible direct sun for one day."""
    top, half_width, reach = LARGE if large else ORDINARY
    roof = 50 if covered else 90  # a balcony above keeps out the high sun
    facing = DIRECTIONS.get(window)
    total = _open_sky(lat, n)
    direct_all, direct, floor, sun = 0.0, 0.0, 0.0, 0.0
    step = 1 / 12  # hours; coarser steps make the months uneven
    for k in range(int(24 / step)):
        height, compass = position(lat, n, k * step)
        if height <= 3:
            continue
        s = sin(radians(height))
        strength = exp(-0.25 / s)  # weaker near the horizon
        direct_all += strength * s
        if height < 5 or (facing is not None and height > roof):
            continue
        if facing is None:
            if outdoor:
                sun += step
                direct += strength * s
            continue
        side = radians((compass - facing + 180) % 360 - 180)
        if cos(side) < 0.17:  # beyond about 80 degrees the sun only grazes the wall
            continue
        hit = strength * max(s, 0.8 * cos(radians(height)) * cos(side))
        floor += hit  # comes through the window and brightens the room, even if it misses the plant
        if not outdoor and (top - PLANT_TOP) / tan(radians(height)) * cos(side) < distance / 100:
            continue
        # The patch of sun is only as wide as the window and wanders past a plant further inside.
        if not outdoor and distance / 100 * abs(tan(side)) > half_width:
            continue
        sun += step
        # Leaves face partly up and partly towards the window.
        direct += hit
    scale = total * (1 - SKY_SHARE) / direct_all if direct_all else 0.0
    beam, bounce = direct * scale, floor * scale
    diffuse = total * SKY_SHARE * (0.75 if covered else 1.0) * (1.0 if facing is None else 0.5)
    if outdoor:
        return beam + diffuse, sun
    if facing is None:
        return 0.0, 0.0
    light = GLASS * (0.5 if curtain else 1.0) * (0.7 * beam + (0.5 * diffuse + 0.25 * bounce) / (1 + (distance / 100 / reach) ** 2))
    return light, 0.0 if curtain else sun


def light_level(amount: float, outdoor: bool) -> int:
    if outdoor:
        return (1, 2, 4)[sum(amount >= limit for limit in OUTDOOR_LEVELS)]
    return 1 + sum(amount >= limit for limit in INDOOR_LEVELS)


def profile(lat, window, distance_cm=0, curtain=False, outdoor=False, covered=False, large=False):
    """Twelve months, each with `level` (1-4), `sun` (possible hours per day) and `summer` (is it growing time)."""
    out = []
    for m in range(1, 13):
        day = date(2027, m, 15)
        amount, sun = _month(round(lat, 1), day.timetuple().tm_yday, window, distance_cm or 0, bool(curtain),
                             bool(outdoor), bool(covered), bool(large))
        out.append({"month": m, "level": light_level(amount, outdoor), "sun": round(sun * 2) / 2,
                    "summer": winter_weight(lat, day) < 0.5, "amount": amount})
    # A month just across the border between two levels joins the main level. Otherwise tiny
    # differences would make the months jump up and down.
    main = main_level(out)
    for m in out:
        if main in (light_level(m["amount"] * (1 + MARGIN), outdoor), light_level(m["amount"] * (1 - MARGIN), outdoor)):
            m["level"] = main
    # A single month that differs from both neighbours is an accident of the estimate, not a season.
    for _ in range(3):  # a second round is needed when several months alternate
        levels = [m["level"] for m in out]
        for i, m in enumerate(out):
            m["level"] = sorted((levels[i - 1], levels[i], levels[(i + 1) % 12]))[1]
    return out


def main_level(months) -> int:
    """The level that counts for plants: the middle value of the growing months."""
    levels = sorted(m["level"] for m in months if m["summer"]) or sorted(m["level"] for m in months)
    return levels[len(levels) // 2]
