"""Echte Push-Mitteilungen von der Theo-App (Web Push, auf dem iPhone ab iOS 16.4 für Home-Bildschirm-Apps).

Verschlüsselung nach RFC 8291 (aes128gcm) und Absenderkennung nach RFC 8292 (VAPID) – mit der
Bibliothek „cryptography“, ohne weitere Abhängigkeiten. Kostenlos: Apple/Google stellen die Mitteilungen zu.
"""

from __future__ import annotations

import base64
import json
import logging
import os
import struct
import time
from urllib.parse import urlparse

import httpx
from cryptography.hazmat.primitives import hashes, hmac, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .ablage import Speicherstand

log = logging.getLogger("assistent.webpush")


def b64u(daten: bytes) -> str:
    return base64.urlsafe_b64encode(daten).rstrip(b"=").decode()


def unb64u(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _hmac(schluessel: bytes, daten: bytes) -> bytes:
    h = hmac.HMAC(schluessel, hashes.SHA256())
    h.update(daten)
    return h.finalize()


def _roh(oeffentlich: ec.EllipticCurvePublicKey) -> bytes:
    return oeffentlich.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)


def verschluesseln(nutzdaten: bytes, p256dh: str, auth: str, salt: bytes | None = None,
                   absender: ec.EllipticCurvePrivateKey | None = None) -> bytes:
    """RFC 8291: verschlüsselt die Mitteilung so, dass nur das Gerät des Abos sie lesen kann."""
    ua_public = unb64u(p256dh)
    auth_secret = unb64u(auth)
    absender = absender or ec.generate_private_key(ec.SECP256R1())
    as_public = _roh(absender.public_key())
    geteilt = absender.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_public))
    prk_key = _hmac(auth_secret, geteilt)
    ikm = _hmac(prk_key, b"WebPush: info\x00" + ua_public + as_public + b"\x01")
    salt = salt or os.urandom(16)
    prk = _hmac(salt, ikm)
    cek = _hmac(prk, b"Content-Encoding: aes128gcm\x00\x01")[:16]
    nonce = _hmac(prk, b"Content-Encoding: nonce\x00\x01")[:12]
    chiffre = AESGCM(cek).encrypt(nonce, nutzdaten + b"\x02", None)
    return salt + struct.pack("!IB", 4096, len(as_public)) + as_public + chiffre


class WebPush:
    def __init__(self, stand: Speicherstand, http: httpx.AsyncClient, absender_url: str = ""):
        self.stand = stand
        self.http = http
        self.absender_url = absender_url or "https://github.com/marcosthn01"
        self._schluessel: ec.EllipticCurvePrivateKey | None = None
        self.letzter_fehler = ""

    async def _daten(self) -> dict:
        daten = await self.stand.lesen()
        if "vapid" not in daten:
            neu = ec.generate_private_key(ec.SECP256R1())
            daten["vapid"] = neu.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                               serialization.NoEncryption()).decode()
            daten.setdefault("abos", {})
            await self.stand.schreiben()
        if self._schluessel is None:
            self._schluessel = serialization.load_pem_private_key(daten["vapid"].encode(), None)
        return daten

    async def oeffentlicher_schluessel(self) -> str:
        await self._daten()
        return b64u(_roh(self._schluessel.public_key()))

    async def abonnieren(self, person: str, abo: dict) -> None:
        if not (isinstance(abo, dict) and abo.get("endpoint", "").startswith("https://") and abo.get("keys", {}).get("p256dh")):
            raise ValueError("Ungültiges Abo.")
        daten = await self._daten()
        liste = daten.setdefault("abos", {}).setdefault(person, [])
        liste[:] = [a for a in liste if a["endpoint"] != abo["endpoint"]] + [
            {"endpoint": abo["endpoint"], "keys": {"p256dh": abo["keys"]["p256dh"], "auth": abo["keys"]["auth"]}}
        ]
        await self.stand.schreiben()

    async def hat_abo(self, person: str) -> bool:
        return bool((await self._daten()).get("abos", {}).get(person))

    def _jwt(self, endpoint: str) -> str:
        teile = urlparse(endpoint)
        kopf = b64u(json.dumps({"typ": "JWT", "alg": "ES256"}).encode())
        inhalt = b64u(json.dumps({"aud": f"{teile.scheme}://{teile.netloc}", "exp": int(time.time()) + 12 * 3600,
                                  "sub": self.absender_url}).encode())
        r, s = decode_dss_signature(self._schluessel.sign(f"{kopf}.{inhalt}".encode(), ec.ECDSA(hashes.SHA256())))
        return f"{kopf}.{inhalt}.{b64u(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"

    async def senden(self, person: str, titel: str, text: str, url: str = "") -> bool:
        """Schickt an alle Geräte der Person. True, wenn mindestens eins angenommen hat."""
        daten = await self._daten()
        abos = daten.get("abos", {}).get(person, [])
        self.letzter_fehler = ""
        if not abos:
            self.letzter_fehler = "kein Gerät angemeldet"
            return False
        nutzlast = json.dumps({"titel": titel, "text": text, "url": url}, ensure_ascii=False).encode()
        oeffentlich = b64u(_roh(self._schluessel.public_key()))
        ok, kaputt = False, []
        for abo in abos:
            try:
                r = await self.http.post(
                    abo["endpoint"],
                    content=verschluesseln(nutzlast, abo["keys"]["p256dh"], abo["keys"]["auth"]),
                    headers={"Content-Encoding": "aes128gcm", "TTL": "86400", "Urgency": "high",
                             "Content-Type": "application/octet-stream",
                             "Authorization": f"vapid t={self._jwt(abo['endpoint'])}, k={oeffentlich}"},
                    timeout=15,
                )
            except httpx.HTTPError as e:
                log.warning("Web Push nicht zugestellt: %s", e)
                self.letzter_fehler = f"{type(e).__name__}: {e}"
                continue
            if r.status_code in (404, 410):
                kaputt.append(abo["endpoint"])  # Gerät hat das Abo beendet
                self.letzter_fehler = f"{r.status_code}: Gerät hat sich abgemeldet"
            elif r.status_code < 300:
                ok = True
            else:
                log.warning("Web Push abgelehnt: %s %s", r.status_code, r.text[:200])
                self.letzter_fehler = f"{r.status_code}: {r.text[:200]}"
        if kaputt:
            abos[:] = [a for a in abos if a["endpoint"] not in kaputt]
            await self.stand.schreiben()
        return ok
