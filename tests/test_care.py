from datetime import date, timedelta

import pytest

from app import care, sun, where

JUL, JAN = date(2026, 7, 10), date(2026, 1, 10)


def ask(answer, day=JUL, due=None, summer=7, winter=14, bs=7, bw=14):
    return care.answer_check(answer, day, due or day, summer, winter, bs, bw)


def test_seasons_blend_without_jumps():
    assert care.winter_weight(JUL) == 0 and care.winter_weight(JAN) == 1
    d, last = date(2026, 1, 1), 1.0
    for i in range(1, 365):
        w = care.winter_weight(d + timedelta(days=i))
        assert 0 <= w <= 1 and abs(w - last) < 0.05
        last = w


def test_interval_follows_season():
    assert care.water_interval(7, 14, JUL) == 7
    assert care.water_interval(7, 14, JAN) == 14
    assert 9 <= care.water_interval(7, 14, date(2026, 10, 12)) <= 12


def test_seasonal_plants_sleep_in_winter():
    assert care.is_dormant(None, JAN) and not care.is_dormant(None, JUL)
    assert not care.is_dormant(14, JAN)


def test_documented_monstera_examples():
    assert care.scaled(7, care.start_factor(pot_cm=27)) == 9.1
    r = ask("moist")
    assert r.summer == 7.7 and r.next_check == JUL + timedelta(days=2)


def test_answers():
    assert ask("ok").next_check == JUL + timedelta(days=7)
    dry = ask("dry")
    assert dry.summer == 5.95 and dry.next_check == JUL + timedelta(days=6)


def test_only_current_season_learns():
    assert ask("moist").winter == 14
    r = ask("moist", day=JAN)
    assert r.summer == 7 and r.winter == 15.4


def test_learning_stays_within_half_and_double():
    s = 7
    for _ in range(30):
        r = ask("moist", summer=s)
        s = r.summer
    assert s == 14 and r.at_limit
    for _ in range(30):
        s = ask("dry", summer=s).summer
    assert s == 3.5


def test_early_moist_check_changes_nothing():
    due = JUL + timedelta(days=5)
    r = ask("moist", due=due)
    assert r.summer == 7 and r.next_check == due


def test_daily_plant_is_asked_again_next_day():
    r = care.answer_check("moist", JUL, JUL, 1, None, 1, None)
    assert r.next_check == JUL + timedelta(days=1)


def test_tasks_skip_inactive_months():
    assert care.next_task_due(date(2026, 9, 20), 30, [3, 4, 5, 6, 7, 8, 9]) == date(2027, 3, 1)
    assert care.next_task_due(date(2026, 5, 1), 30, [3, 4, 5, 6]) == date(2026, 5, 31)
    assert care.next_in_months(JUL, []) == JUL


def test_feeding_pauses():
    assert care.feed_pause(JUL, "krank", None, None)
    assert care.feed_pause(JUL, "gesund", JUL - timedelta(days=41), None)
    assert not care.feed_pause(JUL, "gesund", JUL - timedelta(days=42), None)
    assert care.feed_pause(JUL, "gesund", None, JUL - timedelta(days=5))


def test_weather():
    shift = care.weather_shift
    assert shift(JUL, None, JUL, False, 8, 20)[0] == JUL + timedelta(days=1)
    assert shift(JUL, None, JUL, True, 8, 20) is None            # sheltered from rain
    assert shift(JUL + timedelta(days=2), JUL - timedelta(days=1), JUL, True, 0, 33)[0] == JUL
    assert shift(JUL + timedelta(days=2), JUL, JUL, True, 0, 33) is None  # already watered today
    assert shift(JUL + timedelta(days=2), None, JUL, False, 9, 33) is None  # hot, but it rained
    assert shift(JAN, None, JAN, True, 0, -2)[0] == JAN + timedelta(days=1)


BASEL, SYDNEY, SINGAPORE = 47.56, -33.87, 1.35


def level(lat, *a, **k):
    return sun.main_level(sun.profile(lat, *a, **k))


@pytest.mark.parametrize("window,distance,expected", [
    ("S", 20, 4), ("SO", 20, 4), ("SW", 20, 4), ("O", 20, 3), ("W", 20, 3), ("NO", 20, 3), ("N", 20, 2),
    ("S", 200, 2), ("N", 200, 1), ("-", 0, 1)])
def test_light_by_direction(window, distance, expected):
    assert level(BASEL, window, distance) == expected


@pytest.mark.parametrize("window,covered,expected", [
    ("S", 0, 4), ("SO", 0, 4), ("O", 0, 2), ("NW", 0, 2), ("N", 0, 1), ("S", 1, 2), ("-", 0, 4)])
def test_light_outside(window, covered, expected):
    assert level(BASEL, window, outdoor=True, covered=covered) == expected


