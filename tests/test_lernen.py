import asyncio
import json
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
import pytest
from fastapi.testclient import TestClient

from assistent.ablage import DateiAblage, DriveAblage, Speicherstand
from assistent.app import create_app
from assistent.config import Settings
from assistent.google import GoogleClient
from assistent.planer import Planer, Verbrauch, artikel_schluessel

from test_assistent import TOKEN, FakeClaude, FakeNetz, antwort, text, tool

TZ = ZoneInfo("Europe/Berlin")


@pytest.fixture
def anyio_backend():
    return "asyncio"


def _app(claude, tmp_path, **extra):
    netz = FakeNetz()
    s = Settings(anthropic_api_key="x", token=TOKEN, nutzername="Marcos", daten_ordner=str(tmp_path),
                 adresse="https://theo.example", stimme="aus", ntfy_topic="theo-test", **extra)
    return create_app(s, client=claude, http_transport=httpx.MockTransport(netz)), netz


def _frage(c, t):
    return c.post("/frage", params={"key": TOKEN}, json={"text": t}).text


def _warte(bedingung, sekunden=3):
    for _ in range(sekunden * 20):
        if bedingung():
            return True
        time.sleep(0.05)
    return False


def test_theo_lernt_aus_korrektur_und_kennt_es_beim_naechsten_mal(tmp_path):
    claude = FakeClaude([antwort(text("Alles klar, ab jetzt mit Herz.")), antwort(text("Geht raus."))])
    claude.lernen = {"lernen": [{"art": "regel", "text": "Nachrichten an Jenny immer mit Herz-Emoji"}], "veraltet": []}
    app, _ = _app(claude, tmp_path)
    with TestClient(app) as c:
        _frage(c, "Nee, Nachrichten an Jenny bitte immer mit Herz")
        datei = tmp_path / "gedaechtnis.json"
        assert _warte(lambda: datei.exists() and "Herz" in datei.read_text())
        # Lernrunde bekam die Korrektur und Theos Antwort zu sehen
        lern = claude.lern_anfragen[0]["messages"][0]["content"]
        assert "Marcos: Nee, Nachrichten an Jenny bitte immer mit Herz" in lern and "Theo: Alles klar" in lern
        app.state.d.haupt.assistent.gespraech.zuletzt = 0
        _frage(c, "Schreib Jenny, dass ich gleich da bin")
        g = c.get("/api/gedaechtnis", params={"key": TOKEN}).json()
    erste = claude.anfragen[1]["messages"][0]["content"]
    assert "So will er's haben (immer befolgen):" in erste and "Regel: Nachrichten an Jenny immer mit Herz-Emoji" in erste
    assert g["eintraege"][0]["art"] == "regel" and g["eintraege"][0]["text"].startswith("Nachrichten an Jenny")


def test_lernrunde_ersetzt_veraltetes_und_ignoriert_kurze_bestaetigungen(tmp_path):
    claude = FakeClaude([antwort(text("Ok.")), antwort(text("Ok."))])
    app, _ = _app(claude, tmp_path)
    with TestClient(app) as c:
        ged = app.state.d.haupt.assistent.werkzeuge.gedaechtnis
        alt = asyncio.run(ged.merken("Regel: Drogerie kommt auf die DM-Liste"))
        claude.lernen = {"lernen": [{"art": "regel", "text": "Drogerie kommt auf die Rossmann-Liste"}], "veraltet": [alt]}
        _frage(c, "ja")  # zu kurz → keine Lernrunde
        time.sleep(0.2)
        assert not claude.lern_anfragen
        _frage(c, "Drogeriezeug ab jetzt bitte immer auf die Rossmann-Liste")
        assert _warte(lambda: "Rossmann" in (tmp_path / "gedaechtnis.json").read_text())
    texte = [e["text"] for e in json.loads((tmp_path / "gedaechtnis.json").read_text())]
    assert texte == ["Regel: Drogerie kommt auf die Rossmann-Liste"]


