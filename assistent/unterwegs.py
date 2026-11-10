"""Kostenlose Helfer ohne API-Schlüssel: Wetter, Orte & Öffnungszeiten, ÖPNV, Fahrzeit.

Quellen: Open-Meteo (Wetter), OpenStreetMap Nominatim + Overpass (Orte), OSRM-Server von
openstreetmap.de (Routen), transport.rest (Bahn, S-/U-Bahn, Tram, Bus).
"""

from __future__ import annotations

import asyncio
import math
import re
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

USER_AGENT = "privater-sprachassistent/1.0"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
OVERPASS = "https://overpass-api.de/api/interpreter"
OPEN_METEO = "https://api.open-meteo.com/v1/forecast"
OSRM = "https://routing.openstreetmap.de/routed-{profil}/route/v1/driving/{a};{b}"

WETTER_CODES = {
    0: "klar", 1: "überwiegend klar", 2: "teils bewölkt", 3: "bedeckt", 45: "Nebel", 48: "Nebel mit Reif",
    51: "leichter Niesel", 53: "Niesel", 55: "starker Niesel", 56: "gefrierender Niesel", 57: "gefrierender Niesel",
    61: "leichter Regen", 63: "Regen", 65: "starker Regen", 66: "gefrierender Regen", 67: "gefrierender Regen",
    71: "leichter Schneefall", 73: "Schneefall", 75: "starker Schneefall", 77: "Schneegriesel",
    80: "leichte Schauer", 81: "Schauer", 82: "heftige Schauer", 85: "Schneeschauer", 86: "starke Schneeschauer",
    95: "Gewitter", 96: "Gewitter mit Hagel", 99: "schweres Gewitter mit Hagel",
}

# Häufige Wörter -> OpenStreetMap-Kategorie, damit „Apotheke“ auch Läden ohne das Wort im Namen findet.
KATEGORIEN = {
    "apotheke": ("amenity", "pharmacy"), "supermarkt": ("shop", "supermarket"), "tankstelle": ("amenity", "fuel"),
    "bäcker": ("shop", "bakery"), "bäckerei": ("shop", "bakery"), "restaurant": ("amenity", "restaurant"),
    "café": ("amenity", "cafe"), "cafe": ("amenity", "cafe"), "bar": ("amenity", "bar"), "kneipe": ("amenity", "pub"),
    "arzt": ("amenity", "doctors"), "hausarzt": ("amenity", "doctors"), "zahnarzt": ("amenity", "dentist"),
    "krankenhaus": ("amenity", "hospital"), "bank": ("amenity", "bank"), "geldautomat": ("amenity", "atm"),
    "post": ("amenity", "post_office"), "drogerie": ("shop", "chemist"), "baumarkt": ("shop", "doityourself"),
    "fitnessstudio": ("leisure", "fitness_centre"), "gym": ("leisure", "fitness_centre"), "kino": ("amenity", "cinema"),
    "friseur": ("shop", "hairdresser"), "imbiss": ("amenity", "fast_food"), "döner": ("cuisine", "kebab"),
    "pizza": ("cuisine", "pizza"), "biergarten": ("amenity", "biergarten"), "kiosk": ("shop", "kiosk"),
    "späti": ("shop", "convenience"), "spielplatz": ("leisure", "playground"), "schwimmbad": ("leisure", "swimming_pool"),
    "tierarzt": ("amenity", "veterinary"), "werkstatt": ("shop", "car_repair"), "fahrradladen": ("shop", "bicycle"),
    "elektronik": ("shop", "electronics"), "getränkemarkt": ("shop", "beverages"), "metzger": ("shop", "butcher"),
    "bücherei": ("amenity", "library"), "bibliothek": ("amenity", "library"), "parkhaus": ("amenity", "parking"),
    "ladesäule": ("amenity", "charging_station"), "toilette": ("amenity", "toilets"),
}

_KOORD = re.compile(r"^\s*(-?\d{1,2}\.\d+)\s*,\s*(-?\d{1,3}\.\d+)\s*$")


class UnterwegsFehler(RuntimeError):
    pass


def _abstand_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


