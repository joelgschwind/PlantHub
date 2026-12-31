"""Everything that changes or combines plant data. Routes and jobs both use these functions."""
import json
import zlib
from datetime import date, timedelta

from . import care, db, sun, where
from .catalog import CATEGORIES, COMMON, SPECIES, TIPS, match_species
from .clock import now, parse, today

ANSWERS = {"ok": "Gegossen", "moist": "Noch feucht", "dry": "Gegossen, war zu trocken", "later": "Auf morgen verschoben"}
PLANT_STATE = ("base_summer", "base_winter", "water_summer", "water_winter", "next_check", "last_watered",
               "at_limit", "moist_streak", "pot_cm", "pot_material", "substrate", "repotted_on", "status")
PRUNE_DAYS = 120  # with active months this means: once per pruning season

PLANT_SQL = """SELECT p.*, c.name AS category, c.icon, c.key AS cat_key, c.care_note, c.feed_text,
  pl.name AS place, pl.room, pl.outdoor, pl.covered, pl.light, pl.heater, pl.window,
  pl.min_temp AS place_min_temp, f.name AS product, f.dose AS product_dose, f.npk AS product_npk
  FROM plants p JOIN categories c ON c.id=p.category_id
  LEFT JOIN places pl ON pl.id=p.place_id LEFT JOIN products f ON f.id=p.product_id"""


class UserError(ValueError):
    """Message is shown to the user as it is."""


def plant(con, plant_id):
    row = db.one(con, PLANT_SQL + " WHERE p.id=?", plant_id)
    if not row:
        raise UserError("Diese Pflanze gibt es nicht.")
    return dict(row)


def plants(con, archived=False):
    where = "IS NOT NULL" if archived else "IS NULL"
    return [dict(r) for r in db.rows(
        con, PLANT_SQL + f" WHERE p.archived_on {where} ORDER BY pl.outdoor, pl.room, pl.name, p.name")]


def interval_now(p, day=None):
    return care.water_interval(p["water_summer"], p["water_winter"], day or today())


def _factor(con, place_id, pot_cm, material):
    pl = db.one(con, "SELECT light, heater, outdoor FROM places WHERE id=?", place_id) if place_id else None
    if not pl:
        return care.start_factor(pot_cm, material)
    # Outdoor categories already assume sun, so only indoor spots shift the start value.
    light = None if pl["outdoor"] else pl["light"]
    return care.start_factor(pot_cm, material, light, bool(pl["heater"]))


# ---------- log and undo ----------

def _state(p):
    return {k: p[k] for k in PLANT_STATE}


def log(con, kind, title, day, person="", note="", plant_id=None, task_id=None, before=None):
    return db.insert(con, "events", dict(plant_id=plant_id, task_id=task_id, kind=kind, title=title,
                                         day=day.isoformat(), person=person, note=note,
                                         before=json.dumps(before) if before else None,
                                         created_at=now().strftime("%Y-%m-%d %H:%M:%S")))


def undo(con, event_id):
    e = db.one(con, "SELECT * FROM events WHERE id=?", event_id)
    if not e or not e["before"]:
        raise UserError("Dieser Eintrag lässt sich nicht rückgängig machen.")
    before = json.loads(e["before"])
    for other in db.rows(con, "SELECT before FROM events WHERE id>? AND before IS NOT NULL AND "
                              "(plant_id=? OR task_id=?)", event_id, e["plant_id"], e["task_id"]):
        newer = json.loads(other["before"])
        same_task = set(newer.get("tasks", {})) & set(before.get("tasks", {}))
        if newer.get("plant") and before.get("plant") or same_task:
            raise UserError("Es gibt schon einen neueren Eintrag. Bitte zuerst diesen rückgängig machen.")
    if before.get("plant"):
        state = before["plant"]
        if state.get("place_id") and not db.one(con, "SELECT 1 FROM places WHERE id=?", state["place_id"]):
            state["place_id"] = None  # the place was deleted in the meantime
        db.update(con, "plants", e["plant_id"], state)
    for task_id, due in before.get("tasks", {}).items():
        db.update(con, "tasks", int(task_id), {"next_due": due})
    if before.get("problem"):
        db.update(con, "problems", before["problem"]["id"], before["problem"])
    con.execute("DELETE FROM events WHERE id=?", (event_id,))


def _check_day(day):
    if day > today():
        raise UserError("Das Datum liegt in der Zukunft.")


# ---------- plants ----------

def template(c, species=None) -> dict:
    """Start values of a category, refined by the species when it belongs to that category."""
    keys = ("rule", "water_summer", "water_winter", "light_min", "light_max", "min_temp")
    out = {k: c[k] for k in keys}
    if species and species["category"] == c["key"]:
        out.update(species["own"])
    return out


