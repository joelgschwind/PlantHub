"""Free online services. Every call may fail; callers must carry on without the answer."""
import json
import logging

import httpx

from . import db
from .clock import now

log = logging.getLogger("planthub")
TIMEOUT = httpx.Timeout(20, connect=8)


class OnlineError(Exception):
    pass


def notify(con, title, message, urgent=False):
    """Sends one push message through ntfy."""
    server, topic = db.get(con, "ntfy_server").rstrip("/"), db.get(con, "ntfy_topic")
    if not server or not topic:
        raise OnlineError("ntfy ist nicht eingerichtet.")
    body = {"topic": topic, "title": title, "message": message, "tags": ["seedling"],
            "priority": 4 if urgent else 3}
    if db.get(con, "base_url"):
        body["click"] = db.get(con, "base_url")
    try:
        httpx.post(server, json=body, timeout=TIMEOUT).raise_for_status()
    except httpx.HTTPError as e:
        raise OnlineError(f"Nachricht konnte nicht gesendet werden ({type(e).__name__}).") from e


def find_town(name):
    try:
        r = httpx.get("https://geocoding-api.open-meteo.com/v1/search", timeout=TIMEOUT,
                      params={"name": name, "count": 1, "language": "de"})
        r.raise_for_status()
        hits = r.json().get("results") or []
    except (httpx.HTTPError, ValueError) as e:
        raise OnlineError("Der Wetterdienst ist nicht erreichbar.") from e
    if not hits:
        raise OnlineError(f"Ort «{name}» wurde nicht gefunden.")
    h = hits[0]
    label = ", ".join(x for x in (h["name"], h.get("admin1"), h.get("country_code")) if x)
    return {"name": label, "lat": round(h["latitude"], 2), "lon": round(h["longitude"], 2)}


def fetch_weather(con):
    town = db.get_json(con, "town")
    if not town:
        return None
    try:
        r = httpx.get("https://api.open-meteo.com/v1/forecast", timeout=TIMEOUT, params={
            "latitude": town["lat"], "longitude": town["lon"], "timezone": "Europe/Zurich",
            "past_days": 1, "forecast_days": 3,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum"})
        r.raise_for_status()
        d = r.json()["daily"]
        days = {day: {"max": hi, "min": lo, "rain": rain} for day, hi, lo, rain in zip(
            d["time"], d["temperature_2m_max"], d["temperature_2m_min"], d["precipitation_sum"])}
    except (httpx.HTTPError, ValueError, KeyError) as e:
        raise OnlineError("Der Wetterdienst ist nicht erreichbar.") from e
    data = {"at": now().isoformat(timespec="minutes"), "days": days}
    db.put(con, "weather", json.dumps(data))
    return data


def identify(key, jpeg: bytes):
    try:
        r = httpx.post("https://my-api.plantnet.org/v2/identify/all", timeout=httpx.Timeout(45, connect=8),
                       params={"api-key": key, "lang": "de", "nb-results": 3},
                       files={"images": ("plant.jpg", jpeg, "image/jpeg")}, data={"organs": "auto"})
    except httpx.HTTPError as e:
        raise OnlineError("Pl@ntNet ist nicht erreichbar.") from e
    if r.status_code == 404:
        return []
    if r.status_code in (401, 403):
        raise OnlineError("Pl@ntNet lehnt den Schlüssel ab. Bitte in den Einstellungen prüfen.")
    if r.status_code == 429:
        raise OnlineError("Das Tageslimit von Pl@ntNet ist erreicht.")
    if r.status_code != 200:
        raise OnlineError(f"Pl@ntNet meldet einen Fehler ({r.status_code}).")
    out = []
    for hit in r.json().get("results", [])[:3]:
        s = hit["species"]
        out.append({"score": round(hit["score"] * 100), "botanical": s["scientificNameWithoutAuthor"],
                    "name": (s.get("commonNames") or [""])[0]})
    return out
