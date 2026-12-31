"""Web routes. Pages are rendered on the server; forms answer with a redirect."""
import json
import logging
import re
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from fastapi import Depends, FastAPI, File, Form, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.background import BackgroundTask

from . import auth, backup, care, db, jobs, online, photos, sun, where
from . import services as sv
from .catalog import SPECIES, match_species
from .clock import now, parse, today

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)  # its log lines would contain API keys
HERE = Path(__file__).parent
MONTH_NAMES = care.MONTHS
MONTHS = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]
DAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
MATERIALS = {"kunststoff": "Kunststoff", "keramik": "Glasierte Keramik", "ton": "Unglasierter Ton", "sonstiges": "Sonstiges"}
WINDOWS = {"N": "Nord", "NO": "Nordost", "O": "Ost", "SO": "Südost", "S": "Süd", "SW": "Südwest", "W": "West",
           "NW": "Nordwest", "-": "ohne"}
VIEWS = {0: "Frei", 1: "Teilweise verdeckt", 2: "Stark verdeckt"}
READINGS = {"bodenfeuchte": "%", "temperatur": "°C", "luftfeuchte": "%", "licht": "lx"}


@asynccontextmanager
async def lifespan(_):
    db.init()
    jobs.start()
    yield
    jobs.stop()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")


# ---------- template helpers ----------

def as_date(d):
    return parse(d) if isinstance(d, str) else d


def f_day(d):
    d = as_date(d)
    return f"{d.day}. {MONTHS[d.month - 1]}{'' if d.year == today().year else ' ' + str(d.year)}" if d else "–"


def f_rel(d):
    d = as_date(d)
    if not d:
        return "–"
    n = (d - today()).days
    if n in (-1, 0, 1):
        return {-1: "gestern", 0: "heute", 1: "morgen"}[n]
    return f"in {n} Tagen" if n > 0 else f"vor {-n} Tagen"


def f_num(v):
    return "" if v is None else f"{v:g}"


def soil_test(rule):
    """Turns a watering rule into a short instruction and the share of soil that should be dry."""
    text = rule.lower()
    cm = re.search(r"obersten ([\d–-]+) cm", text)
    if "nie austrocknen" in text:
        return {"dry": 0, "text": "Soll immer nass sein"}
    if "silbrig" in text:
        return {"dry": 0.5, "text": "Wurzeln silbrig? Dann tauchen"}
    if "ganz" in text and "trocken" in text:
        return {"dry": 1, "text": "Topf anheben: leicht heisst trocken"}
    if "zwei drittel" in text:
        return {"dry": 0.66, "text": "Tief fühlen, zum Beispiel mit einem Holzstab"}
    if cm:
        return {"dry": 0.32, "text": f"{cm[1]} cm tief fühlen"}
    if "oberfläche" in text:
        return {"dry": 0.12, "text": "Oberfläche antippen"}
    return {"dry": None, "text": rule}


def level(p):
    """Rough water level in percent: how much of the time until the next check is left."""
    left = (as_date(p["next_check"]) - today()).days
    return max(6, min(100, round(100 * left / sv.interval_now(p))))


def f_months(text):
    return ", ".join(MONTHS[m - 1] for m in care.month_list(text)) or "ganzes Jahr"


templates.env.filters.update(day=f_day, rel=f_rel, num=f_num, months=f_months,
                             upfirst=lambda t: t[:1].upper() + t[1:],
                             weekday=lambda d: DAYS[as_date(d).weekday()])
templates.env.globals.update(MATERIALS=MATERIALS, WINDOWS=WINDOWS, VIEWS=VIEWS, LIGHT=care.LIGHT_LABELS, MONTHS=MONTHS, MONTH_NAMES=MONTH_NAMES, season=care.season,
                             READINGS=READINGS, today=today, interval_now=sv.interval_now,
                             soil_test=soil_test, level=level, DAYS=DAYS,
                             version=int((HERE / "static/style.css").stat().st_mtime))


def page(request, name, con=None, status=200, **ctx):
    ctx.setdefault("nav", "")
    ctx["person"] = person_of(request)
    flash = unquote(request.cookies.get("flash", ""))
    ctx["flash"], ctx["flash_error"] = flash.lstrip("!"), flash.startswith("!")
    undo_id = request.cookies.get("undo", "")
    ctx["undo_id"] = undo_id if flash and undo_id.isdigit() else ""
    if con is not None:
        ctx["people"] = people(con)
    response = templates.TemplateResponse(request, name, ctx, status_code=status)
    if flash:
        response.delete_cookie("flash")
        response.delete_cookie("undo")
    return response


# ---------- access ----------

def people(con):
    return [dict(r) for r in db.rows(con, "SELECT id, name FROM people ORDER BY id")]


def find_person(request, everyone):
    """The person this device belongs to. With only one person there is nothing to choose."""
    if len(everyone) == 1:
        return everyone[0]
    saved = unquote(request.cookies.get(auth.PERSON, ""))
    # Older versions stored the name instead of the id.
    return next((p for p in everyone if saved in (f"id-{p['id']}", p["name"])), None)


def person_of(request):
    p = getattr(request.state, "person", None)
    return p["name"] if p else ""


def remember_person(response, person_id):
    response.set_cookie(auth.PERSON, f"id-{person_id}", max_age=auth.YEAR, samesite="lax")


def clean_name(con, name, own_id=None):
    name = " ".join(name.split())[:40]
    if not name:
        raise sv.UserError("Bitte einen Namen eingeben.")
    if any(p["name"].casefold() == name.casefold() and p["id"] != own_id for p in people(con)):
        raise sv.UserError(f"{name} gibt es schon.")
    return name


def con_dep():
    with db.session() as con:
        yield con


# "function" scope commits before the answer is sent, so the page that follows sees the change.
CON = Depends(con_dep, scope="function")
OPEN = ("/static/", "/login", "/einrichten", "/health")


