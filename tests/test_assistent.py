import asyncio
import base64
import hashlib
import hmac
import json
import time
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from assistent.app import create_app
from assistent.config import Settings
from assistent.google import GmailPostfach, GoogleClient, Kalender, _gmail_text
from assistent.textutil import fuer_sprache

TOKEN = "geheim123"


def text(t):
    return SimpleNamespace(type="text", text=t)


def tool(name, eingabe, id_="t1"):
    return SimpleNamespace(type="tool_use", id=id_, name=name, input=eingabe)


def antwort(*bloecke, stop=None):
    if stop is None:
        stop = "tool_use" if any(b.type == "tool_use" for b in bloecke) else "end_turn"
    return SimpleNamespace(stop_reason=stop, content=list(bloecke))


class FakeClaude:
    """Spielt vorbereitete Antworten ab und merkt sich die Anfragen."""

    def __init__(self, antworten, verzoegerung=0.0):
        self.antworten = list(antworten)
        self.anfragen = []
        self.lern_anfragen = []
        self.lernen = {"lernen": [], "veraltet": []}
        self.verzoegerung = verzoegerung
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))
        self.messages = SimpleNamespace(create=self._create)

    async def _create(self, **kwargs):
        if kwargs.get("output_config", {}).get("format"):  # Lernrunde im Hintergrund
            self.lern_anfragen.append(kwargs)
            return SimpleNamespace(stop_reason="end_turn", content=[text(json.dumps(self.lernen))])
        self.anfragen.append(json.loads(json.dumps(kwargs, default=lambda o: o.__dict__)))
        if self.verzoegerung:
            await asyncio.sleep(self.verzoegerung)
        return self.antworten.pop(0)


class FakeNetz:
    """Ersetzt Google, WhatsApp und ntfy."""

    def __init__(self):
        self.aufrufe = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.aufrufe.append(request)
        url = str(request.url)
        if url.startswith("https://oauth2.googleapis.com/token"):
            return httpx.Response(200, json={"access_token": "at", "expires_in": 3600})
        if "gmail" in url and url.endswith("/profile"):
            return httpx.Response(200, json={"emailAddress": "ich@gmail.com"})
        if "gmail" in url and "/messages/send" in url:
            return httpx.Response(200, json={"id": "neu"})
        if "calendarList" in url:
            return httpx.Response(200, json={"items": [{"id": "primary", "summary": "Ich"}]})
        if "/events" in url and request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "items": [
                        {
                            "id": "e1",
                            "summary": "Zahnarzt",
                            "start": {"dateTime": "2026-11-11T14:30:00+01:00"},
                            "end": {"dateTime": "2026-11-11T15:00:00+01:00"},
                        }
                    ]
                },
            )
        if "/events" in url and request.method == "POST":
            body = json.loads(request.content)
            return httpx.Response(200, json={"id": "e2", **body})
        return httpx.Response(200, json={})

    def an(self, teil):
        return [a for a in self.aufrufe if teil in str(a.url)]


def settings(**extra):
    basis = dict(
        anthropic_api_key="x",
        token=TOKEN,
        google_client_id="cid",
        google_client_secret="cs",
        google_refresh_token="rt",
        siri_budget_s=5,
        ntfy_topic="assistent-test",
    )
    basis.update(extra)
    return Settings(**basis)


def app_mit(claude, netz=None, **extra):
    netz = netz or FakeNetz()
    return create_app(settings(**extra), client=claude, http_transport=httpx.MockTransport(netz)), netz


def frage(c, t, key=TOKEN):
    return c.post("/frage", params={"key": key}, json={"text": t})


def test_schluessel_wird_verlangt():
    app, _ = app_mit(FakeClaude([]))
    with TestClient(app) as c:
        assert frage(c, "hallo", key="falsch").status_code == 401
        assert c.post("/frage", json={"text": "hallo"}).status_code == 401


def test_einfache_frage_mit_zeitstempel_und_ohne_markdown():
    claude = FakeClaude([antwort(text("**Klar**, morgen wird's sonnig."))])
    app, _ = app_mit(claude)
    with TestClient(app) as c:
        r = c.post("/frage", headers={"Authorization": f"Bearer {TOKEN}"}, content="Wie wird das Wetter?")
    assert r.status_code == 200
    assert r.text == "Klar, morgen wird's sonnig."
    anfrage = claude.anfragen[0]
    nutzer = anfrage["messages"][0]["content"]
    assert nutzer.startswith("[") and "Siri]" in nutzer and nutzer.endswith("Wie wird das Wetter?")
    assert anfrage["model"] == "claude-haiku-5-5"
    assert "fallbacks" not in anfrage  # gibt es bei Haiku nicht
    assert anfrage["output_config"] == {"effort": "low"}
    namen = {t["name"] for t in anfrage["tools"]}
    assert {
        "termine_abrufen", "termin_eintragen", "termin_aendern", "termin_loeschen", "mails_suchen", "mail_entwurf",
        "bestaetigt_ausfuehren", "wetter", "orte_suchen", "fahrzeit", "oepnv_abfahrten", "oepnv_verbindung",
        "aufgaben_anzeigen", "aufgabe_hinzufuegen", "kontakt_suchen", "merken", "erinnerung", "web_search", "web_fetch",
    } <= namen
    web = {t["name"]: t["type"] for t in anfrage["tools"] if "type" in t}
    assert web == {"web_search": "web_search_20250305", "web_fetch": "web_fetch_20250910"}


