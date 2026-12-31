import io
import sqlite3
import zipfile

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import backup, db, jobs, online
from app.main import app


@pytest.fixture
def web():
    with TestClient(app) as c:
        assert c.get("/").url.path == "/einrichten"
        r = c.post("/einrichten", data={"password": "geheim-123", "names": ["Ana", "Ben", " "]})
        assert r.url.path == "/ort" and "Willkommen" in r.text
        r = c.post("/ort", data={"name": "Basel", "lat": "47.56", "lon": "7.59", "tz": "Europe/Zurich", "country": "ch"})
        assert r.url.path == "/" and "Ort gespeichert" in r.text
        yield c




def old_version(web, version, extra):
    """Turns the database into one from an older release, with the same plants and settings."""
    with db.session() as con:
        keep = {t: [dict(r) for r in db.rows(con, f"SELECT * FROM {t}")] for t in ("settings", "people", "categories", "plants")}
    con = db.open_db()
    con.execute("PRAGMA foreign_keys=OFF")
    for t in [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]:
        con.execute(f"DROP TABLE {t}")
    con.commit()
    for sql in db.MIGRATIONS[:version]:
        con.executescript(sql)
    for t, rows in keep.items():
        known = {r[1] for r in con.execute(f"PRAGMA table_info({t})")}
        for r in rows:
            db.insert(con, t, {k: v for k, v in r.items() if k in known})
    con.executescript(f"{extra} PRAGMA user_version={version};")
    con.commit()
    con.close()


def jpeg(size=(2400, 1800)):
    b = io.BytesIO()
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"
    Image.new("RGB", size, "green").save(b, "JPEG", exif=exif)
    return b.getvalue()


def cat_id(key):
    with db.session() as con:
        return db.one(con, "SELECT id FROM categories WHERE key=?", key)["id"]


def new_plant(web, **data):
    data = {"name": "Monstera", "species": "Monstera", "category_id": cat_id("tropisch"), **data}
    return web.post("/pflanzen/neu", data=data, files={"photo": ("a.jpg", jpeg(), "image/jpeg")})


def test_everything_needs_login(web):
    with TestClient(app) as stranger:
        for url in ("/", "/pflanzen", "/export", "/einstellungen", "/foto/x.jpg"):
            assert stranger.get(url).url.path == "/login"
        assert "stimmt nicht" in stranger.post("/login", data={"password": "falsch"}, headers={"referer": "http://testserver/login"}).text
        assert stranger.post("/login", data={"password": "geheim-123"}).url.path == "/"


def test_setup_works_only_once(web):
    with TestClient(app) as stranger:
        assert stranger.post("/einrichten", data={"password": "uebernahme"}).url.path == "/login"
        assert stranger.post("/login", data={"password": "uebernahme"}).url.path == "/login"


def test_foreign_site_cannot_post(web):
    assert web.post("/logout", headers={"origin": "http://evil.example"}).status_code == 403


def test_plant_life_cycle(web):
    r = new_plant(web)
    assert r.url.path == "/pflanzen/1" and "Giftig" in r.text and "Monstera deliciosa" in r.text
    assert "Monstera" in web.get("/").text
    r = web.post("/pflanzen/1/giessen", data={"answer": "ok"}, headers={"referer": "http://testserver/"})
    assert r.url.path == "/" and "Nächste Prüfung" in r.text and "Ana" in r.text
    assert web.post("/pflanzen/1/notiz", data={"note": "<b>neu</b>"}).status_code == 200
    page = web.get("/pflanzen/1").text
    assert "&lt;b&gt;neu" in page and "<b>neu</b>" not in page
    for url in ("/pflanzen", "/pflanzen/1/bearbeiten", "/kalender", "/mehr", "/kategorien", "/kategorien/1",
                "/kategorien/1?kopie=1", "/plaetze", "/plaetze/neu", "/duenger", "/ferien", "/einstellungen", "/pflanzen/neu"):
        assert web.get(url).status_code == 200, url
    web.post("/pflanzen/1/archiv", data={"reason": "verschenkt"})
    assert "verschenkt" in web.get("/pflanzen?archiv=1").text
    web.post("/pflanzen/1/loeschen")
    assert not list((db.DATA / "photos").glob("*.jpg"))