@app.middleware("http")
async def guard(request: Request, call_next):
    path = request.url.path
    if request.method == "POST":
        # Forms may only come from this site itself.
        origin = request.headers.get("origin")
        if origin and urlsplit(origin).netloc != request.headers.get("host"):
            return HTMLResponse("Anfrage von fremder Seite abgelehnt.", 403)
    if not path.startswith(OPEN):
        with db.session() as con:
            if not db.get(con, "password"):
                return RedirectResponse("/einrichten", 303)
            if not auth.valid(con, request.cookies.get(auth.COOKIE)):
                return RedirectResponse("/login", 303)
            everyone = people(con)
            request.state.person = find_person(request, everyone)
            has_town = bool(db.get(con, "town"))
        # At least one person is needed. Only hubs set up with an older version can have none.
        if not everyone and not path.startswith(("/personen", "/logout")):
            return RedirectResponse("/personen", 303)
        if everyone and not has_town and not path.startswith(("/ort", "/personen", "/logout")):
            return RedirectResponse("/ort", 303)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Content-Security-Policy"] = \
        "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; form-action 'self'"
    if not path.startswith(("/static/", "/foto/")):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(sv.UserError)
@app.exception_handler(online.OnlineError)
@app.exception_handler(photos.BadPhoto)
async def user_error(request, exc):
    return back(request, str(exc), error=True)


@app.exception_handler(404)
async def not_found(request, exc):
    if "text/html" in request.headers.get("accept", "") and request.method == "GET":
        return back(request, "Diese Seite gibt es nicht.", "/", error=True)
    return HTMLResponse("Nicht gefunden", 404)


def back(request, message="", to=None, error=False, undo=None):
    """Returns to `to` or the page the form came from, with a short message."""
    ref = urlsplit(request.headers.get("referer", ""))
    target = to or (ref.path + ("?" + ref.query if ref.query else "") if ref.path else "/")
    if not target.startswith("/") or target.startswith("//"):
        target = "/"
    response = RedirectResponse(target, 303)
    if message:
        response.set_cookie("flash", quote(("!" if error else "") + message), max_age=20, samesite="lax")
        if undo:  # adds an undo button to the message
            response.set_cookie("undo", str(undo), max_age=20, samesite="lax")
    return response


def number(text, name, low=0.0, high=1e6):
    if text is None or not str(text).strip():
        return None
    try:
        v = float(str(text).replace(",", "."))
    except ValueError:
        raise sv.UserError(f"{name}: bitte eine Zahl eingeben.") from None
    if not low <= v <= high:
        raise sv.UserError(f"{name}: bitte einen Wert zwischen {low:g} und {high:g} eingeben.")
    return v


def whole(text, name, low=0, high=10**6):
    v = number(text, name, low, high)
    return None if v is None else round(v)


def day_or_none(text, name="Datum"):
    if text and not parse(text):
        raise sv.UserError(f"{name} ist ungültig.")
    return parse(text)


def past_day(text, name):
    d = day_or_none(text, name)
    if d and d > today():
        raise sv.UserError(f"{name} liegt in der Zukunft.")
    return d


def months_field(values):
    found = sorted({int(v) for v in values if v.isdigit() and 1 <= int(v) <= 12})
    return "" if len(found) == 12 else ",".join(map(str, found))


async def read_photo(upload: UploadFile | None):
    if not upload or not upload.filename:
        return None
    return await upload.read(photos.MAX_BYTES + 1)


@app.get("/health")
def health(con=CON):
    con.execute("SELECT 1")
    return {"ok": True}


@app.get("/einrichten")
def setup_page(request: Request, con=CON):
    if db.get(con, "password"):
        return RedirectResponse("/", 303)
    return page(request, "setup.html", con)


@app.post("/einrichten")
def setup(request: Request, password: str = Form(), names: list[str] = Form(default=[]),
          who: str = Form(""), con=CON):
    if db.get(con, "password"):
        return RedirectResponse("/login", 303)
    if len(password) < 8:
        raise sv.UserError("Das Passwort braucht mindestens 8 Zeichen.")
    known = people(con)  # not empty after a password reset
    if not known:
        for n in names:
            if n.strip():
                db.insert(con, "people", {"name": clean_name(con, n)})
        if not people(con):
            raise sv.UserError("Bitte mindestens einen Namen eingeben.")
    auth.set_password(con, password)
    con.commit()
    response = back(request, "Das neue Passwort gilt." if known else "Willkommen! Jetzt fehlt nur noch euer Ort.", "/")
    response.set_cookie(auth.COOKIE, auth.make_token(con), max_age=auth.YEAR, httponly=True, samesite="lax")
    if not known:
        who = str(people(con)[0]["id"])  # the first name is the person holding the phone
    if any(str(p["id"]) == who for p in people(con)):
        remember_person(response, who)
    return response


@app.get("/login")
def login_page(request: Request, con=CON):
    return page(request, "login.html", con)


@app.post("/login")
def login(request: Request, password: str = Form(), who: str = Form(""), con=CON):
    address = request.client.host if request.client else "?"
    if auth.blocked(address):
        raise sv.UserError("Zu viele Versuche. Bitte 5 Minuten warten.")
    if not auth.verify(con, password):
        auth.failed(address)
        raise sv.UserError("Das Passwort stimmt nicht.")
    response = RedirectResponse("/", 303)
    response.set_cookie(auth.COOKIE, auth.make_token(con), max_age=auth.YEAR, httponly=True, samesite="lax")
    if any(str(p["id"]) == who for p in people(con)):
        remember_person(response, who)
    return response


@app.post("/logout")
def logout():
    response = RedirectResponse("/login", 303)
    response.delete_cookie(auth.COOKIE)
    return response


# ---------- today ----------