def test_kalender_werkzeug_wird_ausgefuehrt():
    claude = FakeClaude(
        [
            antwort(tool("termine_abrufen", {"von": "2026-11-11", "bis": "2026-11-11"})),
            antwort(text("Morgen hast du um halb drei Zahnarzt.")),
        ]
    )
    app, netz = app_mit(claude)
    with TestClient(app) as c:
        r = frage(c, "Was steht morgen an?")
    assert r.text == "Morgen hast du um halb drei Zahnarzt."
    ergebnis = claude.anfragen[1]["messages"][-1]["content"][0]
    assert ergebnis["type"] == "tool_result" and "Zahnarzt" in ergebnis["content"] and "14:30" in ergebnis["content"]
    assert netz.an("/events")


def test_mail_wird_erst_nach_zustimmung_gesendet():
    claude = FakeClaude(
        [
            # Runde 1: Entwurf und sofortiger (unerlaubter) Sendeversuch
            antwort(tool("mail_entwurf", {"an": "lisa@example.com", "betreff": "Hi", "text": "Hallo Lisa"}, "a")),
            antwort(tool("bestaetigt_ausfuehren", {}, "b")),
            antwort(text("An Lisa: Hallo. Soll ich sie abschicken?")),
            # Runde 2: Nutzer sagt ja
            antwort(tool("bestaetigt_ausfuehren", {}, "c")),
            antwort(text("Ist raus.")),
        ]
    )
    app, netz = app_mit(claude)
    with TestClient(app) as c:
        r1 = frage(c, "Schreib Lisa, dass ich später komme")
        assert r1.text.endswith("abschicken?")
        blockiert = claude.anfragen[2]["messages"][-1]["content"][0]
        assert blockiert["is_error"] is True
        assert not netz.an("/messages/send")

        r2 = frage(c, "Ja, schick ab")
    assert r2.text == "Ist raus."
    gesendet = netz.an("/messages/send")
    assert len(gesendet) == 1
    raw = base64.urlsafe_b64decode(json.loads(gesendet[0].content)["raw"]).decode()
    assert "To: lisa@example.com" in raw and "Hallo Lisa" in raw
    # Das Gespräch wurde fortgesetzt (Verlauf aus Runde 1 ist dabei)
    assert len(claude.anfragen[3]["messages"]) > 3


def test_siri_bekommt_rechtzeitig_antwort_und_rest_kommt_per_push():
    claude = FakeClaude([antwort(text("Hier die lange Antwort."))], verzoegerung=0.6)
    app, netz = app_mit(claude, siri_budget_s=0.1)
    with TestClient(app) as c:
        t0 = time.time()
        r = frage(c, "Fass meine Mails der Woche zusammen")
        assert time.time() - t0 < 0.5
        assert "aufs Handy" in r.text
        for _ in range(30):
            if netz.an("ntfy.sh"):
                break
            time.sleep(0.1)
    push = netz.an("ntfy.sh/assistent-test")
    assert push and push[0].content.decode() == "Hier die lange Antwort."


def _wa_body(nummer="491701234567", text_="Was steht heute an?", mid="wamid.1"):
    return json.dumps(
        {
            "entry": [
                {"changes": [{"value": {"messages": [{"id": mid, "from": nummer, "type": "text", "text": {"body": text_}}]}}]}
            ]
        }
    ).encode()


def _wa_settings():
    return dict(
        wa_token="wat",
        wa_phone_number_id="123",
        wa_app_secret="appsecret",
        wa_verify_token="verify",
        wa_meine_nummer="+49 170 1234567",
    )


def _signiert(body):
    return "sha256=" + hmac.new(b"appsecret", body, hashlib.sha256).hexdigest()