def test_photo_is_reduced_and_stripped(web):
    new_plant(web)
    with db.session() as con:
        name = db.one(con, "SELECT photo FROM plants")["photo"]
    img = Image.open(io.BytesIO(web.get(f"/foto/{name}").content))
    assert max(img.size) == 1600 and not img.getexif()
    r = web.post("/pflanzen/1/foto", files={"photo": ("a.txt", b"kein foto", "text/plain")}, headers={"referer": "http://testserver/pflanzen/1"})
    assert "kein lesbares Foto" in r.text


def test_heic_photo_from_iphone(web):
    b = io.BytesIO()
    Image.new("RGB", (640, 480), "red").save(b, "HEIF")
    r = web.post("/pflanzen/neu", data={"name": "X", "category_id": cat_id("kaktus")}, files={"photo": ("a.heic", b.getvalue(), "image/heic")})
    assert "/foto/" in r.text


def test_saving_the_edit_form_unchanged_changes_nothing(web):
    web.post("/plaetze", data={"name": "Fenster", "window": "O", "distance_cm": "30", "outdoor": "0"})
    new_plant(web, place_id="1", pot_cm="27")
    with db.session() as con:
        before = dict(db.one(con, "SELECT * FROM plants"))
    r = web.post("/pflanzen/1/bearbeiten", data=dict(
        name="Monstera", species="Monstera", place_id="1", pot_cm="27", pot_material="kunststoff", rule=before["rule"],
        water_summer="9.1", water_winter="16.9", light_min="2", light_max="3", min_temp="15", toxic="giftig", status="gesund"))
    assert "Gespeichert" in r.text
    with db.session() as con:
        assert dict(db.one(con, "SELECT * FROM plants")) == before


def test_places_and_trip(web):
    r = web.post("/plaetze", data={"name": "Balkon", "outdoor": "1", "window": "S", "covered": "1"})
    assert "Halbschattig" in r.text and "regengeschützt" in web.get("/plaetze").text
    new_plant(web)
    from app.clock import today
    from datetime import timedelta
    a, b = today() + timedelta(days=3), today() + timedelta(days=40)
    r = web.post("/ferien", data={"start": a.isoformat(), "end": b.isoformat()})
    assert "Vor der Abreise giessen" in r.text and "☐" in r.text
    assert "gültige Reisedaten" in web.post("/ferien", data={"start": b.isoformat(), "end": a.isoformat()}, headers={"referer": "http://testserver/ferien"}).text


def test_bad_input_gives_a_message(web):
    new_plant(web)
    back = {"referer": "http://testserver/pflanzen/1"}
    assert "Zahl" in web.post("/pflanzen/1/messwert", data={"kind": "licht", "value": "abc"}, headers=back).text
    assert "zwischen" in web.post("/pflanzen/1/umtopfen", data={"pot_cm": "9999"}, headers=back).text
    assert web.get("/pflanzen/99").url.path == "/"


def test_backup_export_and_restore(web):
    new_plant(web)
    assert "Backup erstellt" in web.post("/einstellungen/backup", headers={"referer": "http://testserver/einstellungen"}).text
    file = next(db.BACKUP.glob("planthub-*.db"))
    z = zipfile.ZipFile(io.BytesIO(web.get("/export").content))
    assert "planthub.db" in z.namelist() and len(z.namelist()) == 3
    web.post("/pflanzen/1/archiv", data={"reason": "x"})
    web.post("/pflanzen/1/loeschen")
    backup.restore(file)
    con = sqlite3.connect(db.DATA / "planthub.db")
    assert con.execute("SELECT name FROM plants").fetchone()[0] == "Monstera"
    assert len(list((db.DATA / "photos").glob("*.jpg"))) == 2