@pytest.mark.anyio
async def test_verbrauch_lernt_den_rhythmus(tmp_path):
    v = Verbrauch(Speicherstand(DateiAblage(str(tmp_path)), "verbrauch"))
    assert artikel_schluessel("Toilettenpapier 8 Rollen") == artikel_schluessel("toilettenpapier")
    erst = await v.notieren("Toilettenpapier", date(2026, 9, 1))
    assert "haelt_etwa_tage" not in erst
    await v.notieren("Toilettenpapier", date(2026, 9, 1))  # doppelt am selben Tag zählt nicht
    await v.notieren("Klopapier?", date(2026, 9, 2))
    await v.notieren("toilettenpapier", date(2026, 9, 22))
    info = await v.notieren("Toilettenpapier", date(2026, 10, 12))
    assert info["haelt_etwa_tage"] == 20 and info["naechstes_mal_leer"] == "2026-11-01"
    # bleibt nach „Neustart“ erhalten
    neu = Verbrauch(Speicherstand(DateiAblage(str(tmp_path)), "verbrauch"))
    assert (await neu.uebersicht())[0]["haelt_etwa_tage"] == 20


def test_klopapier_leer_landet_auf_liste_und_nachkauf_wird_geplant(tmp_path):
    claude = FakeClaude([
        antwort(text("Steht auf der DM-Liste – in drei Wochen setz ich's dir wieder drauf."),
                tool("einkauf_hinzufuegen", {"laden": "DM", "artikel": ["Toilettenpapier"]}, "a"),
                tool("nachkauf_planen", {"artikel": "Toilettenpapier", "laden": "DM", "in_tagen": 21}, "b")),
    ])
    app, _ = _app(claude, tmp_path)
    with TestClient(app) as c:
        assert _frage(c, "Shit, Klopapier ist leer").startswith("Steht auf der DM-Liste")
        plaene = c.get("/api/geplant", params={"key": TOKEN}).json()
    assert len(plaene) == 1 and plaene[0]["typ"] == "nachkauf" and plaene[0]["liste"] == "Einkauf DM"
    wann = datetime.fromisoformat(plaene[0]["wann"])
    assert (wann.date() - datetime.now(TZ).date()).days == 21 and wann.hour == 9


def test_bekannter_rhythmus_plant_automatisch(tmp_path):
    heute = datetime.now(TZ).date()  # Theo rechnet in deutscher Zeit
    vor_20_tagen = heute - timedelta(days=20)
    (tmp_path / "verbrauch.json").write_text(json.dumps(
        {"artikel": {artikel_schluessel("Spülmittel"): {"name": "Spülmittel", "leer": [
            (vor_20_tagen - timedelta(days=20)).isoformat(), vor_20_tagen.isoformat()]}}}))
    claude = FakeClaude([antwort(tool("einkauf_hinzufuegen", {"laden": "DM", "artikel": ["Spülmittel"]})),
                         antwort(text("Steht drauf, Nachkauf ist geplant."))])
    app, _ = _app(claude, tmp_path)
    with TestClient(app) as c:
        _frage(c, "Spülmittel ist alle")
        plaene = c.get("/api/geplant", params={"key": TOKEN}).json()
    ergebnis = json.loads(claude.anfragen[1]["messages"][-1]["content"][0]["content"])
    assert ergebnis["verbrauch"]["Spülmittel"]["haelt_etwa_tage"] == 20
    assert plaene[0]["wann"][:10] == (heute + timedelta(days=18)).isoformat()


def test_ping_fuehrt_faellige_plaene_aus(tmp_path):
    app, netz = _app(FakeClaude([]), tmp_path)
    with TestClient(app) as c:
        planer = app.state.d.planer
        vorbei = datetime.now(TZ) - timedelta(minutes=1)
        asyncio.run(planer.neu("nachkauf", vorbei, "Kaffee dürfte bald leer sein", "marcos",
                               artikel="Kaffee", liste="Einkauf Rewe", schluessel="kaffee"))
        asyncio.run(planer.neu("push", vorbei, "Müll rausbringen", "marcos"))
        asyncio.run(planer.neu("push", datetime.now(TZ) + timedelta(days=30), "Reifen wechseln", "marcos"))
        c.get("/")
        assert _warte(lambda: len(netz.an("ntfy.sh/theo-test")) >= 2)
        listen = c.get("/api/listen", params={"key": TOKEN}).json()
        offen = c.get("/api/geplant", params={"key": TOKEN}).json()
    pushes = sorted(a.content.decode() for a in netz.an("ntfy.sh/theo-test"))
    assert pushes == ["⏰ Müll rausbringen", "🛒 Kaffee dürfte bald leer sein – steht jetzt auf der Rewe-Liste."]
    assert listen["Einkauf Rewe"][0]["titel"] == "Kaffee"
    assert [p["text"] for p in offen] == ["Reifen wechseln"]