@app.get("/")
def today_page(request: Request, con=CON):
    view = sv.today_view(con)
    weather = (db.get_json(con, "weather") or {}).get("days", {})
    outside = db.one(con, "SELECT 1 FROM plants p JOIN places l ON l.id=p.place_id "
                          "WHERE l.outdoor=1 AND p.archived_on IS NULL")
    alive = sv.plants(con)
    ahead = sorted((p for p in alive if p["next_check"] > today().isoformat()
                    and not care.is_dormant(p["water_winter"], today())), key=lambda p: p["next_check"])[:4]
    plan = dict(sv.agenda(con, today(), 6))
    week = [{"day": d, **plan.get(d, {"water": [], "tasks": []})}
            for d in (today() + timedelta(days=n) for n in range(7))]
    return page(request, "today.html", con, nav="today", v=view, tip=sv.tip_of_the_day(alive), ahead=ahead, week=week,
                weather=weather.get(today().isoformat()) if outside else None,
                places=db.one(con, "SELECT count(*) FROM places")[0],
                backup_error=db.get(con, "backup_error"))


@app.post("/pflanzen/{pid}/giessen")
def water(request: Request, pid: int, answer: str = Form(), day: str = Form(""), note: str = Form(""),
          con=CON):
    entry = sv.check(con, pid, answer, past_day(day, "Datum"), person_of(request), note.strip())
    p = sv.plant(con, pid)
    return back(request, f"{p['name']}: {sv.ANSWERS[answer]}. Nächste Prüfung {f_rel(p['next_check'])}.",
                undo=entry)


@app.post("/raum-giessen")
def water_room(request: Request, ids: list[int] = Form(default=[]), con=CON):
    if not ids:
        raise sv.UserError("Bitte mindestens eine Pflanze anwählen.")
    for pid in dict.fromkeys(ids):
        sv.check(con, pid, "ok", person=person_of(request))
    return back(request, f"{len(set(ids))} Pflanzen als gegossen eingetragen.")


@app.post("/aufgaben/{tid}")
def task_action(request: Request, tid: int, action: str = Form(), con=CON):
    entry = sv.finish_task(con, tid, action, person=person_of(request))
    t = db.one(con, "SELECT title, next_due FROM tasks WHERE id=?", tid)
    return back(request, f"{t['title'].split(':')[0]}: wieder {f_rel(t['next_due'])}.", undo=entry)


@app.post("/rueckgaengig/{eid}")
def undo(request: Request, eid: int, con=CON):
    sv.undo(con, eid)
    return back(request, "Rückgängig gemacht.")


# ---------- plants ----------

@app.get("/pflanzen")
def plant_list(request: Request, archiv: int = 0, con=CON):
    items = sv.plants(con, archived=bool(archiv))
    dormant = {p["id"] for p in items if care.is_dormant(p["water_winter"], today())}
    return page(request, "plants.html", con, nav="plants", items=items, archived=bool(archiv), dormant=dormant,
                rooms=list(dict.fromkeys(p["room"] or p["place"] for p in items if p["place"])))


def form_lists(con):
    return dict(categories=[dict(r) for r in db.rows(con, "SELECT * FROM categories ORDER BY sort, id")],
                places=db.rows(con, "SELECT * FROM places ORDER BY outdoor, room, name"),
                products=db.rows(con, "SELECT * FROM products ORDER BY name"),
                species=[{k: s[k] for k in ("name", "botanical", "category", "aliases")} for s in SPECIES])


@app.get("/pflanzen/neu")
def new_plant(request: Request, con=CON):
    return page(request, "plant_new.html", con, nav="new", can_identify=bool(db.get(con, "plantnet_key")),
                **form_lists(con))


@app.post("/erkennen")
async def identify(photo: UploadFile = File(), con=CON):
    key = db.get(con, "plantnet_key")
    if not key:
        return JSONResponse({"error": "Zuerst den Pl@ntNet-Schlüssel in den Einstellungen eintragen."})
    name = None
    try:
        name = await run_in_threadpool(photos.save, await read_photo(photo) or b"")
        hits = await run_in_threadpool(online.identify, key, photos.path(name).read_bytes())
    except (photos.BadPhoto, online.OnlineError) as e:
        return JSONResponse({"error": str(e)})
    finally:
        if name:
            photos.remove(name)
    for h in hits:
        known = match_species(botanical=h["botanical"])
        h["category"] = known["category"] if known else ""
        h["toxic"] = known["toxic"] if known else ""
        if known and known["botanical"].lower() == h["botanical"].lower():
            h["name"] = known["name"]
        h["name"] = h["name"] or (known["name"] if known else h["botanical"])
    return {"hits": hits}


@app.post("/pflanzen/neu")
async def create_plant(request: Request, con=CON):
    f = await request.form()
    text = lambda k: str(f.get(k) or "").strip()
    known = match_species(text("species"), text("botanical"))
    category = text("category_id")
    if not category.isdigit():
        raise sv.UserError("Bitte eine Kategorie wählen.")
    data = dict(name=text("name")[:80], species=text("species")[:80],
                botanical=(text("botanical") or (known["botanical"] if known else ""))[:80],
                category_id=int(category), place_id=whole(text("place_id"), "Platz"),
                pot_cm=number(text("pot_cm"), "Topf", 3, 200),
                pot_material=text("pot_material") if text("pot_material") in MATERIALS else "kunststoff",
                drainage=0 if text("no_drainage") else 1, toxic=known["toxic"] if known else "")
    acquired = past_day(text("acquired_on"), "Kaufdatum")
    if acquired:
        data["acquired_on"] = acquired.isoformat()
    raw = await read_photo(f.get("photo"))
    if raw:
        data["photo"] = photos.save(raw)
    try:
        pid = sv.create_plant(con, data, past_day(text("last_watered"), "Zuletzt gegossen"),
                              past_day(text("repotted_on"), "Zuletzt umgetopft"))
    except BaseException:
        if raw:
            photos.remove(data["photo"])
        raise
    if raw:
        db.insert(con, "photos", dict(plant_id=pid, file=data["photo"], day=today().isoformat(), note=""))
    return back(request, f"{data['name']} ist angelegt.", f"/pflanzen/{pid}")