def test_reminder_is_sent_once(web, monkeypatch):
    new_plant(web)
    sent = []
    monkeypatch.setattr(online, "notify", lambda con, title, text, urgent=False: sent.append(text))
    from datetime import datetime
    monkeypatch.setattr(jobs, "now", lambda: datetime(2027, 1, 1, 8, 0))
    jobs.reminder()
    assert not sent
    monkeypatch.setattr(jobs, "now", lambda: datetime(2027, 1, 1, 8, 31))
    jobs.reminder()
    jobs.reminder()
    assert len(sent) == 1 and "Monstera" in sent[0]


def test_failed_reminder_is_retried(web, monkeypatch):
    new_plant(web)
    from datetime import datetime
    monkeypatch.setattr(jobs, "now", lambda: datetime(2027, 1, 1, 9, 0))

    def down(*a, **k):
        raise online.OnlineError("offline")
    monkeypatch.setattr(online, "notify", down)
    with pytest.raises(online.OnlineError):
        jobs.reminder()
    sent = []
    monkeypatch.setattr(online, "notify", lambda *a, **k: sent.append(1))
    jobs.reminder()
    assert sent


def test_identify_maps_to_category(web, monkeypatch):
    web.post("/einstellungen/plantnet", data={"key": "abc"})
    monkeypatch.setattr(online, "identify", lambda key, jpg: [{"score": 91, "botanical": "Monstera deliciosa", "name": ""}])
    r = web.post("/erkennen", files={"photo": ("a.jpg", jpeg((300, 300)), "image/jpeg")}).json()
    assert r["hits"][0]["category"] == "tropisch" and r["hits"][0]["name"] == "Monstera"


def test_password_reset_keeps_plants_and_people(web):
    new_plant(web)
    with db.session() as con:
        db.put(con, "password", "")
    web.post("/einrichten", data={"password": "neues-passwort", "who": "2"})
    assert "Monstera" in web.get("/").text
    with db.session() as con:
        assert [r["name"] for r in db.rows(con, "SELECT name FROM people")] == ["Ana", "Ben"]
    assert 'aria-pressed="true">Ben' in web.get("/mehr").text


def names():
    with db.session() as con:
        return [r["name"] for r in db.rows(con, "SELECT name FROM people ORDER BY id")]


def test_any_number_of_people(web):
    for n in ("Cleo", "Dan", "Eva"):
        assert f"{n} ist dabei" in web.post("/personen", data={"name": n}).text
    assert names() == ["Ana", "Ben", "Cleo", "Dan", "Eva"]
    back = {"referer": "http://testserver/personen"}
    assert "gibt es schon" in web.post("/personen", data={"name": " cleo "}, headers=back).text
    assert "Bitte einen Namen" in web.post("/personen", data={"name": "  "}, headers=back).text
    assert len(names()) == 5


def test_last_person_stays(web):
    web.post("/personen/1/entfernen")
    r = web.post("/personen/2/entfernen", headers={"referer": "http://testserver/personen"})
    assert "Mindestens eine Person muss bleiben" in r.text and names() == ["Ben"]


def test_setup_needs_a_name_for_one_person():
    with TestClient(app) as c:
        r = c.post("/einrichten", data={"password": "geheim-123", "names": " "}, headers={"referer": "http://testserver/einrichten"})
        assert "mindestens einen Namen" in r.text
        with db.session() as con:
            assert not db.get(con, "password")
        assert c.post("/einrichten", data={"password": "geheim-123", "names": "Solo"}).url.path == "/ort"
        c.post("/ort", data={"name": "Basel", "lat": "47,56", "lon": "7,59"})
        new_plant(c)
        c.cookies.delete("planthub_person")
        c.post("/pflanzen/1/giessen", data={"answer": "ok"})
        assert "Solo" in c.get("/pflanzen/1").text


