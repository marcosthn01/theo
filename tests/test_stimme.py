import json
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
    async def _edge(self, text):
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
        assert r["weiter"] == "nein"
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
        assert r["weiter"] == "ja" and r["audio"] == "" and r["nachricht_an"] == ""
        r = _json_frage(c, "Danke!").json()
        assert r["antwort"] == "Gerne!" and r["weiter"] == "nein"
    assert len(claude.anfragen) == 1  # „Danke“ kostet keine KI-Anfrage


def test_ohne_gespraechsmodus_nur_bei_rueckfrage_weiter(tmp_path):
    claude = FakeClaude([antwort(text("Erledigt.")), antwort(text("Welche Liste?"))])
    app, _ = _app(claude, tmp_path, stimme="aus", gespraechsmodus=False)
    with TestClient(app) as c:
        assert _json_frage(c, "Trag Brot ein").json()["weiter"] == "nein"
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
        assert await Stimme(http, "openai").sprechen("Hallo") == b"mp3"
        assert await Stimme(http, "elevenlabs", "abc").sprechen("Hallo") == b"mp3"
        assert await Stimme(http, "aus").sprechen("Hallo") is None
    oa = json.loads(aufrufe[0].content)
    assert oa["model"] == "gpt-4o-mini-tts" and oa["voice"] == "ash" and "Deutsch" in oa["instructions"]
    assert str(aufrufe[1].url).startswith("https://api.elevenlabs.io/v1/text-to-speech/abc")

    async def kaputt(text):
        raise RuntimeError("weg")

    s = Stimme(None, "edge")
    s._edge = kaputt
    assert await s.sprechen("Hallo") is None  # Fehler → Siri liest vor