@app.get("/pflanzen/{pid}")
def plant_page(request: Request, pid: int, con=CON):
    p = sv.plant(con, pid)
    events = [dict(r) for r in db.rows(con, "SELECT * FROM events WHERE plant_id=? ORDER BY day DESC, id DESC LIMIT 60", pid)]
    issues, better = sv.spot_check(con, p)
    return page(request, "plant.html", con, nav="plants", p=p, events=events, issues=issues, better=better,
                tasks=db.rows(con, "SELECT * FROM tasks WHERE plant_id=? AND active=1 ORDER BY next_due", pid),
                photos=db.rows(con, "SELECT * FROM photos WHERE plant_id=? ORDER BY day DESC, id DESC", pid),
                problems=db.rows(con, "SELECT * FROM problems WHERE plant_id=? ORDER BY closed IS NOT NULL, id DESC", pid),
                readings=db.rows(con, "SELECT * FROM readings WHERE plant_id=? ORDER BY id DESC LIMIT 6", pid),
                tips=sv.tips_for(p)[:4], pause=sv.pause_of(p, today()), question=sv.ai_question(p, events),
                dormant=care.is_dormant(p["water_winter"], today()), wakes=sv.wakes_on(),
                interval=sv.interval_now(p))


@app.get("/pflanzen/{pid}/bearbeiten")
def edit_plant(request: Request, pid: int, con=CON):
    return page(request, "plant_edit.html", con, nav="plants", p=sv.plant(con, pid),
                tasks=db.rows(con, "SELECT * FROM tasks WHERE plant_id=? ORDER BY id", pid), **form_lists(con))


@app.post("/pflanzen/{pid}/bearbeiten")
async def save_plant(request: Request, pid: int, con=CON):
    f = await request.form()
    text = lambda k: str(f.get(k) or "").strip()
    iso = lambda k, n: (lambda d: d.isoformat() if d else None)(past_day(text(k), n))
    known = match_species(text("species"), text("botanical"))
    values = dict(
        name=text("name")[:80], species=text("species")[:80],
        botanical=(text("botanical") or (known["botanical"] if known else ""))[:80],
        place_id=whole(text("place_id"), "Platz"), pot_cm=number(text("pot_cm"), "Topf", 3, 200),
        pot_material=text("pot_material") if text("pot_material") in MATERIALS else "kunststoff",
        drainage=0 if text("no_drainage") else 1, substrate=text("substrate"), rule=text("rule") or "Erde prüfen",
        amount=text("amount"), water_method=text("water_method"),
        product_id=whole(text("product_id"), "Dünger"),
        light_min=whole(text("light_min"), "Licht", 1, 5), light_max=whole(text("light_max"), "Licht", 1, 5),
        min_temp=number(text("min_temp"), "Mindesttemperatur", -40, 30),
        toxic=text("toxic") if text("toxic") in ("giftig", "ungiftig") else "", tags=text("tags")[:200],
        status=text("status") if text("status") in ("gesund", "krank") else "gesund",
        acquired_on=iso("acquired_on", "Kaufdatum"), acquired_from=text("acquired_from"),
        repotted_on=iso("repotted_on", "Umtopfdatum"), note=text("note"))
    summer = number(text("water_summer"), "Giessabstand", 1, 365)
    winter = number(text("water_winter"), "Giessabstand", 1, 365)
    sv.update_plant(con, pid, values, summer, winter)
    return back(request, "Gespeichert.", f"/pflanzen/{pid}")


@app.post("/pflanzen/{pid}/kategorie")
def set_category(request: Request, pid: int, category_id: int = Form(), con=CON):
    sv.change_category(con, pid, category_id)
    return back(request, "Startwerte neu gesetzt.", f"/pflanzen/{pid}")


@app.post("/pflanzen/{pid}/umtopfen")
def repot(request: Request, pid: int, pot_cm: str = Form(""), pot_material: str = Form("kunststoff"),
          substrate: str = Form(""), note: str = Form(""), day: str = Form(""), con=CON):
    sv.repot(con, pid, number(pot_cm, "Topf", 3, 200), pot_material if pot_material in MATERIALS else "kunststoff",
             substrate.strip(), note.strip(), past_day(day, "Datum"), person_of(request))
    return back(request, "Umgetopft. Düngen pausiert sechs Wochen.", f"/pflanzen/{pid}")


@app.post("/pflanzen/{pid}/notiz")
def add_note(request: Request, pid: int, note: str = Form(), day: str = Form(""), con=CON):
    if not note.strip():
        raise sv.UserError("Die Notiz ist leer.")
    sv.log(con, "notiz", note.strip()[:2000], past_day(day, "Datum") or today(), person_of(request),
           plant_id=sv.plant(con, pid)["id"])
    return back(request, "Notiz gespeichert.")


@app.post("/pflanzen/{pid}/foto")
async def add_photo(request: Request, pid: int, photo: UploadFile = File(), con=CON):
    sv.plant(con, pid)
    raw = await read_photo(photo)
    if not raw:
        raise sv.UserError("Bitte ein Foto auswählen.")
    name = photos.save(raw)
    db.insert(con, "photos", dict(plant_id=pid, file=name, day=today().isoformat(), note=""))
    db.update(con, "plants", pid, {"photo": name})
    return back(request, "Foto gespeichert.")


@app.post("/fotos/{photo_id}/{action}")
def photo_action(request: Request, photo_id: int, action: str, con=CON):
    ph = db.one(con, "SELECT * FROM photos WHERE id=?", photo_id)
    if not ph:
        raise sv.UserError("Dieses Foto gibt es nicht mehr.")
    if action == "titelbild":
        db.update(con, "plants", ph["plant_id"], {"photo": ph["file"]})
        return back(request, "Neues Titelbild gesetzt.")
    if action != "loeschen":
        raise sv.UserError("Unbekannte Aktion.")
    con.execute("DELETE FROM photos WHERE id=?", (photo_id,))
    newest = db.one(con, "SELECT file FROM photos WHERE plant_id=? ORDER BY day DESC, id DESC", ph["plant_id"])
    con.execute("UPDATE plants SET photo=? WHERE id=? AND photo=?",
                (newest["file"] if newest else None, ph["plant_id"], ph["file"]))
    con.commit()
    photos.remove(ph["file"])
    return back(request, "Foto gelöscht.")


