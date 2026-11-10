import time

import httpx
import pytest
from fastapi.testclient import TestClient

from assistent.app import create_app
from assistent.config import Settings
from assistent.einkauf import DateiListen, Einkauf, listenname

from test_assistent import TOKEN, FakeClaude, FakeNetz, antwort, frage, text, tool


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.parametrize(
    "gesagt, liste",
    [("dm", "Einkauf DM"), ("DM-Einkaufsliste", "Einkauf DM"), ("meine Rewe Liste", "Einkauf Rewe"),
     ("Drogerie", "Einkauf DM"), ("", "Einkauf"), ("Wochenmarkt", "Einkauf Wochenmarkt")],
)
def test_listenname(gesagt, liste):
    assert listenname(gesagt) == liste


@pytest.mark.anyio
async def test_hinzufuegen_doppelte_und_abhaken(tmp_path):
    ek = Einkauf(DateiListen(str(tmp_path)))
    r = await ek.hinzufuegen("DM", ["Klarspüler", "Zahnpasta"])
    assert r == {"liste": "Einkauf DM", "hinzugefuegt": ["Klarspüler", "Zahnpasta"], "stand_schon_drauf": []}
    r = await ek.hinzufuegen("dm-liste", ["klarspüler", "Backpapier"])
    assert r["hinzugefuegt"] == ["Backpapier"] and r["stand_schon_drauf"] == ["klarspüler"]
    await ek.hinzufuegen("Rewe", ["Tomaten 500 g", "Hafermilch"])

    assert await ek.uebersicht() == {
        "Einkauf DM": ["Klarspüler", "Zahnpasta", "Backpapier"],
        "Einkauf Rewe": ["Tomaten 500 g", "Hafermilch"],
    }
    r = await ek.abhaken("rewe", ["Tomate", "Milch"])
    assert r["abgehakt"] == ["Tomaten 500 g"] and r["nicht_auf_der_liste"] == ["Milch"]  # Milch ≠ Hafermilch


def test_bestelltext_mit_links(tmp_path):
    t = Einkauf(DateiListen(str(tmp_path))).bestelltext("Einkauf Rewe", ["Zucchini", "Feta light"])
    assert "Zucchini\n  https://shop.rewe.de/productList?search=Zucchini" in t
    assert "search=Feta+light" in t
    assert "https" not in Einkauf(DateiListen(str(tmp_path))).bestelltext("Einkauf Wochenmarkt", ["Eier"])


def _app(claude, tmp_path, netz=None, **extra):
    netz = netz or FakeNetz()
    s = Settings(anthropic_api_key="x", token=TOKEN, ntfy_topic="theo-test", daten_ordner=str(tmp_path), **extra)
    return create_app(s, client=claude, http_transport=httpx.MockTransport(netz)), netz


def _warte_auf(netz, teil, sekunden=3):
    for _ in range(sekunden * 10):
        if netz.an(teil):
            return netz.an(teil)
        time.sleep(0.1)
    return []


def test_bestellen_bei_rewe_ueber_den_assistenten(tmp_path):
    claude = FakeClaude([
        antwort(tool("einkauf_hinzufuegen", {"laden": "Rewe", "artikel": ["Zucchini"]})),
        antwort(tool("einkauf_bestellen", {"laden": "Rewe"})),
        antwort(text("Zucchini steht auf der Rewe-Liste, die Links sind auf deinem Handy.")),
        antwort(text("Auf der Rewe-Liste steht Zucchini.")),
    ])
    app, netz = _app(claude, tmp_path)
    with TestClient(app) as c:
        r = frage(c, "Bestell mir bei Rewe Zucchini")
        assert r.text.startswith("Zucchini steht")
        push = netz.an("ntfy.sh/theo-test")[0].content.decode()
        assert "Einkauf Rewe" in push and "search=Zucchini" in push

        # Nächstes Gespräch: Listen stehen von Anfang an im Kontext
        app.state.d.haupt.assistent.gespraech.zuletzt = 0
        frage(c, "Was steht auf der Rewe-Liste?")
    erste = claude.anfragen[3]["messages"][0]["content"]
    assert "[Einkaufslisten: Einkauf Rewe: Zucchini]" in erste


def test_auftrag_briefing_kommt_als_push(tmp_path):
    claude = FakeClaude([antwort(text("Guten Morgen! Heute 8 Grad, zwei Termine."))])
    app, netz = _app(claude, tmp_path)
    with TestClient(app) as c:
        assert c.get("/auftrag", params={"key": "falsch", "text": "briefing"}).status_code == 401
        r = c.get("/auftrag", params={"key": TOKEN, "text": "briefing"})
        assert r.status_code == 202
        push = _warte_auf(netz, "ntfy.sh/theo-test")
    assert push and push[0].content.decode().startswith("Guten Morgen")
    nachricht = claude.anfragen[0]["messages"][0]["content"]
    assert "Morgen-Briefing" in nachricht and "Automatischer Auftrag" in nachricht