def create_plant(con, data: dict, last_watered: date | None = None, repotted: date | None = None) -> int:
    """`data` holds plant columns chosen by the user; everything missing comes from the category."""
    c = db.one(con, "SELECT * FROM categories WHERE id=?", data.get("category_id"))
    if not c:
        raise UserError("Bitte eine Kategorie wählen.")
    if not data.get("name"):
        raise UserError("Bitte einen Namen eingeben.")
    day = today()
    factor = _factor(con, data.get("place_id"), data.get("pot_cm"), data.get("pot_material"))
    values = template(c, match_species(data.get("species") or "", data.get("botanical") or ""))
    summer, winter = care.scaled(values["water_summer"], factor), care.scaled(values["water_winter"], factor)
    values.update({k: v for k, v in data.items() if v is not None})
    values.update(base_summer=summer, base_winter=winter, water_summer=summer, water_winter=winter)
    values["last_watered"] = last_watered.isoformat() if last_watered else None
    values["repotted_on"] = repotted.isoformat() if repotted else None
    first = last_watered + timedelta(days=care.water_interval(summer, winter, day)) if last_watered else day
    values["next_check"] = first.isoformat()
    pid = db.insert(con, "plants", values)
    add_category_tasks(con, pid, c, repotted)
    log(con, "neu", "Pflanze angelegt", day, plant_id=pid)
    return pid


def add_category_tasks(con, pid, c, repotted=None):
    day = today()
    spread = timedelta(days=pid * 5 % 45)  # so that not every plant is due on the same day
    if c["feed_days"]:
        feed_months = "" if where.current.tropical else c["feed_months"]
        due = care.next_in_months(day, care.month_list(feed_months))
        _add_task(con, pid, "duengen", "Düngen", c["feed_days"], feed_months, due, c["feed_text"])
    if c["repot_days"]:
        months = care.month_list(c["repot_months"])
        if repotted:
            due = care.next_task_due(repotted, c["repot_days"], months)
        else:
            due = care.next_in_months(care.next_in_months(day, months) + spread, months)
        _add_task(con, pid, "umtopfen", "Umtopfen prüfen", c["repot_days"], c["repot_months"], due,
                  "Wurzeln am Abflussloch oder oben sichtbar?")
    if c["prune_months"]:
        months = care.month_list(c["prune_months"])
        due = care.next_in_months(care.next_in_months(day, months) + spread, months)
        _add_task(con, pid, "schneiden", "Rückschnitt prüfen", PRUNE_DAYS, c["prune_months"], due,
                  "Nur schneiden, was zu lang, kahl oder krank ist.")


def _add_task(con, pid, kind, title, days, months, due, note):
    db.insert(con, "tasks", dict(plant_id=pid, kind=kind, title=title, interval_days=days,
                                 months=months or "", next_due=due.isoformat(), note=note or ""))


def _rescale(con, p, place_id, pot_cm, material, reset_learning=False):
    """New pot or spot: shift the start value, and either keep or drop what was learned."""
    ratio = _factor(con, place_id, pot_cm, material) / \
        _factor(con, p["place_id"], p["pot_cm"], p["pot_material"])
    return _scale(p, ratio, reset_learning)


def _scale(p, ratio, reset_learning=False):
    if abs(ratio - 1) < 1e-9 and not reset_learning:
        return {}
    out = {}
    for s in ("summer", "winter"):
        out[f"base_{s}"] = care.scaled(p[f"base_{s}"], ratio)
        out[f"water_{s}"] = out[f"base_{s}"] if reset_learning else care.scaled(p[f"water_{s}"], ratio)
    return out


def update_plant(con, plant_id, values: dict, summer=None, winter=None):
    """summer/winter: intervals typed by the user. They become the new start value."""
    p = plant(con, plant_id)
    if not values.get("name"):
        raise UserError("Bitte einen Namen eingeben.")
    changed = _rescale(con, p, values.get("place_id"), values.get("pot_cm"), values.get("pot_material"))
    typed_s = summer is not None and abs(summer - round(p["water_summer"], 1)) > 0.05
    old_w = None if p["water_winter"] is None else round(p["water_winter"], 1)
    typed_w = winter != old_w
    if typed_s:
        changed.update(base_summer=summer, water_summer=summer)
    if typed_w:
        changed.update(base_winter=winter, water_winter=winter)
    if changed:
        changed.update(at_limit=0, moist_streak=0, **_due(p, changed))
    if values.get("place_id") != p["place_id"]:
        changed["moved_on"] = today().isoformat()
        log(con, "platz", f"Neuer Platz: {place_name(con, values.get('place_id'))}", today(), plant_id=plant_id)
    db.update(con, "plants", plant_id, {**values, **changed})


def _due(p, changed):
    """Next check after the interval changed, counted from the last watering."""
    if not p["last_watered"]:
        return {}
    due = parse(p["last_watered"]) + timedelta(days=interval_now({**p, **changed}))
    return {"next_check": due.isoformat()}