def test_whatsapp_verifizierung():
    app, _ = app_mit(FakeClaude([]), **_wa_settings())
    with TestClient(app) as c:
        ok = c.get("/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "verify", "hub.challenge": "42"})
        assert ok.text == "42"
        assert c.get("/whatsapp", params={"hub.mode": "subscribe", "hub.verify_token": "nein"}).status_code == 403


def test_whatsapp_nachricht_wird_beantwortet_und_fremde_ignoriert():
    claude = FakeClaude([antwort(text("Heute ist frei."))])
    app, netz = app_mit(claude, **_wa_settings())
    with TestClient(app) as c:
        body = _wa_body()
        assert c.post("/whatsapp", content=body, headers={"x-hub-signature-256": "sha256=falsch"}).status_code == 401
        assert c.post("/whatsapp", content=body, headers={"x-hub-signature-256": _signiert(body)}).status_code == 200
        # Doppelte Zustellung und fremde Nummer
        c.post("/whatsapp", content=body, headers={"x-hub-signature-256": _signiert(body)})
        fremd = _wa_body(nummer="4915199999", mid="wamid.2")
        c.post("/whatsapp", content=fremd, headers={"x-hub-signature-256": _signiert(fremd)})
        for _ in range(30):
            if any(b'"text"' in a.content and b"Heute ist frei" in a.content for a in netz.an("graph.facebook.com")):
                break
            time.sleep(0.1)
    gesendet = [json.loads(a.content) for a in netz.an("graph.facebook.com/v21.0/123/messages")]
    texte = [g for g in gesendet if g.get("type") == "text"]
    assert len(texte) == 1
    assert texte[0]["to"] == "491701234567" and texte[0]["text"]["body"] == "Heute ist frei."
    assert len(claude.anfragen) == 1
    assert "WhatsApp/Meta-Brille" in claude.anfragen[0]["messages"][0]["content"]


def test_gmail_text_bevorzugt_plain():
    def b64(s):
        return base64.urlsafe_b64encode(s.encode()).decode().rstrip("=")

    payload = {
        "mimeType": "multipart/alternative",
        "parts": [
            {"mimeType": "text/html", "body": {"data": b64("<p>HTML</p>")}},
            {"mimeType": "text/plain", "body": {"data": b64("Hallo Welt äöü")}},
        ],
    }
    assert _gmail_text(payload) == "Hallo Welt äöü"
    assert _gmail_text({"mimeType": "text/html", "body": {"data": b64("<p>Nur <b>HTML</b></p>")}}) == "Nur HTML"


def test_fuer_sprache():
    assert fuer_sprache("## Termine\n- **9 Uhr** Meeting\n- [Link](https://x.de)") == "Termine\n9 Uhr Meeting\nLink"


@pytest.mark.anyio
async def test_kalender_eintragen_ganztaegig_und_mit_uhrzeit():
    netz = FakeNetz()
    async with httpx.AsyncClient(transport=httpx.MockTransport(netz)) as http:
        k = Kalender(GoogleClient("a", "b", "c", http), "Europe/Berlin")
        await k.eintragen("Urlaub", "2026-12-24")
        await k.eintragen("Essen", "2026-11-12T19:00")
    bodies = [json.loads(a.content) for a in netz.an("/events") if a.method == "POST"]
    assert bodies[0]["start"] == {"date": "2026-12-24"} and bodies[0]["end"] == {"date": "2026-12-25"}
    assert bodies[1]["start"] == {"dateTime": "2026-11-12T19:00:00", "timeZone": "Europe/Berlin"}
    assert bodies[1]["end"]["dateTime"] == "2026-11-12T20:00:00"


@pytest.fixture
def anyio_backend():
    return "asyncio"


def test_mail_an_bekannten_kontakt_geht_sofort_raus():
    netz = FakeNetz()
    original = netz.__call__

    def handler(request):
        q = request.url.params.get("q", "")
        if "gmail" in str(request.url) and q.startswith("to:thomas@firma.de"):
            netz.aufrufe.append(request)
            return httpx.Response(200, json={"messages": [{"id": "alt"}]})
        return original(request)

    claude = FakeClaude([
        antwort(tool("mail_entwurf", {"an": "thomas@firma.de", "betreff": "Dienstag", "text": "Hi Thomas, Dienstag passt. VG Marcos"})),
        antwort(text("Ist raus an Thomas: Dienstag passt.")),
    ])
    app = create_app(settings(), client=claude, http_transport=httpx.MockTransport(handler))
    with TestClient(app) as c:
        r = frage(c, "Schreib Thomas, dass Dienstag passt")
    assert r.text == "Ist raus an Thomas: Dienstag passt."
    assert len(netz.an("/messages/send")) == 1
    ergebnis = json.loads(claude.anfragen[1]["messages"][-1]["content"][0]["content"])
    assert ergebnis["status"] == "gesendet"
