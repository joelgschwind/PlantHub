import json
from datetime import date, timedelta

import pytest

from app import db, services as sv


@pytest.fixture
def summer(monkeypatch):
    clock = {"day": date(2026, 6, 10)}
    monkeypatch.setattr(sv, "today", lambda: clock["day"])
    return clock


def cat(con, key):
    return db.one(con, "SELECT id FROM categories WHERE key=?", key)["id"]


def add(con, key="tropisch", **kw):
    return sv.create_plant(con, {"name": kw.pop("name", "Test"), "category_id": cat(con, key), **kw})


def place(con, **kw):
    return db.insert(con, "places", {"name": "P", "room": "R", "light": 3, **kw})


def test_new_plant_gets_category_values(con, summer):
    p = sv.plant(con, add(con, pot_cm=27))
    assert (p["water_summer"], p["base_winter"], p["next_check"]) == (9.1, 16.9, "2026-06-10")
    kinds = {t["kind"] for t in db.rows(con, "SELECT kind FROM tasks WHERE plant_id=?", p["id"])}
    assert kinds == {"duengen", "umtopfen", "schneiden"}


def test_carnivore_is_never_fed(con, summer):
    pid = add(con, "fleisch")
    assert not db.one(con, "SELECT 1 FROM tasks WHERE plant_id=? AND kind='duengen'", pid)


def test_undo_restores_everything(con, summer):
    pid = add(con)
    before = sv.plant(con, pid)
    e = sv.check(con, pid, "dry")
    assert sv.plant(con, pid)["water_summer"] < before["water_summer"]
    sv.undo(con, e)
    assert sv.plant(con, pid) == before


def test_undo_needs_the_newest_entry(con, summer):
    pid = add(con)
    first = sv.check(con, pid, "ok")
    sv.check(con, pid, "dry")
    with pytest.raises(sv.UserError):
        sv.undo(con, first)


def test_watering_can_be_undone_after_feeding(con, summer):
    pid = add(con)
    e = sv.check(con, pid, "ok")
    t = db.one(con, "SELECT id FROM tasks WHERE plant_id=? AND kind='duengen'", pid)["id"]
    sv.finish_task(con, t)
    sv.undo(con, e)
    assert sv.plant(con, pid)["last_watered"] is None


def test_older_entry_does_not_change_plan(con, summer):
    pid = add(con)
    sv.check(con, pid, "ok")
    plan = sv.plant(con, pid)["next_check"]
    sv.check(con, pid, "dry", day=date(2026, 6, 5))
    assert sv.plant(con, pid)["next_check"] == plan
    with pytest.raises(sv.UserError):
        sv.check(con, pid, "ok", day=date(2026, 6, 11))


def feeds(con):
    return [t for t in sv.today_view(con)["tasks"] if t["kind"] == "duengen"]


def test_feeding_only_on_moist_soil(con, summer):
    pid = add(con)
    sv.check(con, pid, "ok")
    assert feeds(con)
    summer["day"] = date(2026, 6, 13)
    assert not feeds(con)


def test_no_feeding_in_winter_or_after_repotting(con, summer):
    pid = add(con)
    sv.check(con, pid, "ok")
    sv.repot(con, pid, 20, "ton")
    assert not feeds(con)
    summer["day"] = date(2026, 9, 25)
    sv.check(con, pid, "ok")
    sv.finish_task(con, feeds(con)[0]["id"])
    for n in range(0, 120, 5):
        summer["day"] = date(2026, 11, 1) + timedelta(days=n)
        if summer["day"] < date(2027, 3, 1):
            sv.check(con, pid, "ok")
            assert not feeds(con)


def test_repotting_resets_learning(con, summer):
    pid = add(con, pot_cm=20)
    sv.check(con, pid, "moist")
    sv.repot(con, pid, 28, "kunststoff")
    assert sv.plant(con, pid)["water_summer"] == 9.1