def place_name(con, place_id):
    pl = db.one(con, "SELECT name, room FROM places WHERE id=?", place_id)
    return f"{pl['name']}{', ' + pl['room'] if pl['room'] else ''}" if pl else "ohne Platz"


def move_plant(con, plant_id, place_id, person=""):
    """Moves a plant and adapts its intervals to the new spot. Can be undone."""
    p = plant(con, plant_id)
    if not db.one(con, "SELECT 1 FROM places WHERE id=?", place_id):
        raise UserError("Diesen Platz gibt es nicht mehr.")
    before = {"plant": {**_state(p), "place_id": p["place_id"], "moved_on": p["moved_on"]}}
    changed = _rescale(con, p, place_id, p["pot_cm"], p["pot_material"])
    if changed:
        changed.update(at_limit=0, moist_streak=0, **_due(p, changed))
    db.update(con, "plants", plant_id, {**changed, "place_id": place_id, "moved_on": today().isoformat()})
    return log(con, "platz", f"Neuer Platz: {place_name(con, place_id)}", today(), person,
               plant_id=plant_id, before=before)


def update_place(con, place_id, values: dict):
    """Changes a place. Plants standing there adapt, and keep what was learned in proportion."""
    here = [p for p in plants(con) if p["place_id"] == place_id]
    old = {p["id"]: _factor(con, place_id, p["pot_cm"], p["pot_material"]) for p in here}
    db.update(con, "places", place_id, values)
    adapted = 0
    for p in here:
        ratio = _factor(con, place_id, p["pot_cm"], p["pot_material"]) / old[p["id"]]
        changed = _scale(p, ratio)
        if changed:
            db.update(con, "plants", p["id"], {**changed, "at_limit": 0, "moist_streak": 0, **_due(p, changed)})
            log(con, "aenderung", "Platz geändert, Giessabstand angepasst", today(), plant_id=p["id"])
            # Older undo data holds the intervals from before the change.
            con.execute("UPDATE events SET before=NULL WHERE plant_id=?", (p["id"],))
            adapted += 1
    return adapted


def change_category(con, plant_id, category_id):
    """Applies the new template. Name, photo, place, notes and history stay."""
    p = plant(con, plant_id)
    c = db.one(con, "SELECT * FROM categories WHERE id=?", category_id)
    if not c:
        raise UserError("Diese Kategorie gibt es nicht.")
    factor = _factor(con, p["place_id"], p["pot_cm"], p["pot_material"])
    values = template(c, match_species(p["species"], p["botanical"]))
    s, w = care.scaled(values["water_summer"], factor), care.scaled(values["water_winter"], factor)
    values.update(category_id=c["id"], base_summer=s, base_winter=w, water_summer=s, water_winter=w,
                  at_limit=0, moist_streak=0)
    if p["last_watered"]:
        values["next_check"] = (parse(p["last_watered"]) +
                                timedelta(days=care.water_interval(s, w, today()))).isoformat()
    db.update(con, "plants", plant_id, values)
    con.execute("DELETE FROM tasks WHERE plant_id=? AND kind IN ('duengen','umtopfen','schneiden')", (plant_id,))
    add_category_tasks(con, plant_id, c, parse(p["repotted_on"]))
    # Older undo data belongs to the old category and would restore wrong values.
    con.execute("UPDATE events SET before=NULL WHERE plant_id=?", (plant_id,))
    log(con, "aenderung", f"Startwerte neu gesetzt: {c['name']}", today(), plant_id=plant_id)


# ---------- care actions ----------

def check(con, plant_id, answer, day=None, person="", note=""):
    if answer not in ANSWERS:
        raise UserError("Unbekannte Antwort.")
    day = day or today()
    _check_day(day)
    p = plant(con, plant_id)
    before = {"plant": _state(p)}
    last = parse(p["last_watered"])
    if last and day < last and answer != "later":
        # A forgotten older entry completes the diary but must not change the current plan.
        return log(con, "giessen", ANSWERS[answer], day, person, note, plant_id)
    if answer == "later":
        values = {"next_check": (today() + timedelta(days=1)).isoformat()}
    else:
        r = care.answer_check(answer, day, parse(p["next_check"]), p["water_summer"], p["water_winter"],
                              p["base_summer"], p["base_winter"])
        values = dict(water_summer=r.summer, water_winter=r.winter, next_check=r.next_check.isoformat(),
                      at_limit=int(r.at_limit),
                      moist_streak=p["moist_streak"] + 1 if answer == "moist" else 0)
        if answer != "moist":
            values["last_watered"] = day.isoformat()
    db.update(con, "plants", plant_id, values)
    return log(con, "giessen", ANSWERS[answer], day, person, note, plant_id, before=before)