def test_erinnerung_in_drei_wochen_ueber_den_planer(tmp_path):
    in_3_wochen = (datetime.now(TZ) + timedelta(days=21)).replace(hour=10, minute=0, second=0, microsecond=0)
    claude = FakeClaude([antwort(text("Mach ich."), tool("erinnerung", {"text": "Reifen wechseln", "wann": in_3_wochen.strftime("%Y-%m-%dT%H:%M")}))])
    app, netz = _app(claude, tmp_path)
    with TestClient(app) as c:
        _frage(c, "Erinner mich in drei Wochen ans Reifenwechseln")
        plaene = c.get("/api/geplant", params={"key": TOKEN}).json()
        assert c.delete(f"/api/geplant/{plaene[0]['id']}", params={"key": TOKEN}).json() == {"ok": True}
        assert c.get("/api/geplant", params={"key": TOKEN}).json() == []
    assert plaene[0]["typ"] == "push" and plaene[0]["wann"].startswith(in_3_wochen.strftime("%Y-%m-%dT10:00"))
    assert not netz.an("ntfy.sh")  # nicht als ntfy-Verzögerung (geht nur bis 3 Tage)


def test_app_seite_und_heute(tmp_path):
    app, _ = _app(FakeClaude([]), tmp_path)
    with TestClient(app) as c:
        seite = c.get("/app", params={"key": TOKEN}).text
        assert "Gedächtnis" in seite and "Geplant" in seite and "Schreib Theo" in seite
        c.post("/api/listen", params={"key": TOKEN}, json={"laden": "Rewe", "artikel": ["Feta"]})
        h = c.get("/api/heute", params={"key": TOKEN}).json()
    assert h["listen"] == {"Einkauf Rewe": ["Feta"]} and h["termine"] is None and h["geplant"] == []


@pytest.mark.anyio
async def test_drive_ablage():
    dateien: dict[str, bytes] = {}
    aufrufe = []

    def handler(request: httpx.Request) -> httpx.Response:
        aufrufe.append(request)
        url = str(request.url)
        if "oauth2" in url:
            return httpx.Response(200, json={"access_token": "a", "expires_in": 3600})
        if request.method == "GET" and "alt=media" in url:
            return httpx.Response(200, content=dateien["f1"], headers={"content-type": "application/json"})
        if request.method == "GET":
            return httpx.Response(200, json={"files": [{"id": "f1"}] if dateien else []})
        if request.method == "POST":  # neu anlegen (multipart)
            body = request.content
            dateien["f1"] = body[body.index(b'{"plaene"'): body.rindex(b"\r\n--")]
            return httpx.Response(200, json={"id": "f1"})
        if request.method == "PATCH":
            dateien["f1"] = request.content
            return httpx.Response(200, json={"id": "f1"})
        return httpx.Response(404)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        ablage = DriveAblage(GoogleClient("c", "s", "r", http))
        planer = Planer(Speicherstand(ablage, "planer"))
        await planer.neu("push", datetime.now(TZ) + timedelta(days=1), "Test", "marcos")
        await planer.neu("push", datetime.now(TZ) + timedelta(days=2), "Test 2", "marcos")
        neu = Planer(Speicherstand(DriveAblage(GoogleClient("c", "s", "r", http)), "planer"))
        assert [p["text"] for p in await neu.offene()] == ["Test", "Test 2"]
    erstellt = [a for a in aufrufe if a.method == "POST" and "upload" in str(a.url)][0]
    assert b'"parents": ["appDataFolder"]' in erstellt.content and b"theo-planer.json" in erstellt.content
    assert any(a.method == "PATCH" for a in aufrufe)


