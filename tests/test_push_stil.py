import asyncio
import base64
import io
import json
import struct
import time
import zipfile

import httpx
import pytest
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi.testclient import TestClient

from assistent.ablage import DateiAblage, Speicherstand
from assistent.app import create_app
from assistent.config import Settings
from assistent.stil import nachrichten, text_aus_export, wer_bin_ich
from assistent.stimme import Stimme
from assistent.webpush import WebPush, _hmac, b64u, unb64u, verschluesseln

from test_assistent import TOKEN, FakeClaude, FakeNetz, antwort, text, tool


@pytest.fixture
def anyio_backend():
    return "asyncio"


def geraet():
    """Ein simuliertes iPhone-Abo: Schlüsselpaar + Auth-Geheimnis."""
    priv = ec.generate_private_key(ec.SECP256R1())
    pub = priv.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    auth = b"0123456789abcdef"
    return priv, {"endpoint": "https://web.push.apple.com/abc", "keys": {"p256dh": b64u(pub), "auth": b64u(auth)}}


def entschluesseln(body: bytes, priv, abo) -> bytes:
    """Die Gegenseite nach RFC 8291 – so wie das iPhone es macht."""
    salt, rs, idlen = body[:16], struct.unpack("!I", body[16:20])[0], body[20]
    as_public = body[21:21 + idlen]
    chiffre = body[21 + idlen:]
    assert rs == 4096
    ua_public = unb64u(abo["keys"]["p256dh"])
    geteilt = priv.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_public))
    prk_key = _hmac(unb64u(abo["keys"]["auth"]), geteilt)
    ikm = _hmac(prk_key, b"WebPush: info\x00" + ua_public + as_public + b"\x01")
    prk = _hmac(salt, ikm)
    cek = _hmac(prk, b"Content-Encoding: aes128gcm\x00\x01")[:16]
    nonce = _hmac(prk, b"Content-Encoding: nonce\x00\x01")[:12]
    klar = AESGCM(cek).decrypt(nonce, chiffre, None)
    assert klar.endswith(b"\x02")
    return klar[:-1]


def test_verschluesselung_laesst_sich_vom_geraet_lesen():
    priv, abo = geraet()
    body = verschluesseln("Hallo Marcos 👋".encode(), abo["keys"]["p256dh"], abo["keys"]["auth"])
    assert entschluesseln(body, priv, abo).decode() == "Hallo Marcos 👋"


@pytest.mark.anyio
async def test_webpush_senden_mit_vapid_und_aufraeumen(tmp_path):
    priv, abo = geraet()
    _, totes_abo = geraet()
    totes_abo["endpoint"] = "https://fcm.googleapis.com/fcm/send/weg"
    angekommen = []

    def handler(request):
        if "weg" in str(request.url):
            return httpx.Response(410)
        angekommen.append(request)
        return httpx.Response(201)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        wp = WebPush(Speicherstand(DateiAblage(str(tmp_path)), "push"), http, "https://theo.example")
        schluessel = await wp.oeffentlicher_schluessel()
        await wp.abonnieren("marcos", abo)
        await wp.abonnieren("marcos", totes_abo)
        assert await wp.senden("marcos", "Theo", "Klopapier steht auf der Liste.", "https://theo.example/app")
        assert not await wp.senden("jenny", "Theo", "x")  # Jenny hat kein Abo
        # VAPID-Schlüssel bleibt nach Neustart derselbe, totes Abo ist weg
        wp2 = WebPush(Speicherstand(DateiAblage(str(tmp_path)), "push"), http)
        assert await wp2.oeffentlicher_schluessel() == schluessel
        assert len((await wp2._daten())["abos"]["marcos"]) == 1

    r = angekommen[0]
    assert r.headers["content-encoding"] == "aes128gcm" and r.headers["ttl"] == "86400"
    nachricht = json.loads(entschluesseln(r.content, priv, abo))
    assert nachricht == {"titel": "Theo", "text": "Klopapier steht auf der Liste.", "url": "https://theo.example/app"}
    # VAPID-Signatur prüfen wie Apple/Google
    teile = dict(t.split("=", 1) for t in r.headers["authorization"].removeprefix("vapid ").split(", "))
    kopf, inhalt, sig = teile["t"].split(".")
    claims = json.loads(unb64u(inhalt))
    assert claims["aud"] == "https://web.push.apple.com" and claims["sub"] == "https://theo.example" and claims["exp"] > time.time()
    roh = unb64u(sig)
    oeffentlich = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), unb64u(teile["k"]))
    oeffentlich.verify(encode_dss_signature(int.from_bytes(roh[:32], "big"), int.from_bytes(roh[32:], "big")),
                       f"{kopf}.{inhalt}".encode(), ec.ECDSA(hashes.SHA256()))


