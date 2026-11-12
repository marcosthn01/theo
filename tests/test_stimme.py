import json
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
import pytest
from fastapi.testclient import TestClient

from assistent.app import create_app
from assistent.config import Settings
from assistent.stimme import Stimme

from test_assistent import TOKEN, FakeClaude, FakeNetz, antwort, text, tool


@pytest.fixture
def anyio_backend():
    return "asyncio"


class FakeStimme(Stimme):
    async def _edge(self, text, stimme):
        return b"ID3-mp3:" + text.encode()


def _app(claude, tmp_path, stimme="edge", **extra):
    netz = FakeNetz()
    s = Settings(anthropic_api_key="x", token=TOKEN, nutzername="Marcos", daten_ordner=str(tmp_path),
                 adresse="https://theo.example", stimme=stimme, **extra)
    app = create_app(s, client=claude, http_transport=httpx.MockTransport(netz))
    return app, netz


def _json_frage(c, t):
    return c.post("/frage", params={"key": TOKEN, "format": "json"}, json={"text": t})


def test_whatsapp_an_schatz_mit_stimme(tmp_path):
    claude = FakeClaude([
        antwort(tool("nachricht_senden", {"an": "Schatz", "text": "Hey Schatz, wir müssen nachher noch Brot kaufen 🍞"})),
        antwort(text("Geht raus an Schatz.")),
    ])
    app, _ = _app(claude, tmp_path)
    with TestClient(app) as c:
        app.state.d.stimme.__class__ = FakeStimme
        r = _json_frage(c, "Schreib Schatz auf WhatsApp, dass wir nachher noch Brot kaufen müssen").json()
        assert r["antwort"] == "Geht raus an Schatz."
        assert r["nachricht_an"] == "Schatz" and r["nachricht_app"] == "WhatsApp"
        assert r["nachricht_text"].startswith("Hey Schatz")
        assert "weiter" not in r
        assert r["audio"].startswith("https://theo.example/audio/")
        mp3 = c.get(r["audio"].replace("https://theo.example", ""))
        assert mp3.headers["content-type"] == "audio/mpeg" and mp3.content == b"ID3-mp3:Geht raus an Schatz."
        assert c.get("/audio/gibtsnicht.mp3").status_code == 404


def test_nachricht_ohne_kurzbefehl_wird_abgelehnt(tmp_path):
    claude = FakeClaude([
        antwort(tool("nachricht_senden", {"an": "Schatz", "text": "Brot!"})),
        antwort(text("Das geht nur über Siri.")),
    ])
    app, _ = _app(claude, tmp_path)
    with TestClient(app) as c:
        r = c.post("/frage", params={"key": TOKEN}, json={"text": "Schreib Schatz"})  # alter Text-Kurzbefehl
    assert r.text == "Das geht nur über Siri."
    fehler = claude.anfragen[1]["messages"][-1]["content"][0]
    assert fehler["is_error"] and "Siri-Kurzbefehl" in fehler["content"]


def test_gespraechsmodus_und_abschied(tmp_path):
    claude = FakeClaude([antwort(text("Morgen wird's sonnig."))])
    app, _ = _app(claude, tmp_path, stimme="aus")
    with TestClient(app) as c:
        r = _json_frage(c, "Wie wird das Wetter?").json()
        assert r["weiter"] == "ja" and "audio" not in r and "nachricht_an" not in r
        r = _json_frage(c, "Danke!").json()
        assert r == {"antwort": "Gerne!"}
    assert len(claude.anfragen) == 1  # „Danke“ kostet keine KI-Anfrage


def test_ohne_gespraechsmodus_nur_bei_rueckfrage_weiter(tmp_path):
    claude = FakeClaude([antwort(text("Erledigt.")), antwort(text("Welche Liste?"))])
    app, _ = _app(claude, tmp_path, stimme="aus", gespraechsmodus=False)
    with TestClient(app) as c:
        assert "weiter" not in _json_frage(c, "Trag Brot ein").json()
        assert _json_frage(c, "Setz das drauf").json()["weiter"] == "ja"