@app.get("/foto/{name}")
def photo_file(name: str):
    if not re.fullmatch(r"(t_)?[0-9a-f]{20}\.jpg", name) or not photos.path(name).exists():
        return HTMLResponse("Nicht gefunden", 404)
    return FileResponse(photos.path(name), headers={"Cache-Control": "private, max-age=31536000, immutable"})


@app.post("/pflanzen/{pid}/problem")
def add_problem(request: Request, pid: int, symptom: str = Form(""), cause: str = Form(""),
                treatment: str = Form(""), repeat_days: str = Form(""), con=CON):
    sv.open_problem(con, pid, symptom.strip(), cause.strip(), treatment.strip(),
                    whole(repeat_days, "Wiederholen", 1, 90), person_of(request))
    return back(request, "Problem erfasst. Düngen pausiert, bis es gelöst ist.")


@app.post("/probleme/{rid}/{action}")
def problem_action(request: Request, rid: int, action: str, con=CON):
    if action == "behandelt":
        sv.treat_problem(con, rid, person_of(request))
        return back(request, "Behandlung eingetragen.")
    sv.close_problem(con, rid, person_of(request))
    return back(request, "Gelöst. Gut gemacht!")


@app.post("/pflanzen/{pid}/aufgabe")
def add_task(request: Request, pid: int, title: str = Form(""), interval_days: str = Form(""),
             months: list[str] = Form(default=[]), con=CON):
    days = whole(interval_days, "Abstand", 1, 3650)
    if not title.strip() or not days:
        raise sv.UserError("Bitte Titel und Abstand angeben.")
    m = months_field(months)
    due = care.next_in_months(today(), care.month_list(m))
    sv._add_task(con, sv.plant(con, pid)["id"], "eigene", title.strip()[:120], days, m, due, "")
    return back(request, "Aufgabe angelegt.")


@app.post("/aufgaben/{tid}/bearbeiten")
def edit_task(request: Request, tid: int, interval_days: str = Form(""), next_due: str = Form(""),
              months: list[str] = Form(default=[]), active: str = Form(""), con=CON):
    t = db.one(con, "SELECT * FROM tasks WHERE id=?", tid)
    days, due = whole(interval_days, "Abstand", 1, 3650), day_or_none(next_due)
    if not t or not days or not due:
        raise sv.UserError("Bitte Abstand und Datum angeben.")
    db.update(con, "tasks", tid, dict(interval_days=days, months=months_field(months), next_due=due.isoformat(),
                                      active=1 if active else 0))
    return back(request, "Aufgabe gespeichert.")


@app.post("/aufgaben/{tid}/loeschen")
def delete_task(request: Request, tid: int, con=CON):
    con.execute("DELETE FROM tasks WHERE id=? AND kind='eigene'", (tid,))
    return back(request, "Aufgabe gelöscht.")


@app.post("/pflanzen/{pid}/messwert")
def add_reading(request: Request, pid: int, kind: str = Form(), value: str = Form(""), con=CON):
    v = number(value, "Messwert", -50, 200000)
    if kind not in READINGS or v is None:
        raise sv.UserError("Bitte einen Messwert eingeben.")
    db.insert(con, "readings", dict(plant_id=sv.plant(con, pid)["id"], kind=kind, value=v, unit=READINGS[kind],
                                    at=now().isoformat(timespec="minutes"), source="manuell"))
    return back(request, "Messwert gespeichert.")


@app.post("/pflanzen/{pid}/archiv")
def archive(request: Request, pid: int, reason: str = Form(""), restore: str = Form(""), con=CON):
    p = sv.plant(con, pid)
    if restore:
        db.update(con, "plants", pid, dict(archived_on=None, archive_reason=None, next_check=today().isoformat()))
        return back(request, f"{p['name']} ist wieder aktiv.")
    db.update(con, "plants", pid, dict(archived_on=today().isoformat(), archive_reason=reason.strip()))
    return back(request, f"{p['name']} ist im Archiv.", "/pflanzen")


@app.post("/pflanzen/{pid}/loeschen")
def delete_plant(request: Request, pid: int, con=CON):
    p = sv.plant(con, pid)
    if not p["archived_on"]:
        raise sv.UserError("Bitte die Pflanze zuerst ins Archiv legen.")
    files = [r["file"] for r in db.rows(con, "SELECT file FROM photos WHERE plant_id=?", pid)]
    con.execute("DELETE FROM plants WHERE id=?", (pid,))
    con.commit()
    for name in files:
        photos.remove(name)
    return back(request, f"{p['name']} wurde endgültig gelöscht.", "/pflanzen?archiv=1")


# ---------- calendar and trips ----------

def add_months(first: date, n: int) -> date:
    y, m = divmod(first.year * 12 + first.month - 1 + n, 12)
    return date(y, m + 1, 1)


@app.get("/kalender")
def calendar_page(request: Request, monat: str = "", con=CON):
    alive = sv.plants(con)
    seasons = {p["id"]: {} for p in alive}
    for t in db.rows(con, "SELECT * FROM tasks WHERE active=1 AND kind IN ('duengen','umtopfen','schneiden')"):
        if t["plant_id"] in seasons:
            seasons[t["plant_id"]][t["kind"]] = care.month_list(t["months"]) or list(range(1, 13))
    this_month = today().replace(day=1)
    oldest = db.one(con, "SELECT min(day) FROM events")[0]
    first = min(as_date(oldest).replace(day=1), this_month) if oldest else this_month
    last = add_months(this_month, 12)
    month = min(max(parse(f"{monat}-01") or this_month, first), last)
    end = add_months(month, 1) - timedelta(days=1)
    # The forecast always starts today, so that later months continue the same rhythm.
    plan = dict(sv.agenda(con, today(), (end - today()).days)) if end >= today() else {}
    done = sv.history(con, month, min(end, today()))
    days = [{"day": d, "plan": plan.get(d), "done": done.get(d)}
            for d in (month + timedelta(days=n) for n in range(end.day))]
    return page(request, "calendar.html", con, nav="calendar", month=month, days=days, this_month=this_month,
                prev=add_months(month, -1) if month > first else None,
                next=add_months(month, 1) if month < last else None,
                plants=alive, seasons=seasons)