def test_rename_keeps_history_and_device(web):
    new_plant(web)
    web.post("/pflanzen/1/giessen", data={"answer": "ok"})
    web.post("/personen/1", data={"name": "Anna-Lena"})
    page = web.get("/pflanzen/1").text
    assert "Anna-Lena" in page and "Ana<" not in page
    web.post("/pflanzen/1/notiz", data={"note": "x"})
    with db.session() as con:
        assert db.one(con, "SELECT person FROM events ORDER BY id DESC")["person"] == "Anna-Lena"


def test_removed_person_is_not_replaced_by_the_next_one(web):
    web.post("/ich", data={"who": "2"})
    web.post("/personen/2/entfernen")
    web.post("/personen", data={"name": "Neu"})
    assert "Wem gehört dieses Gerät?" in web.get("/").text


def test_upgrade_from_the_first_version(web):
    """Names, the name saved on the phone, and a hub without any name."""
    old_version(web, 1, "DROP TABLE people; CREATE TABLE people (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);"
                       "INSERT INTO people(name) VALUES('Jörg'),('Mia');")
    db.init()
    assert names() == ["Jörg", "Mia"]
    web.cookies.delete("planthub_person")
    web.cookies.set("planthub_person", "J%C3%B6rg")
    assert 'aria-pressed="true">Jörg' in web.get("/mehr").text
    with db.session() as con:
        con.execute("DELETE FROM people")
    assert web.get("/").url.path == "/personen"
    assert web.post("/personen", data={"name": "Kim"}).url.path == "/"


def test_every_link_leads_somewhere(web):
    """Follows all links in the app, so that a broken one cannot go unnoticed."""
    from html.parser import HTMLParser
    web.post("/plaetze", data={"name": "Balkon", "outdoor": "1", "window": "S"})
    new_plant(web, place_id="1")
    web.post("/pflanzen/1/giessen", data={"answer": "ok"})
    web.post("/ferien", data={"start": "2099-01-01", "end": "2099-01-09"})

    class Links(HTMLParser):
        def __init__(self):
            super().__init__()
            self.links, self.ids = set(), set()

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            self.ids.add(a.get("id"))
            if tag == "a":
                self.links.add(a["href"])

    pages, todo, anchors = {}, ["/"], []
    while todo:
        url = todo.pop()
        if url in pages or url.startswith("http") or url == "/export":
            continue
        r = web.get(url)
        assert r.status_code == 200 and "gibt es nicht" not in r.text, url
        found = Links()
        if "html" in r.headers["content-type"]:
            found.feed(r.text)
        pages[url] = found.ids
        for link in found.links:
            path, _, anchor = link.partition("#")
            assert path.startswith(("/", "http")) or (not path and anchor), (url, link)
            todo.append(path or url)
            if anchor:
                anchors.append((path or url, anchor))
    assert len(pages) > 40
    for path, anchor in anchors:
        assert anchor in pages[path], (path, anchor)


def test_calendar_months(web):
    new_plant(web)
    from app.clock import today
    from app.main import add_months
    first = today().replace(day=1)
    later = add_months(first, 5)
    page = web.get(f"/kalender?monat={later:%Y-%m}").text
    assert f"d{later}" in page and "Monstera" in page
    assert f"monat={add_months(later, 1):%Y-%m}" in page and f"monat={add_months(later, -1):%Y-%m}" in page
    for odd in ("2020-01", "2999-01", "quatsch", "2026-13"):
        assert web.get(f"/kalender?monat={odd}").status_code == 200
    web.post("/pflanzen/1/giessen", data={"answer": "ok", "day": (first.replace(day=1)).isoformat()})
    assert "gegossen" in web.get("/kalender").text


def test_unknown_page_goes_home_with_a_message(web):
    r = web.get("/gibtsnicht", headers={"accept": "text/html"})
    assert r.url.path == "/" and "Diese Seite gibt es nicht" in r.text


