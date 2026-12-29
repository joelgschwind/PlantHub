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
        r = c.post("/einrichten", data={"password": "geheim-123", "name1": "Ana", "name2": "Ben"})
        assert r.url.path == "/" and "Willkommen" in r.text
        yield c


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
        water_summer="9.1", water_winter="16.9", light_min="3", light_max="4", min_temp="15", toxic="giftig", status="gesund"))
    assert "Gespeichert" in r.text
    with db.session() as con:
        assert dict(db.one(con, "SELECT * FROM plants")) == before


def test_places_and_trip(web):
    r = web.post("/plaetze", data={"name": "Balkon", "outdoor": "1", "window": "S", "covered": "1"})
    assert "hell" in r.text and "regengeschützt" in r.text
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
    web.post("/einrichten", data={"password": "neues-passwort", "name1": "Ana"})
    assert "Monstera" in web.get("/").text