@app.get("/ferien")
def trips(request: Request, con=CON):
    return page(request, "trips.html", con, nav="more",
                trips=db.rows(con, "SELECT * FROM trips WHERE end>=? ORDER BY start", today().isoformat()))


@app.post("/ferien")
def add_trip(request: Request, start: str = Form(), end: str = Form(), con=CON):
    a, b = day_or_none(start), day_or_none(end)
    if not a or not b or b < a or b < today():
        raise sv.UserError("Bitte gültige Reisedaten eingeben.")
    if b - a > timedelta(days=120):
        raise sv.UserError("Eine Reise kann höchstens 120 Tage dauern.")
    tid = db.insert(con, "trips", dict(start=a.isoformat(), end=b.isoformat()))
    return back(request, "", f"/ferien/{tid}")


@app.get("/ferien/{tid}")
def trip_sheet(request: Request, tid: int, con=CON):
    t = db.one(con, "SELECT * FROM trips WHERE id=?", tid)
    if not t:
        raise sv.UserError("Diese Reise gibt es nicht.")
    start, end = parse(t["start"]), parse(t["end"])
    items = []
    for p in sv.plants(con):
        # Assumes that everything due by then gets watered the day before leaving.
        eve = max(start - timedelta(days=1), today())
        first = parse(p["next_check"])
        before = first <= start + timedelta(days=1)
        plan = {**p, "next_check": (eve + timedelta(days=sv.interval_now(p, eve))).isoformat()} if before else p
        items.append({**p, "before": before and not care.is_dormant(p["water_winter"], start),
                      "days": sv.planned_checks(plan, start, end)})
    return page(request, "trip.html", con, nav="more", t=t, start=start, end=end, items=items)


@app.post("/ferien/{tid}/loeschen")
def delete_trip(request: Request, tid: int, con=CON):
    con.execute("DELETE FROM trips WHERE id=?", (tid,))
    return back(request, "Reise gelöscht.", "/ferien")


# ---------- places, categories, products ----------

@app.get("/mehr")
def more(request: Request, con=CON):
    return page(request, "more.html", con, nav="more", town=where.current.name)


@app.get("/plaetze")
def places(request: Request, con=CON):
    here = {}
    for p in sv.plants(con):
        here.setdefault(p["place_id"], []).append((p, bool(sv.spot_check(con, p)[0])))
    return page(request, "places.html", con, nav="more", here=here, places=sv.places_with_count(con),
                ideas=sv.suggestions(con))


@app.get("/plaetze/neu")
def new_place(request: Request, con=CON):
    return page(request, "place_form.html", con, nav="more", pl=None)


@app.get("/plaetze/empfehlung")
def recommend_places(category_id: int, species: str = "", botanical: str = "", con=CON):
    return sv.rank_places(con, category_id, species, botanical)


def place_or_error(con, lid):
    pl = db.one(con, "SELECT * FROM places WHERE id=?", lid)
    if not pl:
        raise sv.UserError("Diesen Platz gibt es nicht.")
    return dict(pl)


@app.get("/plaetze/{lid}")
def place_page(request: Request, lid: int, con=CON):
    pl = place_or_error(con, lid)
    months = sv.light_profile(pl)
    own, ideas = sv.fits_here(con, pl)
    here = [(p, bool(sv.spot_check(con, p)[0])) for p in sv.plants(con) if p["place_id"] == lid]
    sunny = [x["month"] for x in months if x["sun"] >= 0.5]
    deep = not pl["outdoor"] and sunny and not any(x["summer"] and x["sun"] >= 0.5 for x in months)
    return page(request, "place.html", con, nav="more", pl=pl, months=months, here=here, own=own, ideas=ideas,
                sunny=care.month_span(sunny), deep=deep, full=pl["capacity"] is not None and len(here) >= pl["capacity"],
                town=where.current.name, cats=sv.CATS)


@app.get("/plaetze/{lid}/bearbeiten")
def edit_place(request: Request, lid: int, con=CON):
    return page(request, "place_form.html", con, nav="more", pl=place_or_error(con, lid))


@app.post("/plaetze")
def save_place(request: Request, name: str = Form(""), room: str = Form(""), lid: str = Form(""),
               outdoor: str = Form(""), covered: str = Form(""), window: str = Form("-"),
               distance_cm: str = Form(""), curtain: str = Form(""), light: str = Form(""),
               heater: str = Form(""), min_temp: str = Form(""), note: str = Form(""), view: str = Form("0"),
               lamp_hours: str = Form(""), capacity: str = Form(""), large_window: str = Form(""), con=CON):
    if not name.strip():
        raise sv.UserError("Bitte einen Namen für den Platz eingeben.")
    out, manual = outdoor == "1", whole(light, "Licht", 1, 5)
    values = dict(name=name.strip()[:60], room=room.strip()[:60], outdoor=int(out), covered=int(bool(covered)),
                  window=window if window in WINDOWS else "-",
                  distance_cm=None if out else whole(distance_cm, "Abstand", 0, 2000),
                  curtain=int(not out and bool(curtain)), heater=int(not out and bool(heater)),
                  min_temp=None if out else number(min_temp, "Temperatur", -40, 30), note=note.strip(),
                  view=whole(view, "Sicht", 0, 2) or 0, capacity=whole(capacity, "Anzahl Töpfe", 1, 500),
                  lamp_hours=0 if out else number(lamp_hours, "Pflanzenlampe", 0, 24) or 0,
                  large_window=int(not out and window in WINDOWS and window != "-" and large_window == "1"),
                  light=manual or 1, light_auto=int(manual is None))
    if manual is None:
        values["light"] = sun.main_level(sv.light_profile(values))
    adapted = 0
    if lid:
        pid = place_or_error(con, whole(lid, "Platz"))["id"]
        adapted = sv.update_place(con, pid, values)
    else:
        pid = db.insert(con, "places", values)
    extra = f" Giessabstand bei {adapted} {'Pflanze' if adapted == 1 else 'Pflanzen'} angepasst." if adapted else ""
    return back(request, f"Platz gespeichert. Licht: {care.LIGHT_LABELS[values['light']]}.{extra}", f"/plaetze/{pid}")