def test_aufgabe_ohne_datum_ist_heute_faellig(tmp_path):
    claude = FakeClaude([
        antwort(tool("aufgabe_hinzufuegen", {"titel": "Brot kaufen"})),
        antwort(text("Steht in deinen Aufgaben.")),
    ])
    netz = FakeNetz()
    s = Settings(anthropic_api_key="x", token=TOKEN, nutzername="Marcos", daten_ordner=str(tmp_path), stimme="aus",
                 google_client_id="c", google_client_secret="s", google_refresh_token="r")
    with TestClient(create_app(s, client=claude, http_transport=httpx.MockTransport(netz))) as c:
        c.post("/frage", params={"key": TOKEN}, json={"text": "Ich muss noch Brot kaufen"})
    heute = datetime.now(ZoneInfo("Europe/Berlin")).date().isoformat()
    task = [json.loads(a.content) for a in netz.an("tasks.googleapis.com") if a.method == "POST"][0]
    assert task["title"] == "Brot kaufen" and task["due"] == heute + "T00:00:00.000Z"


@pytest.mark.anyio
async def test_stimmen_anbieter():
    aufrufe = []

    def handler(request):
        aufrufe.append(request)
        return httpx.Response(200, content=b"mp3")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        assert await Stimme(http, "auto", openai_key="k").sprechen("Hallo") == b"mp3"
        assert await Stimme(http, "elevenlabs", elevenlabs_key="k", stimmen={"elevenlabs": "abc"}).sprechen("Hallo") == b"mp3"
        assert await Stimme(http, "aus", openai_key="k").sprechen("Hallo") is None
    oa = json.loads(aufrufe[0].content)
    assert oa["model"] == "gpt-4o-mini-tts" and oa["voice"] == "ash" and "Deutsch" in oa["instructions"]
    assert str(aufrufe[1].url).startswith("https://api.elevenlabs.io/v1/text-to-speech/abc")

    async def kaputt(text, stimme):
        raise RuntimeError("weg")

    async def edge(text, stimme):
        return b"edge:" + stimme.encode()

    # OpenAI fällt aus → automatisch Edge
    s = Stimme(None, "auto", openai_key="k")
    assert s.reihenfolge == ["openai", "edge"]
    s._openai, s._edge = kaputt, edge
    assert await s.sprechen("Hallo") == b"edge:de-DE-FlorianMultilingualNeural"
    # alles kaputt → None, dann liest Siri
    s._edge = kaputt
    assert await s.sprechen("Hallo") is None
    assert Stimme(None, "auto").reihenfolge == ["edge"]


def test_schnellweg_ohne_zweite_claude_runde_und_stimme_parallel(tmp_path):
    claude = FakeClaude([
        antwort(text("Steht auf der Rewe-Liste."), tool("einkauf_hinzufuegen", {"laden": "Rewe", "artikel": ["Tomaten"]})),
        antwort(text("Und morgen 12 Grad.")),
    ])
    app, _ = _app(claude, tmp_path)
    with TestClient(app) as c:
        app.state.d.stimme.__class__ = FakeStimme
        r = _json_frage(c, "Tomaten auf die Rewe-Liste").json()
        assert r["antwort"] == "Steht auf der Rewe-Liste."
        assert c.get(r["audio"].replace("https://theo.example", "")).content == b"ID3-mp3:Steht auf der Rewe-Liste."
        assert len(claude.anfragen) == 1  # keine zweite Runde
        assert c.get("/api/listen", params={"key": TOKEN}).json()["Einkauf Rewe"][0]["titel"] == "Tomaten"
        # Gespräch geht normal weiter, Werkzeugergebnis steht im Verlauf
        _json_frage(c, "Und das Wetter morgen?")
    verlauf = claude.anfragen[1]["messages"]
    assert verlauf[-2]["content"][0]["type"] == "tool_result"