def test_location_is_required_and_searchable(web, monkeypatch):
    with db.session() as con:
        db.put(con, "town", "")
    assert web.get("/pflanzen").url.path == "/ort"
    hits = [{"name": "Basel", "region": "Basel-Stadt, Schweiz", "lat": 47.56, "lon": 7.57, "tz": "Europe/Zurich", "country": "CH"},
            {"name": "Basel", "region": "Kansas, USA", "lat": 38.0, "lon": -98.0, "tz": "America/Chicago", "country": "US"}]
    monkeypatch.setattr(online, "find_towns", lambda q: hits)
    page = web.get("/ort?q=Basel").text
    assert "Kansas" in page and "Basel-Stadt" in page
    back = {"referer": "http://testserver/ort"}
    assert "zwischen" in web.post("/ort", data={"name": "X", "lat": "99", "lon": "0"}, headers=back).text
    web.post("/ort", data=hits[1])
    from app import clock
    assert clock.now().tzinfo.key == "America/Chicago" and "Kansas" in web.get("/mehr").text

    def down(q):
        raise online.OnlineError("Die Ortssuche ist nicht erreichbar.")
    monkeypatch.setattr(online, "find_towns", down)
    assert "nicht erreichbar" in web.get("/ort?q=Basel").text


def test_place_page_and_recommendation(web):
    web.post("/plaetze", data={"name": "Ecke", "window": "N", "distance_cm": "400", "outdoor": "0"})
    r = web.post("/plaetze", data={"name": "Fenster", "window": "SO", "distance_cm": "60", "outdoor": "0", "curtain": "1"})
    assert r.url.path == "/plaetze/2" and "Ideen zum Kaufen" in r.text and "Südost" in r.text
    new_plant(web, place_id="1")
    assert "Von euren Pflanzen" in web.get("/plaetze/2").text
    page = web.get("/pflanzen/1").text
    assert "1 besserer Platz" in page and "Umstellen" in page
    best = web.get(f"/plaetze/empfehlung?category_id={cat_id('tropisch')}&species=Monstera").json()
    assert best[0]["id"] == 2 and best[0]["good"] and not best[1]["good"]
    r = web.post("/umstellen", data={"plant": "1", "place": "2"}, headers={"referer": "http://testserver/pflanzen/1"})
    assert "Monstera steht jetzt hier: Fenster" in r.text and "besserer Platz" not in r.text and "Rückgängig" in r.text
    assert web.get("/plaetze/99").url.path == "/"


def test_upgrade_keeps_intervals_and_translates_the_light(web):
    new_plant(web)
    old_version(web, 2, "INSERT INTO places(name, window, distance_cm, light) VALUES('Fenster', 'N', 20, 1);"
                        "INSERT INTO places(name, light, light_auto) VALUES('Lampe', 4, 0);"
                        "UPDATE plants SET place_id=1, light_min=3, light_max=5;")
    with db.session() as con:
        before = dict(db.one(con, "SELECT water_summer, water_winter, next_check FROM plants"))
    db.init()
    with db.session() as con:
        assert dict(db.one(con, "SELECT water_summer, water_winter, next_check FROM plants")) == before
        assert tuple(db.one(con, "SELECT light_min, light_max FROM plants")) == (2, 4)
        assert [r["light"] for r in db.rows(con, "SELECT light FROM places")] == [2, 3]
    for url in ("/", "/pflanzen/1", "/plaetze", "/plaetze/1", "/plaetze/2/bearbeiten"):
        assert web.get(url).url.path == url


def test_light_preview_and_months_by_hand(web):
    south = web.get("/plaetze/licht?outdoor=0&window=S&distance_cm=20").json()
    assert len(south) == 12 and max(south) == 4
    assert set(web.get("/plaetze/licht?outdoor=1&window=O").json()) <= {1, 2, 4}
    data = {"name": "Regal", "window": "N", "distance_cm": "300", "outdoor": "0"}
    r = web.post("/plaetze", data={**data, "months": "1,1,2,3,3,3,3,3,2,1,1,1"})
    assert "Hell, " in r.text and "Von Hand angepasst" in r.text
    r = web.post("/plaetze", data={**data, "lid": "1", "months": ""})
    assert "Schattig" in r.text and "Von Hand" not in r.text
    assert "Von Hand" not in web.post("/plaetze", data={**data, "months": "9,1"}).text