@app.post("/umstellen")
def rearrange(request: Request, plant: int = Form(), place: int = Form(), swap: str = Form(""), con=CON):
    """Enters a suggested move, or the swap of two plants."""
    who, old = person_of(request), sv.plant(con, plant)["place_id"]
    entry = sv.move_plant(con, plant, place, who)
    if swap and old:
        sv.move_plant(con, whole(swap, "Pflanze"), old, who)
        entry = None
    return back(request, "Umstellung eingetragen. Die Giessabstände passen sich an.", undo=entry)


@app.post("/vorschlag-weg")
def dismiss(request: Request, key: str = Form(), con=CON):
    con.execute("INSERT OR IGNORE INTO dismissed VALUES(?)", (key[:40],))
    return back(request, "In Ordnung, dieser Vorschlag kommt nicht wieder.")


@app.post("/plaetze/{lid}/loeschen")
def delete_place(request: Request, lid: int, con=CON):
    if db.one(con, "SELECT 1 FROM plants WHERE place_id=? AND archived_on IS NULL", lid):
        raise sv.UserError("Hier stehen noch Pflanzen. Bitte zuerst umstellen.")
    con.execute("DELETE FROM places WHERE id=?", (lid,))
    return back(request, "Platz gelöscht.", "/plaetze")


@app.get("/kategorien")
def categories(request: Request, con=CON):
    return page(request, "categories.html", con, nav="more",
                items=db.rows(con, "SELECT c.*, (SELECT count(*) FROM plants p WHERE p.category_id=c.id) AS used "
                                   "FROM categories c ORDER BY sort, id"))


@app.get("/kategorien/{cid}")
def edit_category(request: Request, cid: int, kopie: int = 0, con=CON):
    c = db.one(con, "SELECT * FROM categories WHERE id=?", cid)
    if not c:
        raise sv.UserError("Diese Kategorie gibt es nicht.")
    return page(request, "category_form.html", con, nav="more", c=c, copy=bool(kopie))


@app.post("/kategorien/{cid}")
async def save_category(request: Request, cid: int, con=CON):
    f = await request.form()
    text = lambda k: str(f.get(k) or "").strip()
    old = db.one(con, "SELECT * FROM categories WHERE id=?", cid)
    summer = number(text("water_summer"), "Giessabstand", 1, 365)
    if not old or not text("name") or not text("rule") or not summer:
        raise sv.UserError("Name, Giessregel und der erste Giessabstand sind nötig.")
    values = dict(name=text("name")[:60], icon=text("icon")[:4] or "🌱", examples=text("examples"), rule=text("rule"),
                  water_summer=summer, water_winter=number(text("water_winter"), "Giessabstand", 1, 365),
                  light_min=whole(text("light_min"), "Licht", 1, 5), light_max=whole(text("light_max"), "Licht", 1, 5),
                  min_temp=number(text("min_temp"), "Temperatur", -40, 30), feed_text=text("feed_text"),
                  feed_days=whole(text("feed_days"), "Düngen", 1, 730), feed_months=months_field(f.getlist("feed_months")),
                  repot_days=whole(text("repot_days"), "Umtopfen", 30, 3650),
                  repot_months=months_field(f.getlist("repot_months")),
                  prune_months=months_field(f.getlist("prune_months")), care_note=text("care_note"))
    if text("copy"):
        db.insert(con, "categories", {**values, "key": None})
        return back(request, "Eigene Kategorie angelegt.", "/kategorien")
    db.update(con, "categories", cid, values)
    return back(request, "Gespeichert. Gilt für neue Pflanzen, bestehende bleiben unverändert.", "/kategorien")


@app.post("/kategorien/{cid}/loeschen")
def delete_category(request: Request, cid: int, con=CON):
    c = db.one(con, "SELECT * FROM categories WHERE id=?", cid)
    if not c or c["key"] or db.one(con, "SELECT 1 FROM plants WHERE category_id=?", cid):
        raise sv.UserError("Nur eigene, unbenutzte Kategorien lassen sich löschen.")
    con.execute("DELETE FROM categories WHERE id=?", (cid,))
    return back(request, "Kategorie gelöscht.", "/kategorien")


@app.get("/duenger")
def products(request: Request, con=CON):
    return page(request, "products.html", con, nav="more", items=db.rows(con, "SELECT * FROM products ORDER BY name"))


@app.post("/duenger")
def add_product(request: Request, name: str = Form(""), kind: str = Form(""), npk: str = Form(""),
                dose: str = Form(""), expires: str = Form(""), note: str = Form(""), pid: str = Form(""),
                con=CON):
    if not name.strip():
        raise sv.UserError("Bitte einen Namen eingeben.")
    d = day_or_none(expires, "Haltbar bis")
    values = dict(name=name.strip()[:80], kind=kind.strip(), npk=npk.strip(), dose=dose.strip(),
                  expires=d.isoformat() if d else None, note=note.strip())
    if pid:
        db.update(con, "products", whole(pid, "Dünger"), values)
    else:
        db.insert(con, "products", values)
    return back(request, "Dünger gespeichert.")


@app.post("/duenger/{fid}/loeschen")
def delete_product(request: Request, fid: int, con=CON):
    con.execute("DELETE FROM products WHERE id=?", (fid,))
    return back(request, "Dünger gelöscht.")


# ---------- settings ----------

@app.get("/einstellungen")
def settings(request: Request, con=CON):
    keys = ("ntfy_server", "ntfy_topic", "remind_at", "remind_on", "base_url", "backup_ok", "backup_error")
    return page(request, "settings.html", con, nav="more", s={k: db.get(con, k) for k in keys},
                has_key=bool(db.get(con, "plantnet_key")),
                house=db.rows(con, "SELECT * FROM tasks WHERE plant_id IS NULL ORDER BY id"))


