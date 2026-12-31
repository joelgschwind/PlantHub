"""SQLite access: one file, one connection per request or job."""
import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

DATA = Path(os.environ.get("PLANTHUB_DATA", "data"))
BACKUP = Path(os.environ.get("PLANTHUB_BACKUP", "backup"))
DB_NAME = "planthub.db"
PHOTOS = "photos"

# Each entry upgrades the database by one version. Never change an old entry, only append.
MIGRATIONS = ["""
CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE people (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE categories (
  id INTEGER PRIMARY KEY, key TEXT UNIQUE, name TEXT NOT NULL, icon TEXT NOT NULL,
  examples TEXT DEFAULT '', rule TEXT NOT NULL, water_summer REAL NOT NULL, water_winter REAL,
  light_min INTEGER, light_max INTEGER, min_temp REAL,
  feed_text TEXT DEFAULT '', feed_days INTEGER, feed_months TEXT DEFAULT '',
  repot_days INTEGER, repot_months TEXT DEFAULT '', prune_months TEXT DEFAULT '',
  care_note TEXT DEFAULT '', sort INTEGER DEFAULT 100);
CREATE TABLE places (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, room TEXT DEFAULT '', outdoor INTEGER DEFAULT 0,
  covered INTEGER DEFAULT 0, window TEXT DEFAULT '-', distance_cm INTEGER, curtain INTEGER DEFAULT 0,
  light INTEGER NOT NULL, light_auto INTEGER DEFAULT 1, heater INTEGER DEFAULT 0, min_temp REAL,
  note TEXT DEFAULT '');
CREATE TABLE products (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, kind TEXT DEFAULT '', npk TEXT DEFAULT '',
  dose TEXT DEFAULT '', expires TEXT, note TEXT DEFAULT '');
CREATE TABLE plants (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, species TEXT DEFAULT '', botanical TEXT DEFAULT '',
  category_id INTEGER NOT NULL REFERENCES categories(id),
  place_id INTEGER REFERENCES places(id) ON DELETE SET NULL,
  photo TEXT, pot_cm REAL, pot_material TEXT DEFAULT 'kunststoff', drainage INTEGER DEFAULT 1,
  substrate TEXT DEFAULT '', rule TEXT NOT NULL, amount TEXT DEFAULT '', water_method TEXT DEFAULT '',
  base_summer REAL NOT NULL, base_winter REAL, water_summer REAL NOT NULL, water_winter REAL,
  next_check TEXT NOT NULL, last_watered TEXT, at_limit INTEGER DEFAULT 0, moist_streak INTEGER DEFAULT 0,
  product_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
  light_min INTEGER, light_max INTEGER, min_temp REAL,
  toxic TEXT DEFAULT '', tags TEXT DEFAULT '', status TEXT DEFAULT 'gesund',
  acquired_on TEXT, acquired_from TEXT DEFAULT '', repotted_on TEXT, note TEXT DEFAULT '',
  archived_on TEXT, archive_reason TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE tasks (
  id INTEGER PRIMARY KEY, plant_id INTEGER REFERENCES plants(id) ON DELETE CASCADE,
  kind TEXT NOT NULL, title TEXT NOT NULL, interval_days INTEGER NOT NULL, months TEXT DEFAULT '',
  next_due TEXT NOT NULL, note TEXT DEFAULT '', active INTEGER DEFAULT 1);
CREATE TABLE events (
  id INTEGER PRIMARY KEY, plant_id INTEGER REFERENCES plants(id) ON DELETE CASCADE,
  task_id INTEGER, kind TEXT NOT NULL, title TEXT NOT NULL, day TEXT NOT NULL, person TEXT DEFAULT '',
  note TEXT DEFAULT '', before TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX events_plant ON events(plant_id, id);
CREATE TABLE photos (
  id INTEGER PRIMARY KEY, plant_id INTEGER NOT NULL REFERENCES plants(id) ON DELETE CASCADE,
  file TEXT NOT NULL, day TEXT NOT NULL, note TEXT DEFAULT '');
CREATE TABLE problems (
  id INTEGER PRIMARY KEY, plant_id INTEGER NOT NULL REFERENCES plants(id) ON DELETE CASCADE,
  symptom TEXT NOT NULL, cause TEXT DEFAULT '', treatment TEXT DEFAULT '', repeat_days INTEGER,
  next_due TEXT, opened TEXT NOT NULL, closed TEXT);
CREATE TABLE trips (id INTEGER PRIMARY KEY, start TEXT NOT NULL, end TEXT NOT NULL);
CREATE TABLE readings (
  id INTEGER PRIMARY KEY, plant_id INTEGER REFERENCES plants(id) ON DELETE CASCADE,
  place_id INTEGER REFERENCES places(id) ON DELETE CASCADE, kind TEXT NOT NULL, value REAL NOT NULL,
  unit TEXT NOT NULL, at TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'manuell');
CREATE INDEX readings_plant ON readings(plant_id, kind, at);
""", """
-- AUTOINCREMENT never reuses an id, so the phone of a removed person cannot turn into someone new.
CREATE TABLE people_new (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE);
INSERT INTO people_new SELECT id, name FROM people;
DROP TABLE people;
ALTER TABLE people_new RENAME TO people;
""", """
ALTER TABLE places ADD COLUMN view INTEGER DEFAULT 0;
ALTER TABLE places ADD COLUMN lamp_hours REAL DEFAULT 0;
ALTER TABLE places ADD COLUMN capacity INTEGER;
ALTER TABLE plants ADD COLUMN moved_on TEXT;
CREATE TABLE dismissed (key TEXT PRIMARY KEY);
""", """
ALTER TABLE places ADD COLUMN large_window INTEGER DEFAULT 0;
""", """
DROP TABLE dismissed;
""", """
-- Light in four levels as on plant labels (before: five), and optionally set by hand for each month.
UPDATE plants SET light_min=CASE light_min WHEN 3 THEN 2 WHEN 4 THEN 3 WHEN 5 THEN 4 ELSE light_min END,
  light_max=CASE light_max WHEN 3 THEN 2 WHEN 4 THEN 3 WHEN 5 THEN 4 ELSE light_max END;
UPDATE categories SET light_min=CASE light_min WHEN 3 THEN 2 WHEN 4 THEN 3 WHEN 5 THEN 4 ELSE light_min END,
  light_max=CASE light_max WHEN 3 THEN 2 WHEN 4 THEN 3 WHEN 5 THEN 4 ELSE light_max END;
UPDATE places SET light=CASE light WHEN 3 THEN 2 WHEN 4 THEN 3 WHEN 5 THEN 4 ELSE light END;
UPDATE places SET covered=0 WHERE outdoor=0;
ALTER TABLE places ADD COLUMN months TEXT DEFAULT '';
ALTER TABLE places DROP COLUMN view;
ALTER TABLE places DROP COLUMN lamp_hours;
ALTER TABLE places DROP COLUMN capacity;
"""]


