import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient

from assistent.app import create_app
from assistent.config import Settings
from assistent.puls import Puls

from test_assistent import TOKEN, FakeClaude, FakeNetz, antwort, text, tool

PULS = json.loads((Path(__file__).parent / "daten" / "puls_widget.json").read_text())


@pytest.fixture
def anyio_backend():
    return "asyncio"


def _settings(tmp_path, **extra):
    basis = dict(anthropic_api_key="x", token=TOKEN, nutzername="Marcos", weitere_nutzer="Jenny",
                 daten_ordner=str(tmp_path), adresse="https://theo.example")
    basis.update(extra)
    return Settings(**basis)


def _app(claude, tmp_path, netz=None, **extra):
    netz = netz or FakeNetz()
    return create_app(_settings(tmp_path, **extra), client=claude, http_transport=httpx.MockTransport(netz)), netz


def test_jenny_bekommt_eigenen_schluessel_eigenes_gespraech_und_gemeinsame_listen(tmp_path):
    claude = FakeClaude([
        antwort(tool("einkauf_hinzufuegen", {"laden": "dm", "artikel": ["Klarspüler"]})),
        antwort(text("Klarspüler steht auf der DM-Liste.")),
        antwort(text("Auf der DM-Liste steht Klarspüler.")),
    ])
    app, netz = _app(claude, tmp_path)
    marcos, jenny = Settings(**{**_settings(tmp_path).__dict__}).nutzer()
    assert jenny.id == "jenny" and jenny.token != TOKEN and len(jenny.token) == 24
    assert marcos.ntfy_topic != jenny.ntfy_topic and jenny.ntfy_topic.startswith("theo-")

    with TestClient(app) as c:
        r = c.post("/frage", params={"key": jenny.token}, json={"text": "Klarspüler fehlt"})
        assert r.text == "Klarspüler steht auf der DM-Liste."
        r = c.post("/frage", params={"key": TOKEN}, json={"text": "Was brauch ich bei DM?"})
        assert c.post("/frage", params={"key": "quatsch"}, json={"text": "x"}).status_code == 401
        # Gemeinsame Liste über die Listen-API, mit beiden Schlüsseln sichtbar
        assert c.get("/api/listen", params={"key": TOKEN}).json()["Einkauf DM"][0]["titel"] == "Klarspüler"

    jennys_system = claude.anfragen[0]["system"]
    assert "von Jenny" in jennys_system and "mit Marcos" in jennys_system
    marcos_erste = claude.anfragen[2]["messages"][0]["content"]
    assert "Einkauf DM: Klarspüler" in marcos_erste  # Marcos sieht Jennys Eintrag
    assert len(claude.anfragen[2]["messages"]) == 1  # aber nicht ihr Gespräch
    assert "von Marcos" in claude.anfragen[2]["system"]


def test_listen_seite_und_api(tmp_path):
    app, _ = _app(FakeClaude([]), tmp_path)
    with TestClient(app) as c:
        assert "Neue Liste" in c.get("/listen", params={"key": TOKEN}).text
        c.post("/api/listen", params={"key": TOKEN}, json={"laden": "Rewe", "artikel": ["Zucchini", "Feta"]})
        listen = c.get("/api/listen", params={"key": TOKEN}).json()
        zucchini = listen["Einkauf Rewe"][0]
        c.post("/api/listen/abhaken", params={"key": TOKEN}, json={"liste": "Einkauf Rewe", "id": zucchini["id"]})
        assert [e["titel"] for e in c.get("/api/listen", params={"key": TOKEN}).json()["Einkauf Rewe"]] == ["Feta"]
        assert c.get("/api/listen", params={"key": "x"}).status_code == 401


def test_einrichtungsseite_und_verwaltung(tmp_path):
    app, _ = _app(FakeClaude([]), tmp_path, google_client_id="cid", google_client_secret="cs",
                  kurzbefehl_link="https://www.icloud.com/shortcuts/abc", wa_token="t", wa_phone_number_id="1",
                  wa_anzeige_nummer="+1 555 0100")
    jenny = _settings(tmp_path).nutzer()[1]
    with TestClient(app) as c:
        seite = c.get("/einrichten", params={"key": jenny.token}).text
        assert "Theo einrichten" in seite and "Für Jenny" in seite
        assert "https://www.icloud.com/shortcuts/abc" in seite and jenny.token in seite
        assert jenny.ntfy_topic in seite and "/google/verbinden?key=" + jenny.token in seite
        assert "Sag Marcos deine Handynummer" in seite

        assert c.get("/verwaltung", params={"key": jenny.token}).status_code == 403
        v = c.get("/verwaltung", params={"key": TOKEN}).text
        assert f"https://theo.example/einrichten?key={jenny.token}" in v and "Marcos" in v

        fehler = c.get("/einrichten", params={"key": "falsch"}, headers={"accept": "text/html"})
        assert fehler.status_code == 401 and "Hoppla" in fehler.text


