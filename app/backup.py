"""Nightly backup, full export and restore.

Restore: docker compose run --rm planthub python -m app.backup restore /backup/planthub-2027-01-31.db
"""
import re
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from pathlib import Path

from .clock import today
from .db import BACKUP, DATA, DB_NAME, PHOTOS

KEEP = 14


def copy_db(target: Path):
    """Uses SQLite's own backup, which is consistent even while the app is writing."""
    src, dst = sqlite3.connect(DATA / DB_NAME), sqlite3.connect(target)
    try:
        src.backup(dst)
        if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("Backup database is damaged")
    finally:
        src.close()
        dst.close()


def nightly() -> Path:
    (BACKUP / PHOTOS).mkdir(parents=True, exist_ok=True)
    target = BACKUP / f"planthub-{today().isoformat()}.db"
    part = target.with_suffix(".part")
    part.unlink(missing_ok=True)
    copy_db(part)
    part.replace(target)
    for f in (DATA / PHOTOS).glob("*.jpg"):
        if not (BACKUP / PHOTOS / f.name).exists():
            shutil.copy2(f, BACKUP / PHOTOS / f.name)
    for old in sorted(BACKUP.glob("planthub-????-??-??.db"))[:-KEEP]:
        old.unlink()
    return target


def export_zip() -> Path:
    with tempfile.TemporaryDirectory() as tmp:
        copy_db(Path(tmp) / DB_NAME)
        out = Path(tempfile.mkstemp(suffix=".zip")[1])
        with zipfile.ZipFile(out, "w") as z:
            z.write(Path(tmp) / DB_NAME, DB_NAME, zipfile.ZIP_DEFLATED)
            for f in (DATA / PHOTOS).glob("*.jpg"):
                z.write(f, f"{PHOTOS}/{f.name}")
    return out


def restore(source: Path):
    """Accepts a nightly .db file (photos come from its folder) or an exported .zip."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        if source.suffix == ".zip":
            with zipfile.ZipFile(source) as z:
                for name in z.namelist():
                    if name == DB_NAME or re.fullmatch(PHOTOS + r"/[\w]+\.jpg", name):
                        z.extract(name, tmp)
            db_file, photos = tmp / DB_NAME, tmp / PHOTOS
        else:
            db_file, photos = source, source.parent / PHOTOS
        con = sqlite3.connect(f"file:{db_file}?mode=ro", uri=True)
        ok = con.execute("PRAGMA integrity_check").fetchone()[0] == "ok" and \
            con.execute("SELECT count(*) FROM sqlite_master WHERE name='plants'").fetchone()[0] == 1
        con.close()
        if not ok:
            raise SystemExit("This file is not a valid PlantHub backup.")
        (DATA / PHOTOS).mkdir(parents=True, exist_ok=True)
        current = DATA / DB_NAME
        if current.exists():
            copy_db(DATA / "before-restore.db")
        for suffix in ("-wal", "-shm"):
            (DATA / (DB_NAME + suffix)).unlink(missing_ok=True)
        shutil.copy2(db_file, current)
        if photos.exists():
            for f in photos.glob("*.jpg"):
                shutil.copy2(f, DATA / PHOTOS / f.name)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "restore":
        raise SystemExit(__doc__)
    restore(Path(sys.argv[2]))
    print("Restored. The previous database was kept as before-restore.db.")