def finish_task(con, task_id, action="done", day=None, person="", note=""):
    """done: normal next date · later: in 3 days · skip: next season or interval, nothing was done."""
    t = db.one(con, "SELECT * FROM tasks WHERE id=?", task_id)
    if not t:
        raise UserError("Diese Aufgabe gibt es nicht.")
    day = day or today()
    _check_day(day)
    months = care.month_list(t["months"])
    if action == "later":
        due, title = today() + timedelta(days=3), f"{t['title']}: später"
    elif action == "skip":
        wait = 300 if t["kind"] == "umtopfen" else t["interval_days"]
        due, title = care.next_task_due(day, wait, months), f"{t['title']}: nicht nötig"
    elif action == "done":
        due, title = care.next_task_due(day, t["interval_days"], months), t["title"]
    else:
        raise UserError("Unbekannte Aktion.")
    before = {"tasks": {str(task_id): t["next_due"]}}
    db.update(con, "tasks", task_id, {"next_due": due.isoformat()})
    return log(con, t["kind"] if action == "done" else "verschoben", title, day, person, note,
               t["plant_id"], task_id, before)


def repot(con, plant_id, pot_cm, material, substrate="", note="", day=None, person=""):
    day = day or today()
    _check_day(day)
    p = plant(con, plant_id)
    t = db.one(con, "SELECT * FROM tasks WHERE plant_id=? AND kind='umtopfen'", plant_id)
    before = {"plant": _state(p), "tasks": {str(t["id"]): t["next_due"]} if t else {}}
    values = dict(pot_cm=pot_cm, pot_material=material, repotted_on=day.isoformat(), at_limit=0, moist_streak=0,
                  **_rescale(con, p, p["place_id"], pot_cm, material, reset_learning=True))
    if substrate:
        values["substrate"] = substrate
    db.update(con, "plants", plant_id, values)
    if t:
        due = care.next_task_due(day, t["interval_days"], care.month_list(t["months"]))
        db.update(con, "tasks", t["id"], {"next_due": due.isoformat()})
    size = f" in {pot_cm:g} cm" if pot_cm else ""
    return log(con, "umtopfen", f"Umgetopft{size}", day, person, note, plant_id,
               t["id"] if t else None, before)


def open_problem(con, plant_id, symptom, cause="", treatment="", repeat_days=None, person=""):
    if not symptom:
        raise UserError("Bitte kurz beschreiben, was auffällt.")
    p = plant(con, plant_id)
    due = (today() + timedelta(days=repeat_days)).isoformat() if repeat_days else None
    db.insert(con, "problems", dict(plant_id=plant_id, symptom=symptom, cause=cause, treatment=treatment,
                                    repeat_days=repeat_days, next_due=due, opened=today().isoformat()))
    if p["status"] == "gesund":
        db.update(con, "plants", plant_id, {"status": "krank"})
    log(con, "problem", f"Problem: {symptom}", today(), person, treatment, plant_id)


def treat_problem(con, problem_id, person=""):
    pr = db.one(con, "SELECT * FROM problems WHERE id=? AND closed IS NULL", problem_id)
    if not pr:
        raise UserError("Dieses Problem ist schon abgeschlossen.")
    due = (today() + timedelta(days=pr["repeat_days"])).isoformat() if pr["repeat_days"] else None
    before = {"problem": {"id": pr["id"], "next_due": pr["next_due"]}}
    db.update(con, "problems", problem_id, {"next_due": due})
    return log(con, "behandlung", f"Behandelt: {pr['treatment'] or pr['symptom']}", today(), person,
               plant_id=pr["plant_id"], before=before)


def close_problem(con, problem_id, person=""):
    pr = db.one(con, "SELECT * FROM problems WHERE id=? AND closed IS NULL", problem_id)
    if not pr:
        raise UserError("Dieses Problem ist schon abgeschlossen.")
    db.update(con, "problems", problem_id, {"closed": today().isoformat(), "next_due": None})
    if not db.one(con, "SELECT 1 FROM problems WHERE plant_id=? AND closed IS NULL", pr["plant_id"]):
        db.update(con, "plants", pr["plant_id"], {"status": "gesund"})
    log(con, "problem", f"Gelöst: {pr['symptom']}", today(), person, plant_id=pr["plant_id"])


# ---------- overviews ----------

def pause_of(p, day):
    return care.feed_pause(day, p["status"], parse(p["repotted_on"]), parse(p["acquired_on"]))