def open_db() -> sqlite3.Connection:
    con = sqlite3.connect(DATA / DB_NAME, timeout=30, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


@contextmanager
def session():
    """Commits when the block succeeds, rolls back when it fails."""
    con = open_db()
    try:
        yield con
        con.commit()
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()


def init():
    from . import services, where
    from .catalog import CATEGORIES, HOUSE_TASKS
    from .clock import today
    (DATA / PHOTOS).mkdir(parents=True, exist_ok=True)
    con = open_db()
    con.execute("PRAGMA journal_mode=WAL")
    version = con.execute("PRAGMA user_version").fetchone()[0]
    for i, sql in enumerate(MIGRATIONS[version:], start=version + 1):
        con.executescript(f"BEGIN;{sql};PRAGMA user_version={i};COMMIT;")
    if version == 0:
        for n, c in enumerate(CATEGORIES):
            insert(con, "categories", {**c, "sort": n})
        for t in HOUSE_TASKS:
            first = today() + timedelta(days=t["first"])
            insert(con, "tasks", {**{k: v for k, v in t.items() if k != "first"}, "next_due": first.isoformat()})
        put(con, "secret", secrets.token_hex(32))
        put(con, "ntfy_topic", "planthub-" + secrets.token_hex(12))
        put(con, "ntfy_server", "https://ntfy.sh")
        put(con, "remind_at", "08:30")
        put(con, "base_url", "http://planthub.local:8080")
    where.load(get_json(con, "town"))
    if where.current.name:  # the estimate may have improved with an update
        services.refresh_light(con)
    con.commit()
    con.close()


def get(con, key, default=""):
    row = con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row[0] if row and row[0] is not None else default


def put(con, key, value):
    con.execute("INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, value))


def get_json(con, key, default=None):
    raw = get(con, key)
    return json.loads(raw) if raw else default


# Column names always come from code, never from a request.
def insert(con, table, values: dict) -> int:
    cols = ",".join(values)
    marks = ",".join("?" * len(values))
    return con.execute(f"INSERT INTO {table}({cols}) VALUES({marks})", tuple(values.values())).lastrowid


def update(con, table, row_id, values: dict):
    sets = ",".join(f"{c}=?" for c in values)
    con.execute(f"UPDATE {table} SET {sets} WHERE id=?", (*values.values(), row_id))


def one(con, sql, *args):
    return con.execute(sql, args).fetchone()


def rows(con, sql, *args):
    return con.execute(sql, args).fetchall()