def test_schnellweg_nicht_bei_fehler(tmp_path):
    claude = FakeClaude([
        antwort(text("Ist im Kalender."), tool("termin_eintragen", {"titel": "Essen", "start": "2026-11-12T19:00"})),
        antwort(text("Kalender ist noch nicht verbunden.")),
    ])
    app, _ = _app(claude, tmp_path, stimme="aus")  # ohne Google → Werkzeug fehlt → Fehler
    with TestClient(app) as c:
        r = _json_frage(c, "Trag Essen ein").json()
    assert r["antwort"] == "Kalender ist noch nicht verbunden." and len(claude.anfragen) == 2


def test_stimme_probehoeren_und_vorwaermen(tmp_path):
    app, _ = _app(FakeClaude([]), tmp_path)
    with TestClient(app) as c:
        app.state.d.stimme.__class__ = FakeStimme
        r = c.get("/stimme/probe", params={"key": TOKEN, "anbieter": "edge", "stimme": "de-DE-ConradNeural"})
        assert r.status_code == 200 and r.content.startswith(b"ID3-mp3:Hey, ich bin Theo")
        assert c.get("/stimme/probe", params={"key": TOKEN, "anbieter": "openai"}).status_code == 502
        assert c.get("/stimme/probe", params={"key": "x", "anbieter": "edge"}).status_code == 401
        v = c.get("/verwaltung", params={"key": TOKEN}).text
        assert "Edge (kostenlos)" in v and "EDGE_STIMME=de-DE-ConradNeural" in v and "GOOGLE_TTS_KEY" in v
        assert c.get("/").text == "Theo läuft."


def test_geraetestimme_spart_die_audiodatei(tmp_path):
    claude = FakeClaude([antwort(text("Steht drauf."), tool("einkauf_hinzufuegen", {"laden": "Rewe", "artikel": ["Brot"]}))])
    app, _ = _app(claude, tmp_path)
    with TestClient(app) as c:
        app.state.d.stimme.__class__ = FakeStimme
        aufrufe = []
        original = FakeStimme._edge

        async def zaehlen(self, t, stimme):
            aufrufe.append(t)
            return await original(self, t, stimme)

        FakeStimme._edge = zaehlen
        try:
            r = c.post("/frage", params={"key": TOKEN, "format": "json", "stimme": "geraet"}, json={"text": "Brot fehlt"}).json()
        finally:
            FakeStimme._edge = original
    assert r["antwort"] == "Steht drauf." and "audio" not in r and aufrufe == []


def test_bei_fehler_kein_weiterzuhoeren(tmp_path):
    import anthropic as a

    async def kaputt(**kw):
        raise a.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com"))

    from types import SimpleNamespace
    app, _ = _app(SimpleNamespace(messages=SimpleNamespace(create=kaputt), beta=None), tmp_path, stimme="aus")
    with TestClient(app) as c:
        r = _json_frage(c, "Was steht heute an?").json()
    assert r["antwort"].startswith("Ich erreiche Claude") and set(r) == {"antwort"}


def test_uebersicht_zeigt_stimmen_verbrauch(tmp_path):
    from assistent.stimme import _google_monat
    (tmp_path / "stimme.json").write_text(json.dumps({"monat": _google_monat(), "zeichen": 12345}))
    app, _ = _app(FakeClaude([]), tmp_path, google_tts_key="g")
    with TestClient(app) as c:
        v = c.get("/verwaltung", params={"key": TOKEN}).text
    assert "12.345 von 900.000 Zeichen" in v and "Ersatzstimme" in v and "Google Chirp 3 HD" in v