def today_view(con, day=None):
    day = day or today()
    iso, soon = day.isoformat(), (day + timedelta(days=2)).isoformat()
    by_id = {p["id"]: p for p in plants(con)}
    awake = {i: p for i, p in by_id.items() if not care.is_dormant(p["water_winter"], day)}
    water = [p for p in awake.values() if p["next_check"] <= iso]
    due_ids = {p["id"] for p in water}
    yesterday = (day - timedelta(days=1)).isoformat()
    tasks = []
    for t in map(dict, db.rows(con, "SELECT * FROM tasks WHERE active=1 AND next_due<=? ORDER BY next_due", soon)):
        p = awake.get(t["plant_id"])
        if t["plant_id"] is None:
            if by_id and t["next_due"] <= iso:
                tasks.append({**t, "plant": None})
            continue
        if not p or t["next_due"] > (soon if p["id"] in due_ids else iso):
            continue
        if t["kind"] == "duengen":
            moist = p["id"] in due_ids or (p["last_watered"] or "") >= yesterday
            if not moist or pause_of(p, day):
                continue  # never feed dry soil, new, sick or freshly repotted plants
        tasks.append({**t, "plant": p})
    problems = [dict(r) for r in db.rows(
        con, "SELECT r.*, p.name, p.photo, c.icon, c.key AS cat_key FROM problems r JOIN plants p ON p.id=r.plant_id "
             "JOIN categories c ON c.id=p.category_id "
             "WHERE r.closed IS NULL AND r.next_due<=? AND p.archived_on IS NULL", iso)]
    done = [dict(r) for r in db.rows(
        con, "SELECT e.*, p.name FROM events e LEFT JOIN plants p ON p.id=e.plant_id WHERE e.before IS NOT NULL "
             "AND substr(e.created_at,1,10)=? AND e.kind<>'wetter' ORDER BY e.id DESC LIMIT 40",
        today().isoformat())]
    groups = {}
    for p in water:
        groups.setdefault(p["room"] or p["place"] or "Ohne Platz", []).append(p)
    return dict(day=day, water=groups, water_count=len(water), tasks=tasks, problems=problems, done=done,
                total=len(by_id))


def reminder_text(view):
    """One summary a day, or None when nothing is due."""
    parts, names = [], [p["name"] for g in view["water"].values() for p in g]
    if names:
        shown = ", ".join(names[:6]) + (f" und {len(names) - 6} weitere" if len(names) > 6 else "")
        parts.append(f"{len(names)} {'Pflanze' if len(names) == 1 else 'Pflanzen'} prüfen: {shown}")
    kinds = {}
    for t in view["tasks"]:
        label = t["title"].split(":")[0]
        kinds.setdefault(label, []).append(t["plant"]["name"] if t["plant"] else "")
    for label, who in kinds.items():
        who = [w for w in who if w]
        parts.append(f"{label}: {', '.join(who[:4])}{' …' if len(who) > 4 else ''}" if who else label)
    for r in view["problems"]:
        parts.append(f"Behandlung wiederholen: {r['name']}")
    return "\n".join(parts) or None


def tips_for(p, day=None):
    """Matching tips, most specific first."""
    day = day or today()
    recent = lambda text, n: bool(parse(text)) and timedelta(0) <= day - parse(text) <= timedelta(days=n)
    facts = {
        "outdoor": bool(p["outdoor"]), "indoor": p["place"] is not None and not p["outdoor"],
        "heater": bool(p["heater"]), "sunny": not p["outdoor"] and (p["light"] or 0) >= 5,
        "repotted": recent(p["repotted_on"], 14), "new": recent(p["acquired_on"], 14),
        "streak": p["moist_streak"] >= 3, "limit": bool(p["at_limit"]), "nodrain": not p["drainage"]}
    events = ("repotted", "new", "streak", "limit", "nodrain")
    month = where.current.northern_month(day.month)
    found = []
    for t in TIPS:
        if "cats" in t and p["cat_key"] not in t["cats"] or p["cat_key"] in t.get("no", ()):
            continue
        if "countries" in t and where.current.country not in t["countries"]:
            continue
        if "months" in t and (where.current.tropical or month not in t["months"]) or "when" in t and not facts[t["when"]]:
            continue
        found.append((0 if t.get("when") in events else 1 if "months" in t else 2, t["text"]))
    return [text for _, text in sorted(found, key=lambda x: x[0])]


def tip_of_the_day(all_plants, day=None):
    day = day or today()
    seen = {}
    for p in all_plants:
        for text in tips_for(p, day):
            seen.setdefault(text, p)
    if not seen:
        return None
    text = list(seen)[day.toordinal() * 7 % len(seen)]
    return {"text": text, "plant": seen[text]}


# ---------- light and places ----------

def light_profile(pl):
    """Light of a place for each month.

    A level chosen by hand counts for the growing months; the darker months get one level less.
    """
    months = sun.profile(where.current.lat, pl["window"], pl["distance_cm"], pl["curtain"], pl["outdoor"],
                         pl["covered"], pl["view"], pl["lamp_hours"], pl["large_window"])
    if pl["light_auto"]:
        return months
    lamp_only = not pl["outdoor"] and pl["window"] == "-"
    return [{**m, "level": pl["light"] if m["summer"] or lamp_only else max(1, pl["light"] - 1)} for m in months]


def refresh_light(con):
    """Estimates all automatic light levels again, for example after the location changed."""
    for pl in db.rows(con, "SELECT * FROM places WHERE light_auto=1"):
        db.update(con, "places", pl["id"], {"light": sun.main_level(light_profile(pl))})


