import json
from datetime import datetime, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import anthropic
import httpx
import pytest
from fastapi.testclient import TestClient

from assistent.agent import Assistent
from assistent.app import create_app
from assistent.gedaechtnis import DateiGedaechtnis
from assistent.google import GoogleClient, Kalender
from assistent.tools import Werkzeuge
from assistent.unterwegs import Unterwegs

from test_assistent import TOKEN, FakeClaude, FakeNetz, antwort, frage, settings, text, tool

TZ = ZoneInfo("Europe/Berlin")


@pytest.fixture
def anyio_backend():
    return "asyncio"


def netz_mit(routen: dict):
    """FakeNetz, das für bestimmte URL-Teile feste JSON-Antworten liefert."""
    basis = FakeNetz()

    def handler(request: httpx.Request) -> httpx.Response:
        for teil, antwort_ in routen.items():
            if teil in str(request.url):
                basis.aufrufe.append(request)
                return httpx.Response(200, json=antwort_)
        return basis(request)

    handler.an = basis.an
    handler.aufrufe = basis.aufrufe
    return handler


@pytest.mark.anyio
async def test_wetter_und_orte_und_oepnv():
    jetzt = datetime.now(TZ).replace(minute=0, second=0, microsecond=0, tzinfo=None)
    stunden = [(jetzt + timedelta(hours=i)).isoformat(timespec="minutes") for i in range(12)]
    routen = {
        "nominatim": [{"lat": "48.137", "lon": "11.575", "display_name": "München, Bayern"}],
        "open-meteo": {
            "current": {"temperature_2m": 7.4, "apparent_temperature": 4.1, "weather_code": 61, "wind_speed_10m": 12},
            "hourly": {"time": stunden, "temperature_2m": [7] * 12, "precipitation_probability": [80] * 12, "weather_code": [61] * 12},
            "daily": {"time": ["2026-11-10"], "weather_code": [63], "temperature_2m_min": [3.2], "temperature_2m_max": [8.6],
                      "precipitation_probability_max": [90], "precipitation_sum": [4.1],
                      "sunrise": ["2026-11-10T07:20"], "sunset": ["2026-11-10T16:40"]},
        },
        "overpass": {"elements": [
            {"type": "node", "lat": 48.140, "lon": 11.560, "tags": {"name": "Edeka Bahnhof", "opening_hours": "Mo-Sa 06:00-23:00",
                                                                     "addr:street": "Bayerstraße", "addr:housenumber": "10"}},
            {"type": "way", "center": {"lat": 48.1371, "lon": 11.5751}, "tags": {"name": "Edeka Mitte"}},
        ]},
        "/locations": [{"type": "stop", "id": "8004158", "name": "München-Feldmoching"}],
        "/departures": {"departures": [
            {"when": "2026-11-10T10:31:00+01:00", "delay": 120, "line": {"name": "S 1"}, "direction": "Freising", "platform": "1"},
            {"when": "2026-11-10T10:35:00+01:00", "cancelled": True, "line": {"name": "U 2"}, "direction": "Messestadt Ost"},
        ]},
    }
    netz = netz_mit(routen)
    async with httpx.AsyncClient(transport=httpx.MockTransport(netz)) as http:
        u = Unterwegs(http, stadt="München")
        w = await u.wetter("", 1)
        assert w["ort"] == "München" and "leichter Regen" in w["jetzt"] and "gefühlt 4°" in w["jetzt"]
        assert w["naechste_stunden"] and "Regen 80%" in w["naechste_stunden"][0]
        assert "3 bis 9°" in w["tage"][0]

        orte = await u.orte_suchen("Edeka", "Hauptbahnhof München")
        assert [o["name"] for o in orte] == ["Edeka Mitte", "Edeka Bahnhof"]  # nach Entfernung sortiert
        assert orte[1]["oeffnungszeiten"] == "Mo-Sa 06:00-23:00" and orte[1]["adresse"] == "Bayerstraße 10"
        overpass_query = [a for a in netz.aufrufe if "overpass" in str(a.url)][0].content.decode()
        assert "Edeka" in overpass_query

        ab = await u.abfahrten("Feldmoching")
        assert ab["abfahrten"][0] == "10:31 S 1 Richtung Freising (+2 min), Gleis 1"
        assert "fällt aus" in ab["abfahrten"][1]

        # Koordinaten werden direkt benutzt, ohne Nominatim
        vorher = len(netz.an("nominatim"))
        assert (await u.verorten("48.1,11.5"))[:2] == (48.1, 11.5)
        assert len(netz.an("nominatim")) == vorher


@pytest.mark.anyio
async def test_kategorie_suche_findet_auch_ohne_namen():
    netz = netz_mit({"overpass": {"elements": []}})
    async with httpx.AsyncClient(transport=httpx.MockTransport(netz)) as http:
        await Unterwegs(http).orte_suchen("Apotheke", "48.1,11.5")
    q = netz.an("overpass")[0].content.decode()
    assert "amenity" in q and "pharmacy" in q


def _assistent(werkzeuge, claude, model="claude-haiku-5-5"):
    return Assistent(claude, werkzeuge, model=model, name="Theo")