@app.post("/einstellungen/erinnerung")
def save_reminder(request: Request, remind_at: str = Form("08:30"), remind_on: str = Form(""),
                  ntfy_server: str = Form(""), ntfy_topic: str = Form(""), base_url: str = Form(""),
                  con=CON):
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", remind_at):
        raise sv.UserError("Bitte eine gültige Uhrzeit eingeben.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,64}", ntfy_topic.strip()):
        raise sv.UserError("Das Thema braucht 8 bis 64 Zeichen: Buchstaben, Zahlen, - und _.")
    for url in (ntfy_server, base_url):
        if url.strip() and not re.match(r"https?://[^\s/]+", url.strip()):
            raise sv.UserError("Adressen müssen mit http:// oder https:// beginnen.")
    for k, v in dict(remind_at=remind_at, remind_on="1" if remind_on else "0", ntfy_server=ntfy_server.strip(),
                     ntfy_topic=ntfy_topic.strip(), base_url=base_url.strip()).items():
        db.put(con, k, v)
    return back(request, "Erinnerungen gespeichert.")


@app.post("/einstellungen/test")
def test_message(request: Request, con=CON):
    online.notify(con, "PlantHub", "Es klappt! So sehen eure Erinnerungen aus.")
    return back(request, "Testnachricht gesendet.")


@app.get("/ort")
def town_page(request: Request, q: str = "", con=CON):
    hits, error = None, ""
    if q.strip():
        try:
            hits = online.find_towns(q.strip()[:80])
        except online.OnlineError as e:
            error = str(e)
    town = db.get_json(con, "town")
    return page(request, "town.html", con, nav="more" if town else "", town=town, q=q, hits=hits, error=error,
                weather=db.get_json(con, "weather"))


@app.post("/ort")
def set_town(request: Request, name: str = Form(""), region: str = Form(""), lat: str = Form(""),
             lon: str = Form(""), tz: str = Form(""), country: str = Form(""), con=CON):
    a, o = number(lat, "Breitengrad", -90, 90), number(lon, "Längengrad", -180, 180)
    if a is None or o is None or not name.strip():
        raise sv.UserError("Bitte Name, Breitengrad und Längengrad angeben.")
    first = not db.get(con, "town")
    label = ", ".join(x for x in (name.strip()[:80], region.strip()[:80]) if x)
    tz = tz if re.fullmatch(r"[A-Za-z0-9_+/-]{1,60}", tz) else ""
    sv.set_location(con, {"name": label, "lat": round(a, 2), "lon": round(o, 2), "tz": tz,
                          "country": country.strip()[:2].upper()})
    con.commit()  # do not lock the database during the request
    try:
        online.fetch_weather(con)
    except online.OnlineError:
        pass  # the hourly job tries again
    return back(request, "Ort gespeichert. Lege jetzt den ersten Platz an." if first else
                "Ort gespeichert. Jahreszeiten und Licht sind neu berechnet.", "/" if first else "/ort")


@app.post("/einstellungen/plantnet")
def set_key(request: Request, key: str = Form(""), con=CON):
    db.put(con, "plantnet_key", key.strip())
    return back(request, "Schlüssel gespeichert." if key.strip() else "Schlüssel entfernt.")


@app.get("/personen")
def people_page(request: Request, con=CON):
    return page(request, "people.html", con, nav="more", me=getattr(request.state, "person", None))


@app.post("/personen")
def add_person(request: Request, name: str = Form(""), con=CON):
    first = not people(con)
    pid = db.insert(con, "people", {"name": clean_name(con, name)})
    response = back(request, f"{' '.join(name.split())[:40]} ist dabei.", "/" if first else "/personen")
    if first:
        remember_person(response, pid)
    return response


def person_or_error(con, pid):
    p = db.one(con, "SELECT * FROM people WHERE id=?", pid)
    if not p:
        raise sv.UserError("Diese Person gibt es nicht mehr.")
    return p


@app.post("/personen/{pid}")
def rename_person(request: Request, pid: int, name: str = Form(""), con=CON):
    old = person_or_error(con, pid)["name"]
    new = clean_name(con, name, pid)
    db.update(con, "people", pid, {"name": new})
    con.execute("UPDATE events SET person=? WHERE person=?", (new, old))
    return back(request, "Name gespeichert.", "/personen")


@app.post("/personen/{pid}/entfernen")
def remove_person(request: Request, pid: int, con=CON):
    p = person_or_error(con, pid)
    if len(people(con)) == 1:
        raise sv.UserError("Mindestens eine Person muss bleiben.")
    con.execute("DELETE FROM people WHERE id=?", (pid,))
    return back(request, f"{p['name']} ist entfernt. Die Einträge im Verlauf bleiben.", "/personen")


@app.post("/ich")
def set_me(request: Request, who: int = Form(), con=CON):
    p = person_or_error(con, who)
    response = back(request, f"Einträge auf diesem Gerät laufen jetzt auf {p['name']}.")
    remember_person(response, who)
    return response


@app.post("/einstellungen/passwort")
def change_password(request: Request, old: str = Form(), new: str = Form(), con=CON):
    if not auth.verify(con, old):
        raise sv.UserError("Das alte Passwort stimmt nicht.")
    if len(new) < 8:
        raise sv.UserError("Das neue Passwort braucht mindestens 8 Zeichen.")
    auth.set_password(con, new)
    response = back(request, "Passwort geändert. Andere Geräte müssen sich neu anmelden.")
    response.set_cookie(auth.COOKIE, auth.make_token(con), max_age=auth.YEAR, httponly=True, samesite="lax")
    return response


@app.post("/einstellungen/backup")
def backup_now(request: Request, con=CON):
    con.commit()
    try:
        backup.nightly()
    except Exception as e:
        logging.getLogger("planthub").exception("Backup failed")
        raise sv.UserError(f"Backup fehlgeschlagen: {e}") from e
    db.put(con, "backup_ok", now().strftime("%d.%m.%Y %H:%M"))
    db.put(con, "backup_error", "")
    return back(request, "Backup erstellt.")


@app.get("/export")
def export():
    file = backup.export_zip()
    return FileResponse(file, filename=f"planthub-{today().isoformat()}.zip",
                        background=BackgroundTask(file.unlink, missing_ok=True))
