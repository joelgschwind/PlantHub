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
    dark, good = place(con, name="Ecke", light=1), place(con, name="Ost", light=4, light_auto=0)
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
    assert date(2027, 3, 1) <= min(water) <= date(2027, 3, 15) and len(water) > 90
    feeding = [d for d, x in plan.items() if any(t["kind"] == "duengen" for t in x["tasks"])]
    assert min(feeding) >= date(2027, 5, 1) and len(feeding) > 5


# ---------- version 2: location, species, places ----------

BASEL = {"name": "Basel", "lat": 47.56, "lon": 7.59, "tz": "Europe/Zurich", "country": "CH"}
SYDNEY = {"name": "Sydney", "lat": -33.87, "lon": 151.21, "tz": "Australia/Sydney", "country": "AU"}


def window(con, direction, **kw):
    return place(con, **{"window": direction, "distance_cm": 20, "light_auto": 1, "light": 4, **kw})


def test_species_list_is_sound():
    from app.catalog import CATEGORIES, COMMON, SPECIES, match_species
    cats = {c["key"]: c for c in CATEGORIES}
    assert len(SPECIES) > 250 and len({s["botanical"].lower() for s in SPECIES}) == len(SPECIES)
    assert len({s["name"].lower() for s in SPECIES}) == len(SPECIES)
    for s in SPECIES:
        v = sv.template(cats[s["category"]], s)
        assert 1 <= (v["light_min"] or 1) <= (v["light_max"] or 5) <= 5, s["name"]
        assert v["water_summer"] >= 1 and v["rule"], s["name"]
        assert v["water_winter"] is None or v["water_winter"] >= 1, s["name"]
    assert COMMON <= {s["name"] for s in SPECIES}
    for name in ("Bergpalme", "Drachenbaum", "Langblättrige Feige", "Aloe Vera", "Balsamapfel", "Gummibaum",
                 "Chinesische Feige", "Strelitzie", "Schefflera Arboricola", "Bogenhanf", "Fächerahorn"):
        assert match_species(name), name
    assert match_species(botanical="Hoya pubicalyx")["category"] == "baum"  # genus only
    assert match_species("Irgendwas") is None


def test_species_values_win_over_the_category(con, summer):
    p = sv.plant(con, add(con, "baum", species="Balsamapfel", botanical="Clusia rosea"))
    assert (p["min_temp"], p["light_max"]) == (18, 5)
    other = sv.plant(con, add(con, "kaktus", species="Balsamapfel", botanical="Clusia rosea"))
    assert other["min_temp"] != 18  # the chosen category counts


def test_moving_to_the_south_shifts_the_year(con, summer):
    sv.set_location(con, BASEL)
    pid = add(con)
    months = db.one(con, "SELECT months FROM tasks WHERE plant_id=? AND kind='duengen'", pid)["months"]
    pl = window(con, "N")
    sv.set_location(con, SYDNEY)
    shifted = db.one(con, "SELECT months FROM tasks WHERE plant_id=? AND kind='duengen'", pid)["months"]
    assert "12" in shifted.split(",") and "6" not in shifted.split(",")
    assert db.one(con, "SELECT light FROM places WHERE id=?", pl)["light"] >= 4  # north is the sunny side
    sv.set_location(con, BASEL)
    assert db.one(con, "SELECT months FROM tasks WHERE plant_id=? AND kind='duengen'", pid)["months"] == months


def test_feeding_all_year_in_the_tropics(con, summer):
    sv.set_location(con, {"name": "Singapur", "lat": 1.35, "lon": 103.8, "country": "SG"})
    pid = add(con)
    assert db.one(con, "SELECT months FROM tasks WHERE plant_id=? AND kind='duengen'", pid)["months"] == ""
    sv.set_location(con, BASEL)
    assert db.one(con, "SELECT months FROM tasks WHERE plant_id=? AND kind='duengen'", pid)["months"]


def test_new_location_keeps_learned_intervals(con, summer):
    sv.set_location(con, BASEL)
    pid = add(con, place_id=window(con, "S"))
    sv.check(con, pid, "moist")
    before = sv.plant(con, pid)
    sv.set_location(con, SYDNEY)
    after = sv.plant(con, pid)
    assert (after["water_summer"], after["water_winter"]) == (before["water_summer"], before["water_winter"])


def test_changing_a_place_keeps_learning_in_proportion(con, summer):
    pl = place(con, light=4, light_auto=0)
    pid = add(con, place_id=pl)
    sv.check(con, pid, "moist")
    old = sv.plant(con, pid)
    assert sv.update_place(con, pl, {"light": 1}) == 1
    new = sv.plant(con, pid)
    assert new["water_summer"] / old["water_summer"] == pytest.approx(new["base_summer"] / old["base_summer"], rel=0.02)
    assert new["water_summer"] > old["water_summer"]
    assert sv.update_place(con, pl, {"note": "x"}) == 0