class Unterwegs:
    def __init__(self, http: httpx.AsyncClient, stadt: str = "", zuhause: str = "", zeitzone: str = "Europe/Berlin",
                 oepnv_api: str = "https://v6.db.transport.rest"):
        self.http = http
        self.stadt = stadt
        self.zuhause = zuhause
        self.tz = ZoneInfo(zeitzone)
        self.tz_name = zeitzone
        self.oepnv_api = oepnv_api.rstrip("/")
        self._geo_cache: dict[str, tuple[float, float, str]] = {}
        self._nominatim_lock = asyncio.Lock()
        self._nominatim_zuletzt = 0.0

    async def _get(self, url: str, **kw) -> httpx.Response:
        r = await self.http.get(url, headers={"User-Agent": USER_AGENT}, timeout=15, **kw)
        if r.status_code >= 400:
            raise UnterwegsFehler(f"{url.split('/')[2]} antwortet mit {r.status_code}")
        return r

    # ------------------------------------------------------------------ Orte finden

    async def verorten(self, ort: str = "") -> tuple[float, float, str]:
        """Text, 'lat,lon' oder leer (= Zuhause bzw. Stadt) -> Koordinaten."""
        ort = (ort or "").strip()
        if not ort or ort.lower() in {"hier", "zuhause", "daheim", "zu hause"}:
            ort = self.zuhause or self.stadt
            if not ort:
                raise UnterwegsFehler("Kein Ort angegeben und ASSISTENT_STADT ist nicht gesetzt.")
        if m := _KOORD.match(ort):
            return float(m.group(1)), float(m.group(2)), ort
        if ort in self._geo_cache:
            return self._geo_cache[ort]
        async with self._nominatim_lock:  # Nominatim erlaubt höchstens 1 Anfrage pro Sekunde
            warten = 1.1 - (time.monotonic() - self._nominatim_zuletzt)
            if warten > 0:
                await asyncio.sleep(warten)
            try:
                treffer = await self._nominatim(ort)
                if not treffer and self.stadt and self.stadt.lower() not in ort.lower():
                    treffer = await self._nominatim(f"{ort}, {self.stadt}")
            finally:
                self._nominatim_zuletzt = time.monotonic()
        if not treffer:
            raise UnterwegsFehler(f"Ort {ort!r} nicht gefunden.")
        t = treffer[0]
        ergebnis = (float(t["lat"]), float(t["lon"]), t.get("display_name", ort))
        self._geo_cache[ort] = ergebnis
        return ergebnis

    async def _nominatim(self, q: str) -> list[dict]:
        r = await self._get(NOMINATIM, params={"q": q, "format": "jsonv2", "limit": "1", "accept-language": "de"})
        return r.json()

    async def orte_suchen(self, was: str, wo: str = "", radius_m: int = 1500) -> list[dict]:
        lat, lon, _ = await self.verorten(wo)
        radius_m = max(200, min(int(radius_m or 1500), 10000))
        wort = was.strip().lower()
        name_re = re.sub(r"[^\w\s\-&']", "", was).strip().replace("'", ".")
        if not name_re:
            raise UnterwegsFehler("Wonach soll ich suchen?")
        filter_ = [f'nwr(around:{radius_m},{lat},{lon})["name"~"{name_re}",i];']
        if wort in KATEGORIEN:
            k, v = KATEGORIEN[wort]
            filter_.append(f'nwr(around:{radius_m},{lat},{lon})["{k}"="{v}"];')
        query = f"[out:json][timeout:15];({''.join(filter_)});out center tags 40;"
        r = await self.http.post(OVERPASS, data={"data": query}, headers={"User-Agent": USER_AGENT}, timeout=20)
        if r.status_code >= 400:
            raise UnterwegsFehler(f"Ortssuche gerade nicht erreichbar ({r.status_code}).")
        orte = []
        for el in r.json().get("elements", []):
            tags = el.get("tags", {})
            if not tags.get("name") and wort not in KATEGORIEN:
                continue
            p_lat = el.get("lat") or el.get("center", {}).get("lat")
            p_lon = el.get("lon") or el.get("center", {}).get("lon")
            if p_lat is None:
                continue
            adresse = " ".join(x for x in (tags.get("addr:street"), tags.get("addr:housenumber")) if x)
            eintrag = {
                "name": tags.get("name", wort.capitalize()),
                "entfernung_m": round(_abstand_m((lat, lon), (p_lat, p_lon))),
            }
            if adresse:
                eintrag["adresse"] = adresse
            for quelle, ziel in (("opening_hours", "oeffnungszeiten"), ("phone", "telefon"),
                                 ("contact:phone", "telefon"), ("website", "website"), ("contact:website", "website")):
                if tags.get(quelle) and ziel not in eintrag:
                    eintrag[ziel] = tags[quelle]
            orte.append(eintrag)
        orte.sort(key=lambda o: o["entfernung_m"])
        return orte[:8]

    # ------------------------------------------------------------------ Wetter

    async def wetter(self, ort: str = "", tage: int = 3) -> dict:
        lat, lon, name = await self.verorten(ort)
        tage = max(1, min(int(tage or 3), 14))
        r = await self._get(
            OPEN_METEO,
            params={
                "latitude": lat, "longitude": lon, "timezone": self.tz_name, "forecast_days": tage,
                "current": "temperature_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m",
                "hourly": "temperature_2m,precipitation_probability,weather_code",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,"
                         "precipitation_sum,sunrise,sunset",
            },
        )
        d = r.json()
        c = d.get("current", {})
        jetzt = datetime.now(self.tz).replace(tzinfo=None)
        stunden = []
        h = d.get("hourly", {})
        for i, zeit in enumerate(h.get("time", [])):
            t = datetime.fromisoformat(zeit)
            if t < jetzt.replace(minute=0, second=0, microsecond=0) or len(stunden) >= 8:
                continue
            if (t.hour % 3) and stunden:
                continue
            stunden.append(
                f"{t:%H} Uhr: {round(h['temperature_2m'][i])}°, {WETTER_CODES.get(h['weather_code'][i], '?')}, "
                f"Regen {h['precipitation_probability'][i]}%"
            )
        dd = d.get("daily", {})
        tage_out = []
        for i, datum in enumerate(dd.get("time", [])):
            tage_out.append(
                f"{datum}: {round(dd['temperature_2m_min'][i])} bis {round(dd['temperature_2m_max'][i])}°, "
                f"{WETTER_CODES.get(dd['weather_code'][i], '?')}, Regenrisiko {dd['precipitation_probability_max'][i]}% "
                f"({dd['precipitation_sum'][i]} mm), Sonne {dd['sunrise'][i][-5:]}–{dd['sunset'][i][-5:]}"
            )
        return {
            "ort": name.split(",")[0],
            "jetzt": f"{round(c.get('temperature_2m', 0))}° (gefühlt {round(c.get('apparent_temperature', 0))}°), "
                     f"{WETTER_CODES.get(c.get('weather_code'), '?')}, Wind {round(c.get('wind_speed_10m', 0))} km/h",
            "naechste_stunden": stunden,
            "tage": tage_out,
        }

    async def wetter_daten(self, ort: str = "") -> dict:
        """Strukturiert für die App: jetzt, die nächsten Stunden und die nächsten Tage."""
        lat, lon, name = await self.verorten(ort)
        r = await self._get(
            OPEN_METEO,
            params={
                "latitude": lat, "longitude": lon, "timezone": self.tz_name, "forecast_days": 6,
                "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m,is_day",
                "hourly": "temperature_2m,precipitation_probability,weather_code,is_day",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset",
            },
        )
        d = r.json()
        c, h, dd = d.get("current", {}), d.get("hourly", {}), d.get("daily", {})
        jetzt = datetime.now(self.tz).replace(tzinfo=None, minute=0, second=0, microsecond=0)
        stunden = []
        for i, zeit in enumerate(h.get("time", [])):
            t = datetime.fromisoformat(zeit)
            if t < jetzt or len(stunden) >= 12:
                continue
            stunden.append({"zeit": "Jetzt" if t == jetzt else f"{t:%H}", "temp": round(h["temperature_2m"][i]),
                            "code": h["weather_code"][i], "regen": h["precipitation_probability"][i] or 0,
                            "tag": bool(h.get("is_day", [1] * (i + 1))[i])})
        tage = [{"datum": datum, "min": round(dd["temperature_2m_min"][i]), "max": round(dd["temperature_2m_max"][i]),
                 "code": dd["weather_code"][i], "regen": dd["precipitation_probability_max"][i] or 0}
                for i, datum in enumerate(dd.get("time", []))]
        code = c.get("weather_code")
        return {
            "ort": name.split(",")[0], "temp": round(c.get("temperature_2m", 0)),
            "gefuehlt": round(c.get("apparent_temperature", 0)), "code": code, "text": WETTER_CODES.get(code, ""),
            "wind": round(c.get("wind_speed_10m", 0)), "tag": bool(c.get("is_day", 1)),
            "max": tage[0]["max"] if tage else None, "min": tage[0]["min"] if tage else None,
            "regen": tage[0]["regen"] if tage else 0,
            "sonnenaufgang": (dd.get("sunrise") or [""])[0][-5:], "sonnenuntergang": (dd.get("sunset") or [""])[0][-5:],
            "stunden": stunden, "tage": tage,
        }

    # ------------------------------------------------------------------ Fahrzeit

    async def fahrzeit(self, von: str, nach: str, mit: str = "auto") -> dict:
        profil = {"auto": "car", "fahrrad": "bike", "rad": "bike", "zu fuß": "foot", "fuss": "foot", "laufen": "foot"}.get(
            (mit or "auto").lower(), "car"
        )
        (a_lat, a_lon, a_name), (b_lat, b_lon, b_name) = await self.verorten(von), await self.verorten(nach)
        url = OSRM.format(profil=profil, a=f"{a_lon},{a_lat}", b=f"{b_lon},{b_lat}")
        d = (await self._get(url, params={"overview": "false"})).json()
        if d.get("code") != "Ok" or not d.get("routes"):
            raise UnterwegsFehler("Keine Route gefunden.")
        route = d["routes"][0]
        return {
            "von": a_name.split(",")[0],
            "nach": b_name.split(",")[0],
            "mit": mit or "auto",
            "minuten": round(route["duration"] / 60),
            "km": round(route["distance"] / 1000, 1),
            "hinweis": "ohne aktuelle Verkehrslage" if profil == "car" else "",
        }

    # ------------------------------------------------------------------ ÖPNV

    async def _haltestelle(self, name: str) -> dict:
        if not name and (self.zuhause or self.stadt):
            name = self.zuhause or self.stadt
        r = await self._get(
            f"{self.oepnv_api}/locations", params={"query": name, "results": "1", "addresses": "false", "poi": "false"}
        )
        treffer = [x for x in r.json() if x.get("type") in ("stop", "station")]
        if not treffer:
            raise UnterwegsFehler(f"Haltestelle {name!r} nicht gefunden.")
        return treffer[0]

    def _uhr(self, iso: str | None) -> str:
        if not iso:
            return "?"
        return datetime.fromisoformat(iso).astimezone(self.tz).strftime("%H:%M")

    async def abfahrten(self, haltestelle: str, minuten: int = 30) -> dict:
        h = await self._haltestelle(haltestelle)
        r = await self._get(
            f"{self.oepnv_api}/stops/{h['id']}/departures",
            params={"duration": str(max(5, min(int(minuten or 30), 120))), "results": "15"},
        )
        daten = r.json()
        liste = daten.get("departures", daten) if isinstance(daten, dict) else daten
        out = []
        for a in liste[:15]:
            if a.get("cancelled"):
                status = "fällt aus"
            else:
                delay = round((a.get("delay") or 0) / 60)
                status = f"+{delay} min" if delay > 0 else "pünktlich"
            out.append(
                f"{self._uhr(a.get('when') or a.get('plannedWhen'))} {a.get('line', {}).get('name', '?')} "
                f"Richtung {a.get('direction', '?')} ({status})"
                + (f", Gleis {a['platform']}" if a.get("platform") else "")
            )
        return {"haltestelle": h.get("name"), "abfahrten": out}

    async def verbindung(self, von: str, nach: str, abfahrt: str = "") -> dict:
        a, b = await self._haltestelle(von), await self._haltestelle(nach)
        params = {"from": a["id"], "to": b["id"], "results": "3", "stopovers": "false"}
        if abfahrt:
            dt = datetime.fromisoformat(abfahrt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=self.tz)
            params["departure"] = dt.isoformat()
        d = (await self._get(f"{self.oepnv_api}/journeys", params=params)).json()
        fahrten = []
        for j in d.get("journeys", [])[:3]:
            teile = []
            for leg in j.get("legs", []):
                if leg.get("walking"):
                    if leg.get("distance"):
                        teile.append(f"{leg['distance']} m zu Fuß")
                    continue
                teile.append(
                    f"{self._uhr(leg.get('departure'))} {leg.get('line', {}).get('name', '?')} "
                    f"ab {leg.get('origin', {}).get('name', '?')} bis {leg.get('destination', {}).get('name', '?')} "
                    f"an {self._uhr(leg.get('arrival'))}"
                )
            legs = j.get("legs", [])
            if legs:
                fahrten.append(
                    {"ab": self._uhr(legs[0].get("departure")), "an": self._uhr(legs[-1].get("arrival")), "weg": teile}
                )
        return {"von": a.get("name"), "nach": b.get("name"), "verbindungen": fahrten}