def _place_fit(needs, pl):
    return care.fit(needs, light_profile(pl), bool(pl["outdoor"]), pl["min_temp"], bool(pl["heater"]))


def places_with_count(con):
    return [dict(r) for r in db.rows(
        con, "SELECT l.*, (SELECT count(*) FROM plants p WHERE p.place_id=l.id AND p.archived_on IS NULL) AS used "
             "FROM places l ORDER BY l.outdoor, l.room, l.name")]


def is_full(pl):
    return pl["capacity"] is not None and pl["used"] >= pl["capacity"]


def spot_check(con, p):
    """Problems of the current spot, and better known places when there are any."""
    pl = db.one(con, "SELECT * FROM places WHERE id=?", p["place_id"]) if p["place_id"] else None
    if not pl:
        return [], []
    cost, issues = _place_fit(p, pl)
    if not issues:
        return [], []
    better = [r for r in places_with_count(con)
              if r["outdoor"] == pl["outdoor"] and not is_full(r) and _place_fit(p, r)[0] == 0]
    return issues, better[:3]


CATS = {c["key"]: c for c in CATEGORIES}
OUTSIDE = {"mediterran", "balkon", "winterhart", "kraeuter"}  # may live outside in the growing season
NOT_INSIDE = {"balkon", "winterhart", "mediterran"}


def belongs(cat_key, outdoor):
    if cat_key is None:
        return True  # own category: nothing is known, so nothing is ruled out
    return cat_key in OUTSIDE if outdoor else cat_key not in NOT_INSIDE


def rank_places(con, category_id, species="", botanical=""):
    """All places for a new plant, the best first, each with a short reason."""
    c = db.one(con, "SELECT * FROM categories WHERE id=?", category_id)
    if not c:
        raise UserError("Bitte eine Kategorie wählen.")
    needs = {**template(c, match_species(species, botanical)), "cat_key": c["key"]}
    out = []
    for pl in places_with_count(con):
        cost, issues = _place_fit(needs, pl)
        if not belongs(c["key"], pl["outdoor"]):
            cost, issues = cost + 3, ["Diese Pflanze gehört eher nach " + ("drinnen." if pl["outdoor"] else "draussen.")]
        elif is_full(pl):
            cost, issues = cost + 3, ["Hier ist schon alles belegt."]
        out.append({"id": pl["id"], "name": pl["name"], "room": pl["room"], "outdoor": bool(pl["outdoor"]),
                    "cost": cost, "good": cost == 0,
                    "reason": issues[0] if issues else f"Passt gut: {care.LIGHT_LABELS[pl['light']]}."})
    return sorted(out, key=lambda x: x["cost"])


def fits_here(con, pl, ideas=6):
    """Own plants that would be better off here, and species from the list that suit the place."""
    everyone = plants(con)
    places = {r["id"]: r for r in places_with_count(con)}
    own = []
    for p in everyone:
        if p["place_id"] == pl["id"] or not belongs(p["cat_key"], pl["outdoor"]) or _place_fit(p, pl)[0] > 0:
            continue
        now_at = places.get(p["place_id"])
        if not now_at or now_at["outdoor"] == pl["outdoor"] and _place_fit(p, now_at)[0] > 0:
            own.append(p)
    have = {p["botanical"].lower() for p in everyone if p["botanical"]}
    main = sun.main_level(light_profile(pl))
    found = []
    for s in SPECIES:
        if s["botanical"].lower() in have or not belongs(s["category"], pl["outdoor"]):
            continue
        needs = {**template(CATS[s["category"]], s), "cat_key": s["category"]}
        if _place_fit(needs, pl)[0] == 0:
            off = abs((needs["light_min"] + needs["light_max"]) / 2 - main)
            # A fixed shuffle per place, so that places do not all show the same plants.
            mix = zlib.crc32(f"{pl['id']}{s['botanical']}".encode()) % 1000 / 1000
            found.append((off + mix + (0 if s["name"] in COMMON else 5), s))
    picked, per_cat = [], {}
    for _, s in sorted(found, key=lambda x: x[0]):
        if per_cat.get(s["category"], 0) < 2:
            per_cat[s["category"]] = per_cat.get(s["category"], 0) + 1
            picked.append(s)
    return own, picked[:ideas]


REST_AFTER_MOVE = 60  # days