def test_app_abo_und_nachschicken_bevorzugt_theo_app(tmp_path):
    priv, abo = geraet()
    netz = FakeNetz()
    original = netz.__call__

    def handler(request):
        if "web.push.apple.com" in str(request.url):
            netz.aufrufe.append(request)
            return httpx.Response(201)
        return original(request)

    claude = FakeClaude([antwort(text("Schick ich dir."), tool("push_senden", {"text": "Rezept: Pasta mit Zucchini"}))])
    s = Settings(anthropic_api_key="x", token=TOKEN, nutzername="Marcos", daten_ordner=str(tmp_path), stimme="aus",
                 ntfy_topic="theo-test", adresse="https://theo.example")
    with TestClient(create_app(s, client=claude, http_transport=httpx.MockTransport(handler))) as c:
        assert c.get("/sw.js").headers["content-type"].startswith("application/javascript")
        assert c.get("/icon-192.png").content[:4] == b"\x89PNG"
        m = c.get("/manifest.webmanifest", params={"key": TOKEN}).json()
        assert m["start_url"] == f"/app?key={TOKEN}" and m["display"] == "standalone"
        assert len(unb64u(c.get("/api/push/schluessel", params={"key": TOKEN}).json()["schluessel"])) == 65
        assert c.post("/api/push/abo", params={"key": TOKEN}, json={"endpoint": "http://unsicher"}).status_code == 400
        c.post("/api/push/abo", params={"key": TOKEN}, json=abo)
        c.post("/frage", params={"key": TOKEN}, json={"text": "Schick mir das Rezept aufs Handy"})
        seite = c.get("/app", params={"key": TOKEN}).text
    apple = netz.an("web.push.apple.com")
    assert json.loads(entschluesseln(apple[0].content, priv, abo))["text"] == "Rezept: Pasta mit Zucchini"
    assert not netz.an("ntfy.sh")  # Theo-App hat Vorrang, ntfy nur als Ersatz
    assert 'rel="manifest"' in seite and "/app.js?v=" in seite
    assert "Mitteilungen erlauben" in c.get("/app.js").text


@pytest.mark.anyio
async def test_google_stimme_mit_gratis_bremse(tmp_path):
    aufrufe = []

    def handler(request):
        aufrufe.append(request)
        return httpx.Response(200, json={"audioContent": base64.b64encode(b"mp3-google").decode()})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        zaehler = Speicherstand(DateiAblage(str(tmp_path)), "stimme")
        st = Stimme(http, "auto", google_key="g", openai_key="o", zaehler=zaehler)
        assert st.reihenfolge[:2] == ["google", "openai"]
        assert await st.sprechen("Steht auf der Liste.") == b"mp3-google"
        body = json.loads(aufrufe[0].content)
        assert body["voice"] == {"languageCode": "de-DE", "name": "de-DE-Chirp3-HD-Charon"}
        assert aufrufe[0].headers["x-goog-api-key"] == "g"
        # Kontingent fast voll → Google wird übersprungen, OpenAI springt ein
        daten = await zaehler.lesen()
        daten["zeichen"] = 999_990
        aufrufe.clear()
        await st.sprechen("Das hier ist zu lang für den Rest.")
        assert "api.openai.com" in str(aufrufe[0].url)


IOS = """[03.11.26, 18:02:11] Jenny: Kommst du heute später?
[03.11.26, 18:05:40] Marcos T.: jaa so halb 8 ❤️
[03.11.26, 18:05:52] Marcos T.: soll ich was mitbringen schatz?
[03.11.26, 18:06:10] Jenny: Brot wär super
‎[03.11.26, 18:06:30] Jenny: ‎Bild weggelassen
[03.11.26, 18:07:01] Marcos T.: geht klar 😘
das wird gut
"""
ANDROID = """03.11.26, 18:02 - Jenny: Kommst du heute später?
03.11.26, 18:05 - Marcos: jaa so halb 8 ❤️
"""


def test_whatsapp_export_lesen():
    liste = nachrichten(IOS)
    assert ("Marcos T.", "geht klar 😘\ndas wird gut") in liste
    assert not any("weggelassen" in t for _, t in liste)
    assert nachrichten(ANDROID)[1] == ("Marcos", "jaa so halb 8 ❤️")
    assert wer_bin_ich(liste, "Schatz", "Marcos") == ("Marcos T.", "Jenny")
    assert wer_bin_ich(liste, "Jenny") == ("Marcos T.", "Jenny")
    with pytest.raises(ValueError, match="Wer bist du"):
        wer_bin_ich(liste, "Schatz", "")
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w") as z:
        z.writestr("_chat.txt", IOS)
    assert text_aus_export(puffer.getvalue()) == IOS


def test_schreibstil_lernen_und_beim_naechsten_mal_nutzen(tmp_path):
    claude = FakeClaude([antwort(text("Geht raus."))])
    claude.lernen = {"stil": "Schreibt klein, kurz, nennt sie „schatz“, oft ❤️ und 😘, kaum Satzzeichen.",
                     "beispiele": ["jaa so halb 8 ❤️", "geht klar 😘"]}
    s = Settings(anthropic_api_key="x", token=TOKEN, nutzername="Marcos", daten_ordner=str(tmp_path), stimme="aus",
                 lernen=False)
    export = (IOS * 4).encode()
    with TestClient(create_app(s, client=claude, http_transport=httpx.MockTransport(FakeNetz()))) as c:
        assert c.post("/api/stil", params={"key": TOKEN}, content=export).status_code == 400  # Kontakt fehlt
        r = c.post("/api/stil", params={"key": TOKEN, "kontakt": "Schatz"}, content=export).json()
        assert r["ich_im_chat"] == "Marcos T." and r["anzahl"] == 20 and "klein" in r["stil"]
        # nochmal lernen ersetzt den alten Eintrag
        c.post("/api/stil", params={"key": TOKEN, "kontakt": "Schatz"}, content=export)
        c.post("/frage", params={"key": TOKEN}, json={"text": "Schreib Schatz, dass ich gleich heimkomme"})
        g = c.get("/api/gedaechtnis", params={"key": TOKEN}).json()["eintraege"]
    assert len(g) == 1 and g[0]["art"] == "person" and g[0]["text"].startswith("Schreibstil mit Schatz:")
    assert "„geht klar 😘“" in g[0]["text"]
    gesendet = claude.lern_anfragen[0]["messages"][0]["content"]
    assert "ICH: jaa so halb 8 ❤️" in gesendet and "Schatz: Kommst du heute später?" in gesendet
    assert "Schreibstil mit Schatz" in claude.anfragen[0]["messages"][0]["content"]