def test_theo_lernt_mailstil_von_selbst_genau_einmal(tmp_path):
    import base64 as b64

    def b64u(t):
        return b64.urlsafe_b64encode(t.encode()).decode().rstrip("=")

    netz = FakeNetz()
    original = netz.__call__
    mails = {f"m{i}": f"Hi Thomas,\n\npasst für mich, Dienstag 10 Uhr.\n\nViele Grüße\nMarcos\n\nAm 3.11. schrieb Thomas:\n> alt" for i in range(5)}

    def handler(request):
        url = str(request.url)
        if "gmail" in url and url.split("?")[0].endswith("/messages") and request.method == "GET":
            netz.aufrufe.append(request)
            return httpx.Response(200, json={"messages": [{"id": k} for k in mails]})
        if "gmail" in url and "/messages/m" in url:
            mid = url.split("/messages/")[1].split("?")[0]
            return httpx.Response(200, json={"payload": {"mimeType": "text/plain", "headers": [
                {"name": "To", "value": "thomas@firma.de"}, {"name": "Subject", "value": "Termin"}],
                "body": {"data": b64u(mails[mid])}}, "labelIds": ["SENT"]})
        return original(request)

    claude = FakeClaude([])
    claude.lernen = {"stil": "Duzt Kollegen, „Hi <Name>,“, endet mit „Viele Grüße\\nMarcos“, kurz.", "menschen": ["Thomas – Kollege"]}
    s = Settings(anthropic_api_key="x", token=TOKEN, nutzername="Marcos", daten_ordner=str(tmp_path), stimme="aus",
                 google_client_id="c", google_client_secret="s", google_refresh_token="r", gmail_aktiv=True)
    app = create_app(s, client=claude, http_transport=httpx.MockTransport(handler))
    with TestClient(app) as c:
        c.get("/")
        assert _warte(lambda: len(claude.lern_anfragen) == 1)
        c.get("/")
        time.sleep(0.3)
        assert len(claude.lern_anfragen) == 1  # nur einmal
    gesendet = claude.lern_anfragen[0]["messages"][0]["content"]
    assert "Viele Grüße\nMarcos" in gesendet and "> alt" not in gesendet  # Zitat abgeschnitten
    suche = [a for a in netz.aufrufe if a.url.path.endswith("/messages") and "in:sent" in a.url.params.get("q", "")][0]
    assert "in:sent" in suche.url.params["q"]


def test_gedaechtnis_zeigt_auch_neuen_verbrauch(tmp_path):
    (tmp_path / "verbrauch.json").write_text(json.dumps({"artikel": {"kaffe": {"name": "Kaffee", "leer": ["2026-11-01"]}}}))
    app, _ = _app(FakeClaude([]), tmp_path)
    with TestClient(app) as c:
        v = c.get("/api/gedaechtnis", params={"key": TOKEN}).json()["verbrauch"]
    assert v == [{"artikel": "Kaffee", "zuletzt_leer": "2026-11-01", "mal_leer": 1}]


def test_neue_app_bausteine(tmp_path):
    app, _ = _app(FakeClaude([]), tmp_path)
    with TestClient(app) as c:
        seite = c.get("/app", params={"key": TOKEN}).text
        assert "viewport-fit=cover" in seite and "maximum-scale=1" in seite and "/app.css?v=" in seite
        assert c.get("/app.css").headers["content-type"].startswith("text/css")
        assert "function senden" in c.get("/app.js").text
        neu = c.post("/api/gedaechtnis", params={"key": TOKEN}, json={"text": "Ich trinke Hafermilch", "art": "fakt"}).json()
        ged = c.get("/api/gedaechtnis", params={"key": TOKEN}).json()["eintraege"]
        assert {"id": neu["id"], "art": "fakt", "text": "Ich trinke Hafermilch"} in ged
        assert c.post("/api/aufgaben", params={"key": TOKEN}, json={"titel": "Brot"}).status_code == 400  # ohne Google
        h = c.get("/api/heute", params={"key": TOKEN}).json()
        assert h["name"] == "Marcos" and h["woche"] is None and h["google"] is False


def test_termin_fuer_app():
    from assistent.app import _termin_app
    t = _termin_app({"id": "x", "zeit": "Di 10.11.2026 19:00–20:30", "titel": "Essen", "ort": "Luigi"})
    assert t == {"id": "x", "datum": "2026-11-10", "von": "19:00", "bis": "20:30", "ganztag": False, "titel": "Essen",
                 "ort": "Luigi", "kalender": ""}
    assert _termin_app({"zeit": "Mi 11.11.2026 ganztägig", "titel": "Urlaub"})["ganztag"] is True