@pytest.mark.anyio
async def test_termin_loeschen_nur_nach_zustimmung():
    netz = netz_mit({"/events/abc": {"id": "abc", "summary": "Zahnarzt"}})
    async with httpx.AsyncClient(transport=httpx.MockTransport(netz)) as http:
        k = Kalender(GoogleClient("a", "b", "c", http), "Europe/Berlin")
        claude = FakeClaude([
            antwort(tool("termin_loeschen", {"id": "primary::abc"})),
            antwort(text("Soll ich den Zahnarzt-Termin löschen?")),
            antwort(tool("bestaetigt_ausfuehren", {})),
            antwort(text("Gelöscht.")),
        ])
        a = _assistent(Werkzeuge(kalender=k), claude)
        assert (await a.frage("Lösch den Zahnarzt")).endswith("?")
        assert not [x for x in netz.aufrufe if x.method == "DELETE"]
        assert await a.frage("ja") == "Gelöscht."
    deletes = [x for x in netz.aufrufe if x.method == "DELETE"]
    assert len(deletes) == 1 and str(deletes[0].url).endswith("/calendars/primary/events/abc")


@pytest.mark.anyio
async def test_gedaechtnis_wird_gemerkt_und_beim_naechsten_gespraech_mitgegeben(tmp_path):
    ged = DateiGedaechtnis(str(tmp_path))
    claude = FakeClaude([
        antwort(tool("merken", {"text": "Auto steht im Parkhaus Ebene 3"})),
        antwort(text("Gemerkt.")),
        antwort(text("Ebene 3.")),
    ])
    a = _assistent(Werkzeuge(gedaechtnis=ged), claude)
    assert await a.frage("Merk dir, mein Auto steht auf Ebene 3") == "Gemerkt."
    a.gespraech.zuletzt = 0  # neues Gespräch erzwingen
    await a.frage("Wo steht mein Auto?")
    erste_nachricht = claude.anfragen[2]["messages"][0]["content"]
    assert "Auto steht im Parkhaus Ebene 3" in erste_nachricht and erste_nachricht.rstrip().endswith("Wo steht mein Auto?")
    assert json.loads((tmp_path / "gedaechtnis.json").read_text())[0]["text"] == "Fakt: Auto steht im Parkhaus Ebene 3"


def test_erinnerung_kommt_in_den_planer():
    morgen = (datetime.now(TZ) + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)
    claude = FakeClaude([
        antwort(tool("erinnerung", {"text": "Müll rausbringen", "wann": morgen.strftime("%Y-%m-%dT%H:%M")})),
        antwort(text("Mach ich, morgen um acht.")),
    ])
    netz = FakeNetz()
    app = create_app(settings(), client=claude, http_transport=httpx.MockTransport(netz))
    with TestClient(app) as c:
        r = frage(c, "Erinner mich morgen um acht an den Müll")
        plaene = c.get("/api/geplant", params={"key": TOKEN}).json()
    assert r.text == "Mach ich, morgen um acht."
    assert plaene[0]["text"] == "Müll rausbringen" and plaene[0]["wann"].startswith(morgen.strftime("%Y-%m-%dT08:00"))


def test_standort_aus_kurzbefehl_landet_in_der_nachricht():
    claude = FakeClaude([antwort(text("Ok."))])
    app = create_app(settings(), client=claude, http_transport=httpx.MockTransport(FakeNetz()))
    with TestClient(app) as c:
        c.post("/frage", params={"key": TOKEN}, json={"text": "Wo ist die nächste Apotheke?",
                                                         "standort": {"latitude": 48.1234567, "longitude": 11.5}})
    assert "Standort 48.12346,11.50000" in claude.anfragen[0]["messages"][0]["content"]


def test_neue_webtools_fuer_groessere_modelle():
    w = Werkzeuge(websuche=True, stadt="München")
    typen = {t["name"]: t["type"] for t in w.definitionen("claude-sonnet-5-5") if "type" in t}
    assert typen == {"web_search": "web_search_20260209", "web_fetch": "web_fetch_20260209"}
    assert not [t for t in Werkzeuge(websuche=False).definitionen("x") if "type" in t]


@pytest.mark.anyio
async def test_ohne_webtools_weiter_wenn_modell_sie_ablehnt():
    fehler = anthropic.BadRequestError(
        "tool type web_fetch_20250910 is not supported",
        response=httpx.Response(400, request=httpx.Request("POST", "https://api.anthropic.com")),
        body=None,
    )
    calls = []

    async def create(**kw):
        calls.append([t.get("name") for t in kw["tools"]])
        if len(calls) == 1:
            raise fehler
        return antwort(text("Klappt."))

    claude = SimpleNamespace(messages=SimpleNamespace(create=create), beta=None)
    a = _assistent(Werkzeuge(websuche=True), claude)
    assert await a.frage("Hallo") == "Klappt."
    assert "web_search" in calls[0] and "web_search" not in calls[1]


def test_sonnet_und_opus_bekommen_fallback():
    claude = FakeClaude([antwort(text("Hi."))])
    app = create_app(settings(model="claude-sonnet-5-5"), client=claude, http_transport=httpx.MockTransport(FakeNetz()))
    with TestClient(app) as c:
        frage(c, "Hallo")
    assert claude.anfragen[0]["fallbacks"] == "default"
    assert claude.anfragen[0]["betas"] == ["server-side-fallback-2026-07-01"]
