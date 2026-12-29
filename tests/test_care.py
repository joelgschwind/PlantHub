from datetime import date, timedelta

import pytest

from app import care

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
    assert 10 <= care.water_interval(7, 14, date(2026, 10, 16)) <= 11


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


@pytest.mark.parametrize("window,distance,curtain,light", [
    ("S", 20, False, 5), ("S", 100, False, 4), ("O", 30, True, 3), ("N", 20, False, 3), ("N", 300, True, 1), ("-", None, False, 1)])
def test_light_estimate(window, distance, curtain, light):
    assert care.estimate_light(window, distance, curtain) == light


def test_spot_problems():
    assert care.spot_problems(4, 3, 4, None, 15) == []
    assert "Zu dunkel" in care.spot_problems(1, 3, 4, None, 15)[0]
    assert "kalt" in care.spot_problems(4, 3, 4, 8, 15)[0]
