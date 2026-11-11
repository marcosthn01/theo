import json
from urllib.parse import parse_qs, urlparse

import httpx
from fastapi.testclient import TestClient

from assistent.app import create_app
from assistent.config import Settings
from assistent.telefon import signatur

from test_assistent import TOKEN, FakeClaude, FakeNetz, antwort, text, tool

TWILIO_TOKEN = "twiliogeheim"


def _settings(tmp_path, **extra):
    basis = dict(anthropic_api_key="x", token=TOKEN, nutzername="Marcos", daten_ordner=str(tmp_path), stimme="aus",
                 adresse="https://theo.example", google_client_id="c", google_client_secret="s",
                 google_refresh_token="r", abendbericht="", ntfy_topic="theo-test")
    basis.update(extra)
    return Settings(**basis)


class Postfach(FakeNetz):
    """FakeNetz mit Gmail-Posteingang, der sich im Test füllen lässt."""

    def __init__(self):
        super().__init__()
        self.mails = {"alt1": ("Newsletter <news@shop.de>", "Angebote", "Nur heute …")}

    def __call__(self, request):
        url = str(request.url)
        if "gmail" in url and url.split("?")[0].endswith("/messages") and request.method == "GET":
            self.aufrufe.append(request)
            return httpx.Response(200, json={"messages": [{"id": k} for k in self.mails]})
        if "gmail" in url and "/messages/" in url and "format=metadata" in url:
            mid = url.split("/messages/")[1].split("?")[0]
            von, betreff, vorschau = self.mails[mid]
            return httpx.Response(200, json={"snippet": vorschau, "labelIds": ["UNREAD", "INBOX"], "payload": {"headers": [
                {"name": "From", "value": von}, {"name": "Subject", "value": betreff}, {"name": "Date", "value": "heute"}]}})
        return super().__call__(request)


def test_autopilot_arbeitet_selbststaendig_und_schreibt_logbuch(tmp_path):
    netz = Postfach()
    claude = FakeClaude([
        antwort(text("✓ Termin mit Thomas am Freitag 10 Uhr eingetragen\n· 1 Newsletter ignoriert")),
        antwort(text("Ruhiger Tag! Erledigt: Termin mit Thomas eingetragen. Morgen: Zahnarzt um 14:30.")),
    ])
    app = create_app(_settings(tmp_path), client=claude, http_transport=httpx.MockTransport(netz))
    with TestClient(app) as c:
        jetzt = lambda: c.post("/api/autopilot/jetzt", params={"key": TOKEN}).json()["eintrag"]  # noqa: E731
        import time
        time.sleep(0.3)  # erster Rundgang (Ausgangsstand) läuft beim Start von selbst
        assert jetzt() == "Nichts Neues – alles im Griff."
        assert claude.anfragen == []  # ohne Neuigkeiten keine KI-Kosten
        netz.mails["m2"] = ("Thomas <thomas@firma.de>", "Freitag?", "Passt dir Freitag 10 Uhr?")
        eintrag = jetzt()
        assert eintrag.startswith("✓ Termin mit Thomas")
        anfrage = claude.anfragen[0]
        assert "SELBSTSTÄNDIGER MODUS" in anfrage["system"]
        inhalt = json.dumps(anfrage["messages"], ensure_ascii=False)
        assert "Passt dir Freitag 10 Uhr?" in inhalt and "Angebote" not in inhalt  # nur Neues
        assert jetzt() == "Nichts Neues – alles im Griff."  # dieselbe Mail nicht nochmal
        heute = c.get("/api/heute", params={"key": TOKEN}).json()
        assert heute["logbuch"][0]["text"].startswith("✓ Termin mit Thomas")
        bericht = c.post("/api/abendbericht", params={"key": TOKEN}).json()["bericht"]
    assert bericht.startswith("Ruhiger Tag!")
    assert "Logbuch von heute" in json.dumps(claude.anfragen[1]["messages"], ensure_ascii=False)
    assert netz.an("ntfy.sh")  # Bericht kam aufs Handy


def _twilio_post(c, pfad, params):
    url = "https://theo.example" + pfad
    return c.post(pfad, data=params, headers={"X-Twilio-Signature": signatur(TWILIO_TOKEN, url, params)})