def test_selbsttest_und_schluessel_aufraeumen(tmp_path, monkeypatch):
    import anthropic as a
    from types import SimpleNamespace

    monkeypatch.setenv("ANTHROPIC_API_KEY", " \"Sk-ant-abc​123\n\" ")
    assert Settings().anthropic_api_key == "sk-ant-abc123"

    async def gut(**kw):
        return SimpleNamespace(content=[])

    async def kaputt(**kw):
        raise a.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com"))

    for create, erwartet in ((gut, "✓ Claude antwortet"), (kaputt, "✗ Keine Verbindung")):
        app, _ = _app(SimpleNamespace(messages=SimpleNamespace(create=create), beta=None), tmp_path, stimme="aus")
        with TestClient(app) as c:
            r = c.get("/pruefen", params={"key": TOKEN})
            assert r.status_code == 200 and erwartet in r.text and "sk-ant-abc123" not in r.text


def test_kurzbefehl_bekommt_fehler_als_json(tmp_path):
    app, _ = _app(FakeClaude([antwort(text("Hi."))]), tmp_path, stimme="aus")
    with TestClient(app) as c:
        r = c.post("/frage", params={"format": "json"}, headers={"Authorization": "Bearer falsch"}, json={"text": "x"})
        assert r.status_code == 200 and "stimmt nicht" in r.json()["antwort"] and "6 Zeichen" in r.json()["antwort"]
        # „Bearer“ ohne Leerzeichen davor/dahinter klappt trotzdem
        r = c.post("/frage", params={"format": "json"}, headers={"Authorization": "Bearer" + TOKEN}, json={"text": "Hallo"})
        assert r.json()["antwort"] == "Hi."


def test_kurzbefehl_bekommt_direkt_eine_sprachdatei(tmp_path):
    claude = FakeClaude([antwort(text("Morgen um zehn ist Zahnarzt."))])
    app, _ = _app(claude, tmp_path)
    with TestClient(app) as c:
        app.state.d.stimme.__class__ = FakeStimme
        r = c.post("/frage", params={"key": TOKEN, "format": "mp3"}, json={"text": "Was steht morgen an?"})
        assert r.headers["content-type"] == "audio/mpeg" and r.content == b"ID3-mp3:Morgen um zehn ist Zahnarzt."
        falsch = c.post("/frage", params={"key": "falsch", "format": "mp3"}, json={"text": "x"})
        assert falsch.status_code == 200 and b"Schl" in falsch.content  # Fehler wird vorgelesen
        assert c.post("/frage", params={"key": TOKEN, "format": "mp3"}, json={"text": "danke"}).content == b"ID3-mp3:Gerne!"


def test_fertiger_kurzbefehl_zum_herunterladen(tmp_path):
    import plistlib
    app, _ = _app(FakeClaude([]), tmp_path)
    with TestClient(app) as c:
        r = c.get("/kurzbefehl.shortcut", params={"key": TOKEN, "version": "1"})
        neu = plistlib.loads(c.get("/kurzbefehl.shortcut", params={"key": TOKEN}).content)
        seite = c.get("/einrichten", params={"key": TOKEN}).text
    ids = [a["WFWorkflowActionIdentifier"].split("actions.")[1] for a in neu["WFWorkflowActions"]]
    assert ids[:3] == ["ask", "setvariable", "repeat.count"] and "sendmessage" in ids and "output" in ids
    assert ids.count("conditional") == 5 and ids.count("ask") == 2
    abruf_neu = next(a for a in neu["WFWorkflowActions"] if a["WFWorkflowActionIdentifier"].endswith("downloadurl"))
    assert "format=json&stimme=geraet" in abruf_neu["WFWorkflowActionParameters"]["WFURL"]
    daten = plistlib.loads(r.content)
    aktionen = [a["WFWorkflowActionIdentifier"].split(".")[-1] for a in daten["WFWorkflowActions"]]
    assert aktionen == ["count", "dictatetext", "downloadurl", "playsound", "count", "nothing"]
    abruf = daten["WFWorkflowActions"][2]["WFWorkflowActionParameters"]
    assert abruf["WFURL"] == f"https://theo.example/frage?format=mp3&key={TOKEN}" and abruf["WFHTTPMethod"] == "POST"
    assert "shortcuts sign -m anyone" in seite and "kurzbefehl.shortcut?key=" in seite