def test_light_follows_the_place_on_earth():
    assert level(SYDNEY, "N", 20) > level(SYDNEY, "S", 20)
    assert len({m["level"] for m in sun.profile(SINGAPORE, "O", 20)}) == 1
    assert level(BASEL, "S", 20, curtain=True) < level(BASEL, "S", 20)
    for lat in (-90, -70, 0, 70, 90):  # polar day and night must not crash
        assert len(sun.profile(lat, "S", 20)) == 12 and 0 <= sun.day_length(lat, JUL) <= 24


def test_low_winter_sun_reaches_deep_into_the_room():
    deep = sun.profile(BASEL, "S", 400)
    assert deep[5]["sun"] == 0 and 0 < deep[11]["sun"] <= 2 and deep[11]["level"] <= 2


def test_large_window_brings_light_deep_into_the_room():
    ordinary, large = sun.profile(BASEL, "S", 400), sun.profile(BASEL, "S", 400, large=True)
    assert sun.main_level(large) > sun.main_level(ordinary)
    assert all(a["amount"] <= b["amount"] for a, b in zip(ordinary, large))


def test_months_do_not_jump_up_and_down():
    from itertools import product
    for w, d, large in product(sun.DIRECTIONS, range(0, 501, 50), (0, 1)):
        levels = [m["level"] for m in sun.profile(BASEL, w, d, large=large)]
        turns = [b - a for a, b in zip(levels, levels[1:] + levels[:1]) if a != b]
        flips = sum((a > 0) != (b > 0) for a, b in zip(turns, turns[1:] + turns[:1]))
        assert flips <= 4, (w, d, large, levels)  # at most a high in summer and one in winter


def test_no_month_stands_alone():
    from itertools import product
    shelf = sun.profile(47.52, "S", 500, large=True)
    assert care.light_text(shelf) == "Halbschattig, Oktober bis März schattig"
    for lat, w, d, large in product((BASEL, 60, 30, SINGAPORE, SYDNEY), sun.DIRECTIONS, range(0, 601, 25), (0, 1)):
        x = [m["level"] for m in sun.profile(lat, w, d, large=large)]
        assert not any(x[i - 1] == x[(i + 1) % 12] != x[i] for i in range(12)), (lat, w, d, large, x)


def test_light_in_words():
    months = [{"month": m, "summer": 3 <= m <= 9, "level": 1 if m in (11, 12, 1) else 2} for m in range(1, 13)]
    assert care.light_text(months) == "Halbschattig, November bis Januar schattig"
    assert care.light_text([{**m, "level": 4} for m in months]) == "Sonnig"


def test_seasons_are_named_by_month():
    def load(lat):
        where.load({"name": "X", "lat": lat, "lon": 0})
    load(BASEL)
    assert (care.season(), care.season(False)) == ("März bis September", "Oktober bis Februar")
    assert care.season(True, True) == "Mär–Sep"
    load(SYDNEY)
    assert care.season() == "September bis April"
    load(SINGAPORE)
    assert (care.season(), care.season(False)) == ("das ganze Jahr", "")


def test_day_length_is_right():
    assert sun.day_length(BASEL, date(2026, 6, 21)) == pytest.approx(16.0, abs=0.15)
    assert sun.day_length(BASEL, date(2026, 12, 21)) == pytest.approx(8.4, abs=0.15)


def test_seasons_around_the_world():
    where.load({"name": "Sydney", "lat": SYDNEY, "lon": 151.2, "tz": "Australia/Sydney", "country": "AU"})
    assert care.winter_weight(JUL) > 0.5 and care.winter_weight(JAN) == 0
    assert where.current.northern_month(12) == 6 and where.current.northern_month(3) == 9
    where.load({"name": "Singapur", "lat": SINGAPORE, "lon": 103.8})
    assert where.current.tropical and care.water_interval(7, 14, JAN) == 7
    where.load({"name": "Zürich, Zürich, CH", "lat": 47.4, "lon": 8.5})
    assert where.current.country == "CH" and not where.current.tropical


NEEDS = {"light_min": 2, "light_max": 3, "min_temp": 15, "cat_key": "tropisch"}


def test_fit():
    def fit(window, distance, **k):
        return care.fit(NEEDS, sun.profile(BASEL, window, distance), **k)
    assert fit("O", 20) == (0, [])
    assert "Zu dunkel" in fit("N", 300)[1][0]
    cost, issues = fit("S", 20)
    assert cost and "Zu sonnig" in issues[0]
    assert "kalt" in fit("O", 20, place_min_temp=8)[1][0]
    geranium = {"light_min": 3, "light_max": 4, "min_temp": 3, "cat_key": "balkon"}
    assert care.fit(geranium, sun.profile(BASEL, "O", outdoor=True), True) == (0, [])  # half shade is enough outside


def test_month_span():
    assert care.month_span([11, 12, 1, 2]) == "November bis Februar"
    assert care.month_span([5]) == "Mai" and care.month_span([4, 5, 9]) == "April bis Mai und September"
    assert care.month_span(range(1, 13)) == "das ganze Jahr"