def test_theo_ruft_an_einfacher_modus(tmp_path):
    netz = FakeNetz()
    claude = FakeClaude([
        antwort(text("Ich ruf dich an."), tool("anrufen", {"grund": "Dein Flug morgen wurde gestrichen."})),
        antwort(text("Ich ruf dich an.")),
        antwort(text("Mach ich – ich schau nach dem nächsten Flug und schick dir die Optionen.")),
    ])
    s = _settings(tmp_path, twilio_sid="AC1", twilio_token=TWILIO_TOKEN, twilio_nummer="+4930123", telefon_nummer="+49 151 1234567",
                  telefon_echtzeit=False)
    app = create_app(s, client=claude, http_transport=httpx.MockTransport(netz))
    with TestClient(app) as c:
        c.post("/frage", params={"key": TOKEN}, json={"text": "Ruf mich an"})
        anruf = netz.an("api.twilio.com")[0]
        felder = parse_qs(anruf.content.decode())
        assert felder["To"] == ["+49 151 1234567"] and felder["From"] == ["+4930123"]
        start = urlparse(felder["Url"][0])
        pfad = f"{start.path}?{start.query}"

        assert c.post(pfad, data={"CallSid": "CA1"}, headers={"X-Twilio-Signature": "falsch"}).status_code == 403
        r = _twilio_post(c, pfad, {"CallSid": "CA1", "AnsweredBy": "human"})
        assert "<Gather" in r.text and "Hey Marcos, hier ist Theo. Dein Flug morgen wurde gestrichen." in r.text

        weiter = pfad.replace("/telefon/start", "/telefon/weiter")
        r = _twilio_post(c, weiter, {"CallSid": "CA1", "SpeechResult": "Okay, such mir den nächsten Flug"})
        assert "Mach ich" in r.text and "<Gather" in r.text
        assert "TELEFONAT" in claude.anfragen[-1]["system"]
        r = _twilio_post(c, weiter, {"CallSid": "CA1", "SpeechResult": "Danke, tschüss"})
        assert "<Hangup/>" in r.text

        # Fremde dürfen Theo nicht anrufen, du schon
        assert "<Reject" in _twilio_post(c, "/telefon/start", {"CallSid": "CA2", "From": "+49170999999"}).text
        r = _twilio_post(c, "/telefon/start", {"CallSid": "CA3", "From": "+491511234567"})
        assert "Hey Marcos, was gibt" in r.text


def test_skills_werden_gespeichert_und_im_kontext_angeboten(tmp_path):
    claude = FakeClaude([
        antwort(text("Merk ich mir so."), tool("skill_speichern", {"name": "Rechnung Vermieter", "wann": "Mail vom Vermieter mit Rechnung",
                                                                     "anleitung": "Betrag prüfen, Aufgabe 'überweisen' mit Frist anlegen"})),
        antwort(text("Merk ich mir so.")),
        antwort(text("Alles klar.")),
    ])
    s = _settings(tmp_path, google_refresh_token="")
    app = create_app(s, client=claude, http_transport=httpx.MockTransport(FakeNetz()))
    with TestClient(app) as c:
        c.post("/frage", params={"key": TOKEN}, json={"text": "Wenn der Vermieter eine Rechnung schickt, mach immer …"})
        app.state.d.haupt.assistent.gespraech.zuletzt = 0  # neues Gespräch
        c.post("/frage", params={"key": TOKEN}, json={"text": "Hallo"})
    erste = claude.anfragen[-1]["messages"][0]["content"]
    assert "Deine Skills" in erste and "Rechnung Vermieter – Mail vom Vermieter mit Rechnung" in erste
    assert {"skill_speichern", "skill_lesen"} <= {t["name"] for t in claude.anfragen[0]["tools"]}
    assert "anrufen" not in {t["name"] for t in claude.anfragen[0]["tools"]}  # ohne Twilio kein Anruf-Werkzeug


def test_echtzeit_gespraech_mit_unterbrechen(tmp_path):
    import pytest
    from starlette.websockets import WebSocketDisconnect

    netz = FakeNetz()
    claude = FakeClaude([
        antwort(text("Mach ich – ich schau gleich nach dem nächsten Flug."), tool("erinnerung", {"text": "Flug umbuchen", "wann": "2099-01-01T09:00"})),
        antwort(text("Steht drin.")),
    ])
    s = _settings(tmp_path, twilio_sid="AC1", twilio_token=TWILIO_TOKEN, twilio_nummer="+4930123", telefon_nummer="+49 151 1234567")
    app = create_app(s, client=claude, http_transport=httpx.MockTransport(netz))
    with TestClient(app) as c:
        r = _twilio_post(c, "/telefon/start", {"CallSid": "CA9", "From": "+491511234567"})
        assert "<ConversationRelay" in r.text and 'voice="de-DE-Chirp3-HD-Charon"' in r.text and 'interruptible="any"' in r.text
        aid = r.text.split("/telefon/relay?anruf=")[1].split('"')[0]
        anruf = app.state.d.telefon.anrufe[aid]

        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect("/telefon/relay?anruf=gibtsnicht") as ws:
                ws.receive_json()

        with c.websocket_connect(f"/telefon/relay?anruf={aid}") as ws:
            ws.send_json({"type": "setup", "callSid": "CA9"})
            ws.send_json({"type": "prompt", "voicePrompt": "Erinner mich morgen ans Umbuchen", "last": True})
            gesagt = []
            while True:
                m = ws.receive_json()
                gesagt.append(m["token"])
                if m["last"]:
                    break
            assert "Mach ich" in "".join(gesagt) and "Steht drin." in "".join(gesagt)
            assert "TELEFONAT" in claude.anfragen[0]["system"]
            ws.send_json({"type": "interrupt", "utteranceUntilInterrupt": "Steht"})
            ws.send_json({"type": "prompt", "voicePrompt": "Danke, tschüss", "last": True})
            assert ws.receive_json()["token"] == "Alles klar, bis später!"
            assert ws.receive_json() == {"type": "end"}
        assert anruf.gespraech.messages[-1]["content"] == "Steht – (unterbrochen)"
        assert aid not in app.state.d.telefon.anrufe