def suggestions(con, limit=3):
    """At most three moves or swaps that clearly help one plant and make none worse."""
    day = today()
    places = {pl["id"]: pl for pl in places_with_count(con)}
    dismissed = {r["key"] for r in db.rows(con, "SELECT key FROM dismissed")}
    profiles = {}

    def cost(p, pid):
        if (p["id"], pid) not in profiles:
            profiles[p["id"], pid] = _place_fit(p, places[pid])[0]
        return profiles[p["id"], pid]

    def movable(p):
        rest = parse(p["moved_on"]) or parse(p["acquired_on"])
        return p["place_id"] in places and p["status"] != "krank" and \
            not (rest and (day - rest).days < REST_AFTER_MOVE)

    free = [p for p in plants(con) if movable(p)]
    options = []
    for p in free:
        here = cost(p, p["place_id"])
        if here == 0:
            continue
        for pl in places.values():
            # Without a given number, a place is assumed to have room for one more plant.
            if pl["id"] != p["place_id"] and pl["outdoor"] == places[p["place_id"]]["outdoor"] \
                    and not is_full(pl) and here - cost(p, pl["id"]) >= 1:
                options.append((here - cost(p, pl["id"]), 1, f"{p['id']}-{pl['id']}", p, pl, None))
        for q in free:
            if q["place_id"] == p["place_id"] or q["outdoor"] != p["outdoor"]:
                continue
            gain_p, gain_q = here - cost(p, q["place_id"]), cost(q, q["place_id"]) - cost(q, p["place_id"])
            if gain_p >= 1 and gain_q >= 0:
                if f"{q['id']}-{p['place_id']}" in dismissed:
                    continue
                key = f"{p['id']}-{q['place_id']}"
                options.append((gain_p + gain_q, 0, key, p, places[q["place_id"]], q))
    out, used_plants, used_places = [], set(), set()
    for gain, _, key, p, pl, q in sorted(options, key=lambda o: (-o[0], -o[1], o[2])):
        ids = {p["id"]} | ({q["id"]} if q else set())
        if key in dismissed or ids & used_plants or pl["id"] in used_places:
            continue
        used_plants |= ids
        used_places.add(pl["id"])
        out.append({"key": key, "plant": p, "place": pl, "swap": q,
                    "reason": _place_fit(p, places[p["place_id"]])[1][0]})
        if len(out) == limit:
            break
    return out


def set_location(con, town: dict):
    """New home: seasons, months of care tasks and light follow the place on earth."""
    old = where.current
    db.put(con, "town", json.dumps(town))
    db.put(con, "weather", "")
    where.load(town)
    new = where.current
    if (old.lat < 0) != (new.lat < 0):
        def shift(text):
            return ",".join(str(m) for m in sorted((m + 5) % 12 + 1 for m in care.month_list(text)))
        for c in db.rows(con, "SELECT * FROM categories"):
            db.update(con, "categories", c["id"], {k: shift(c[k]) for k in ("feed_months", "repot_months", "prune_months")})
        for t in db.rows(con, "SELECT * FROM tasks WHERE kind IN ('duengen','umtopfen','schneiden')"):
            db.update(con, "tasks", t["id"], {"months": shift(t["months"])})
    if old.tropical != new.tropical:
        for t in db.rows(con, "SELECT t.id, c.feed_months FROM tasks t JOIN plants p ON p.id=t.plant_id "
                              "JOIN categories c ON c.id=p.category_id WHERE t.kind='duengen'"):
            db.update(con, "tasks", t["id"], {"months": "" if new.tropical else t["feed_months"]})
    if (old.lat < 0) != (new.lat < 0) or old.tropical != new.tropical:
        for t in db.rows(con, "SELECT * FROM tasks WHERE kind IN ('duengen','umtopfen','schneiden')"):
            due = care.next_in_months(max(parse(t["next_due"]), today()), care.month_list(t["months"]))
            db.update(con, "tasks", t["id"], {"next_due": due.isoformat()})
    refresh_light(con)


def wakes_on(day=None):
    """First day after the winter break of seasonal plants."""
    day = day or today()
    for n in range(366):
        if not care.is_dormant(None, day + timedelta(days=n)):
            return day + timedelta(days=n)
    return day


def ai_question(p, events, day=None):
    day = day or today()
    lines = [f"Ich brauche Rat zu meiner Pflanze «{p['name']}».",
             f"- Art: {p['species'] or 'unbekannt'} {('(' + p['botanical'] + ')') if p['botanical'] else ''}".rstrip(),
             f"- Gruppe: {p['category']}",
             f"- Standort: {'draussen' if p['outdoor'] else 'drinnen'}, "
             f"{care.LIGHT_LABELS.get(p['light'], 'Licht unbekannt')}"
             f"{', Heizkörper in der Nähe' if p['heater'] else ''}",
             f"- Topf: {f'{p['pot_cm']:g} cm, ' if p['pot_cm'] else ''}{p['pot_material']}, "
             f"{'mit' if p['drainage'] else 'ohne'} Abflussloch",
             f"- Giessen: etwa alle {interval_now(p, day)} Tage, zuletzt {p['last_watered'] or 'unbekannt'}",
             f"- Umgetopft: {p['repotted_on'] or 'unbekannt'}", f"- Datum heute: {day.isoformat()}, Ort: {where.current.name or 'unbekannt'}"]
    if events:
        lines.append("- Letzte Einträge: " + "; ".join(f"{e['day']} {e['title']}" for e in events[:8]))
    lines += ["", "Meine Frage: ", "",
              "Antworte kurz auf Deutsch, nenne die wahrscheinlichste Ursache zuerst und sag, wenn du unsicher bist."]
    return "\n".join(lines)


