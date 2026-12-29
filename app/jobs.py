"""Background jobs. One thread wakes every minute; each job remembers the day it last succeeded."""
import logging
import threading

from . import backup, db, online, services
from .clock import now, today

log = logging.getLogger("planthub")
_stop = threading.Event()


def _once_a_day(con, key):
    return db.get(con, f"job_{key}") != today().isoformat()


def _done(con, key):
    db.put(con, f"job_{key}", today().isoformat())


def refresh_weather():
    with db.session() as con:
        online.fetch_weather(con)


def morning_weather():
    with db.session() as con:
        if _once_a_day(con, "weather_rules") and today().isoformat() in \
                (db.get_json(con, "weather") or {}).get("days", {}):
            services.apply_weather(con)
            _done(con, "weather_rules")


def reminder():
    with db.session() as con:
        if not _once_a_day(con, "reminder"):
            return
        at = db.get(con, "remind_at", "08:30")
        clock = now().strftime("%H:%M")
        if clock < at:
            return
        # After a power cut late in the day the reminder is skipped, not sent at night.
        late = clock > f"{min(int(at[:2]) + 6, 23):02d}:59"
        text = services.reminder_text(services.today_view(con))
        paused = services.active_trip(con)
        if text and not late and not paused and db.get(con, "remind_on", "1") == "1":
            online.notify(con, "Pflanzen heute", text)
        _done(con, "reminder")


def frost():
    with db.session() as con:
        if now().hour < 18 or not _once_a_day(con, "frost"):
            return
        text = services.frost_alert(con)
        if text:
            online.notify(con, "Frostwarnung", text, urgent=True)
        _done(con, "frost")


def nightly_backup():
    with db.session() as con:
        if now().hour < 3 or not _once_a_day(con, "backup"):
            return
        previous = db.get(con, "backup_error")
    try:
        backup.nightly()
        error = ""
    except Exception as e:
        log.exception("Backup failed")
        error = f"{type(e).__name__}: {e}"
    with db.session() as con:
        db.put(con, "backup_error", error)
        _done(con, "backup")
        if not error:
            db.put(con, "backup_ok", now().strftime("%d.%m.%Y %H:%M"))
    if error and not previous:
        with db.session() as con:
            online.notify(con, "Backup fehlgeschlagen", "Bitte in den Einstellungen nachsehen.", urgent=True)


def _run(job, retry: dict, minute):
    """After a failure a job waits 10 minutes, so an outage does not cause a flood of requests."""
    if retry.get(job, 0) > minute:
        return
    try:
        job()
    except online.OnlineError as e:
        log.warning("%s: %s", job.__name__, e)
        retry[job] = minute + 10
    except Exception:
        log.exception("Job %s failed", job.__name__)
        retry[job] = minute + 10


def _loop():
    minute, next_weather, retry = 0, 0, {}
    while not _stop.is_set():
        if minute >= next_weather:
            _run(refresh_weather, retry, minute)
            next_weather = minute + 60
        for job in (morning_weather, reminder, frost, nightly_backup):
            _run(job, retry, minute)
        minute += 1
        _stop.wait(60)


def start():
    _stop.clear()
    threading.Thread(target=_loop, name="jobs", daemon=True).start()


def stop():
    _stop.set()