def test_google_verbinden_im_browser(tmp_path):
    netz = FakeNetz()
    original = netz.__call__

    def mit_token(request):
        if str(request.url) == "https://oauth2.googleapis.com/token" and b"authorization_code" in request.content:
            netz.aufrufe.append(request)
            return httpx.Response(200, json={"refresh_token": "1//neu", "access_token": "a"})
        return original(request)

    app = create_app(_settings(tmp_path, google_client_id="cid", google_client_secret="cs"), client=FakeClaude([]),
                     http_transport=httpx.MockTransport(mit_token))
    jenny = _settings(tmp_path).nutzer()[1]
    with TestClient(app) as c:
        r = c.get("/google/verbinden", params={"key": jenny.token}, follow_redirects=False)
        ziel = urlparse(r.headers["location"])
        q = parse_qs(ziel.query)
        assert ziel.netloc == "accounts.google.com" and q["redirect_uri"] == ["https://theo.example/google/fertig"]
        assert "https://www.googleapis.com/auth/tasks" in q["scope"][0] and q["access_type"] == ["offline"]

        fertig = c.get("/google/fertig", params={"state": q["state"][0], "code": "abc"})
        assert "JENNY_GOOGLE_REFRESH_TOKEN" in fertig.text and "1//neu" in fertig.text
        # gefälschter state wird abgelehnt
        assert c.get("/google/fertig", params={"state": "jenny.x.y", "code": "abc"}).status_code == 400


@pytest.mark.anyio
async def test_puls_liest_widget_datei():
    def handler(request):
        assert str(request.url) == "https://marcos.github.io/puls/" + PULS["name"]
        return httpx.Response(200, json=PULS["box"])

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        heute = await Puls(http, "https://marcos.github.io/puls/", "testpasswort123").heute()
    assert heute["recovery"].startswith("71 %") and "grün" in heute["recovery"]
    assert heute["training_heute"] == "Gym · Pull – normales Volumen"
    assert heute["schlaf"] == "88 % des Bedarfs (7:32 h von 8:30 h)"


def test_puls_werkzeug_nur_wenn_eingerichtet(tmp_path):
    claude = FakeClaude([antwort(text("a")), antwort(text("b"))])
    app, _ = _app(claude, tmp_path, puls_url="https://marcos.github.io/puls", puls_passwort="testpasswort123")
    jenny = _settings(tmp_path).nutzer()[1]
    with TestClient(app) as c:
        c.post("/frage", params={"key": TOKEN}, json={"text": "Wie ist meine Recovery?"})
        c.post("/frage", params={"key": jenny.token}, json={"text": "Wie ist meine Recovery?"})
    namen = [{t["name"] for t in a["tools"]} for a in claude.anfragen]
    assert "puls_heute" in namen[0] and "puls_heute" not in namen[1]


def test_gross_geschriebene_adresse_wird_korrigiert(tmp_path):
    app, _ = _app(FakeClaude([]), tmp_path)
    with TestClient(app) as c:
        r = c.get("/Einrichten", params={"key": TOKEN}, follow_redirects=False)
        assert r.status_code == 307 and r.headers["location"] == f"/einrichten?key={TOKEN}"
        assert "Theo einrichten" in c.get("/Einrichten", params={"key": TOKEN}).text
        falsch = c.get("/gibtsnicht", headers={"accept": "text/html"})
        assert falsch.status_code == 404 and "einrichten?key=" in falsch.text


def test_schluessel_mit_plus_zeichen_im_link(tmp_path):
    token = "Ab+c/d3f=Gh+ij"
    claude = FakeClaude([])
    s = Settings(anthropic_api_key="x", token=token, nutzername="Marcos", daten_ordner=str(tmp_path), adresse="https://theo.example")
    with TestClient(create_app(s, client=claude, http_transport=httpx.MockTransport(FakeNetz()))) as c:
        # so wie Safari es schickt, wenn man den Schlüssel unkodiert in die Adresse kopiert
        r = c.get("/einrichten?key=Ab+c/d3f=Gh+ij")
        assert r.status_code == 200 and "Theo einrichten" in r.text
        assert c.get("/einrichten", params={"key": token}).status_code == 200


def test_tippfehler_in_der_adresse_und_startseite(tmp_path):
    app, _ = _app(FakeClaude([]), tmp_path)
    with TestClient(app) as c:
        assert "Theo einrichten" in c.get(f"http://testserver//einrichten?key={TOKEN}").text  # doppelter Schrägstrich
        assert "Theo einrichten" in c.get(f"/Einrichten/?key={TOKEN}").text
        assert "Theo einrichten" in c.get(f"/einrichten/{TOKEN}").text  # Schlüssel als Pfad
        start = c.get("/", headers={"accept": "text/html"})
        assert "Dein Schlüssel" in start.text and "/einrichten?key=" in start.text
        assert c.get("/").text == "Theo läuft."  # Wachhalte-Ping bekommt weiter Text