def planned_checks(p, start: date, end: date):
    """Expected check days in a period, assuming the plant is watered each time."""
    d = max(parse(p["next_check"]), start)
    out = []
    while d <= end:
        if care.is_dormant(p["water_winter"], d):
            d += timedelta(days=1)
            continue
        out.append(d)
        d += timedelta(days=interval_now(p, d))
    return out


def agenda(con, start: date, days=30):
    """Forecast per day: plants to check and tasks, repeated until the end of the period."""
    end = start + timedelta(days=days)
    out = {}
    slot = lambda d: out.setdefault(d, {"water": [], "tasks": []})
    ids = {p["id"]: p for p in plants(con)}
    for p in ids.values():
        for d in planned_checks(p, start, end):
            slot(d)["water"].append(p)
    for t in db.rows(con, "SELECT * FROM tasks WHERE active=1 AND next_due<=? ORDER BY next_due", end.isoformat()):
        p = ids.get(t["plant_id"])
        if t["plant_id"] and not p:
            continue  # archived
        d = max(parse(t["next_due"]), start)
        while d <= end:
            if not p or not care.is_dormant(p["water_winter"], d):
                slot(d)["tasks"].append({**dict(t), "plant": p})
            d = care.next_task_due(d, t["interval_days"], care.month_list(t["months"]))
    return sorted(out.items())


def history(con, start: date, end: date):
    """What was entered per day: watered plants, and everything else as short lines."""
    out = {}
    for e in db.rows(con, "SELECT e.day, e.kind, e.title, e.person, p.id, p.name, p.photo, c.icon, c.key AS cat_key "
                          "FROM events e LEFT JOIN plants p ON p.id=e.plant_id "
                          "LEFT JOIN categories c ON c.id=p.category_id WHERE e.day BETWEEN ? AND ? "
                          "AND e.kind NOT IN ('wetter','verschoben') ORDER BY e.id", start.isoformat(), end.isoformat()):
        if e["title"] == ANSWERS["later"]:
            continue
        day = out.setdefault(parse(e["day"]), {"watered": [], "other": []})
        watered = e["kind"] == "giessen" and e["title"] != ANSWERS["moist"]
        if watered and any(w["id"] == e["id"] for w in day["watered"]):
            continue
        day["watered" if watered else "other"].append(dict(e))
    return out


def active_trip(con, day=None):
    iso = (day or today()).isoformat()
    return db.one(con, "SELECT * FROM trips WHERE start<=? AND end>=?", iso, iso)


# ---------- weather ----------

def apply_weather(con, day=None):
    """Moves check dates of outside plants after rain, frost or in heat."""
    day = day or today()
    days = (db.get_json(con, "weather") or {}).get("days", {})
    current = days.get(day.isoformat())
    if not current:
        return 0
    past = days.get((day - timedelta(days=1)).isoformat()) or {}
    rain = max(current.get("rain") or 0, past.get("rain") or 0)
    moved = 0
    for p in plants(con):
        if not p["outdoor"] or care.is_dormant(p["water_winter"], day):
            continue
        shift = care.weather_shift(parse(p["next_check"]), parse(p["last_watered"]), day,
                                   bool(p["covered"]), rain, current.get("max"))
        if shift:
            before = {"plant": _state(p)}
            db.update(con, "plants", p["id"], {"next_check": shift[0].isoformat()})
            log(con, "wetter", f"Prüfung verschoben: {shift[1]}", day, plant_id=p["id"], before=before)
            moved += 1
    return moved


def frost_alert(con, day=None):
    """Plants outside that would get too cold tonight. Repeats for the same plants only after 3 days."""
    day = day or today()
    days = (db.get_json(con, "weather") or {}).get("days", {})
    low = (days.get((day + timedelta(days=1)).isoformat()) or {}).get("min")
    if low is None:
        return None
    risk = [p for p in plants(con) if p["outdoor"] and p["min_temp"] is not None and low <= p["min_temp"]
            and not care.is_dormant(p["water_winter"], day)]
    if not risk:
        return None
    ids = [p["id"] for p in risk]
    last = db.get_json(con, "frost_sent") or {}
    if last and set(ids) <= set(last["ids"]) and day - parse(last["day"]) < timedelta(days=3):
        return None
    db.put(con, "frost_sent", json.dumps({"day": day.isoformat(), "ids": ids}))
    return f"Bis {low:.0f} °C heute Nacht. Schützen oder reinholen: " + ", ".join(p["name"] for p in risk)