def test_moving_keeps_learning_and_scales(con, summer):
    bright, dark = place(con, light=4), place(con, light=1)
    pid = add(con, place_id=bright)
    p = sv.plant(con, pid)
    keep = {k: p[k] for k in ("name", "pot_cm", "pot_material")}
    sv.update_plant(con, pid, {**keep, "place_id": dark}, summer=7.0, winter=13.0)
    assert sv.plant(con, pid)["water_summer"] == 9.1
    sv.update_plant(con, pid, {**keep, "place_id": dark}, summer=5.0, winter=16.9)
    p = sv.plant(con, pid)
    assert p["water_summer"] == p["base_summer"] == 5.0


def test_balcony_flowers_sleep(con, summer):
    add(con, "balkon")
    assert sv.today_view(con)["water_count"] == 1
    summer["day"] = date(2026, 12, 20)
    assert sv.today_view(con)["water_count"] == 0


def test_problem_marks_plant_and_repeats(con, summer):
    pid = add(con)
    sv.open_problem(con, pid, "Spinnmilben", treatment="abduschen", repeat_days=5)
    assert sv.plant(con, pid)["status"] == "krank"
    summer["day"] = date(2026, 6, 15)
    r = sv.today_view(con)["problems"][0]
    e = sv.treat_problem(con, r["id"])
    assert not sv.today_view(con)["problems"]
    sv.undo(con, e)
    assert sv.today_view(con)["problems"]
    sv.close_problem(con, r["id"])
    assert sv.plant(con, pid)["status"] == "gesund"


def test_reminder_text(con, summer):
    assert sv.reminder_text(sv.today_view(con)) is None
    add(con, name="Monstera")
    assert "1 Pflanze prüfen: Monstera" in sv.reminder_text(sv.today_view(con))


def test_weather_moves_outside_plants_only(con, summer):
    out, inn = place(con, outdoor=1), place(con)
    a, b = add(con, "mediterran", place_id=out), add(con, place_id=inn)
    db.put(con, "weather", json.dumps({"days": {"2026-06-10": {"max": 20, "min": 10, "rain": 12}}}))
    assert sv.apply_weather(con) == 1
    assert sv.plant(con, a)["next_check"] == "2026-06-11" and sv.plant(con, b)["next_check"] == "2026-06-10"


def test_frost_alert_is_not_repeated_daily(con, summer):
    summer["day"] = date(2026, 10, 5)
    add(con, "mediterran", name="Olive", place_id=place(con, outdoor=1))
    add(con, "winterhart", name="Buchs", place_id=place(con, outdoor=1))
    db.put(con, "weather", json.dumps({"days": {f"2026-10-0{d}": {"max": 9, "min": 1, "rain": 0} for d in range(5, 10)}}))
    text = sv.frost_alert(con)
    assert "Olive" in text and "Buchs" not in text
    summer["day"] = date(2026, 10, 6)
    assert sv.frost_alert(con) is None
    summer["day"] = date(2026, 10, 8)
    assert sv.frost_alert(con)


def test_spot_check_suggests_better_place(con, summer):
    dark, good = place(con, name="Ecke", light=1), place(con, name="Ost", light=4)
    issues, better = sv.spot_check(con, sv.plant(con, add(con, place_id=dark)))
    assert issues and [b["id"] for b in better] == [good]


def test_change_category(con, summer):
    pid = add(con)
    sv.check(con, pid, "ok")
    sv.change_category(con, pid, cat(con, "fleisch"))
    p = sv.plant(con, pid)
    assert p["water_summer"] == 2 and p["next_check"] == "2026-06-12"


def test_forecast_wakes_balcony_flowers_and_repeats_tasks(con, summer):
    pid = add(con, "balkon")
    summer["day"] = date(2026, 12, 20)
    plan = dict(sv.agenda(con, summer["day"], 200))
    water = [d for d, x in plan.items() if x["water"]]
    assert min(water) >= date(2027, 3, 10) and len(water) > 90
    feeding = [d for d, x in plan.items() if any(t["kind"] == "duengen" for t in x["tasks"])]
    assert min(feeding) >= date(2027, 5, 1) and len(feeding) > 5