def test_best_place_comes_first(con, summer):
    sv.set_location(con, BASEL)
    south, east = window(con, "S", name="Süd"), window(con, "O", name="Ost")
    window(con, "N", name="Flur", distance_cm=400)
    place(con, name="Balkon", outdoor=1, window="S", light_auto=1)
    names = [r["name"] for r in sv.rank_places(con, cat(con, "tropisch"), "Monstera", "Monstera deliciosa")]
    assert names[0] == "Ost"
    assert sv.rank_places(con, cat(con, "kaktus"))[0]["name"] == "Süd"
    assert sv.rank_places(con, cat(con, "winterhart"), "Fächerahorn", "Acer palmatum")[0]["name"] == "Balkon"
    con.execute("UPDATE places SET capacity=0 WHERE id=?", (east,))
    assert sv.rank_places(con, cat(con, "tropisch"))[0]["name"] != "Ost" and south


def test_suggested_move_can_be_accepted_and_undone(con, summer):
    sv.set_location(con, BASEL)
    dark, east = window(con, "N", name="Flur", distance_cm=400), window(con, "O", name="Ost")
    sv.refresh_light(con)
    pid = add(con, place_id=dark)
    s, = sv.suggestions(con)
    assert (s["plant"]["id"], s["place"]["id"], s["swap"]) == (pid, east, None) and "dunkel" in s["reason"]
    before = sv.plant(con, pid)
    e = sv.move_plant(con, pid, east)
    moved = sv.plant(con, pid)
    assert moved["place_id"] == east and moved["water_summer"] < before["water_summer"]
    assert sv.suggestions(con) == []
    sv.undo(con, e)
    assert sv.plant(con, pid) == before


def test_suggestions_leave_plants_in_peace(con, summer):
    sv.set_location(con, BASEL)
    dark, east = window(con, "N", name="Flur", distance_cm=400), window(con, "O", name="Ost")
    pid = add(con, place_id=dark)
    db.update(con, "plants", pid, {"moved_on": "2026-05-20"})
    assert sv.suggestions(con) == []
    db.update(con, "plants", pid, {"moved_on": None, "status": "krank"})
    assert sv.suggestions(con) == []
    db.update(con, "plants", pid, {"status": "gesund"})
    db.update(con, "places", east, {"capacity": 1})
    assert sv.suggestions(con)
    con.execute("INSERT INTO dismissed VALUES(?)", (sv.suggestions(con)[0]["key"],))
    assert sv.suggestions(con) == []


def test_swap_when_both_win(con, summer):
    sv.set_location(con, BASEL)
    south, north = window(con, "S", capacity=1), window(con, "N", capacity=1)
    calathea, cactus = add(con, "feucht", name="Calathea", place_id=south), add(con, "kaktus", name="Kaktus", place_id=north)
    s, = sv.suggestions(con)
    assert s["swap"] and {s["plant"]["id"], s["swap"]["id"]} == {calathea, cactus}


def test_ideas_fit_the_place_and_are_varied(con, summer):
    sv.set_location(con, BASEL)
    pl = dict(db.one(con, "SELECT * FROM places WHERE id=?", window(con, "S")))
    pid = add(con, "kaktus", place_id=window(con, "N", distance_cm=300))
    own, ideas = sv.fits_here(con, pl)
    assert [p["id"] for p in own] == [pid] and len(ideas) == 6
    assert not {s["category"] for s in ideas} & sv.NOT_INSIDE
    outside = dict(db.one(con, "SELECT * FROM places WHERE id=?", window(con, "S", outdoor=1)))
    assert {s["category"] for s in sv.fits_here(con, outside)[1]} <= sv.OUTSIDE


def test_level_by_hand_counts_for_the_growing_months(con, summer):
    sv.set_location(con, BASEL)
    pl = dict(db.one(con, "SELECT * FROM places WHERE id=?", window(con, "S", distance_cm=400, light=4, light_auto=0)))
    assert [m["level"] for m in sv.light_profile(pl)] == [3, 3, 4, 4, 4, 4, 4, 4, 4, 3, 3, 3]
    sv.set_location(con, SYDNEY)
    assert [m["level"] for m in sv.light_profile(pl)] == [4, 4, 4, 4, 3, 3, 3, 3, 4, 4, 4, 4]
    sv.set_location(con, {"name": "Singapur", "lat": 1.35, "lon": 103.8})
    assert {m["level"] for m in sv.light_profile(pl)} == {4}
