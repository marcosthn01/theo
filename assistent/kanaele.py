"""Wege, auf denen der Assistent antwortet: WhatsApp (Meta-Brille) und Push (ntfy)."""

from __future__ import annotations

import hashlib
import hmac
import logging
from datetime import datetime

import httpx

from .config import Settings, nur_ziffern

log = logging.getLogger("assistent.kanaele")

WA_MAX = 4000  # WhatsApp erlaubt 4096 Zeichen pro Nachricht


def signatur_ok(app_secret: str, body: bytes, header: str) -> bool:
    if not app_secret:
        return True  # nicht konfiguriert: nur Absendernummer wird geprüft
    if not header.startswith("sha256="):
        return False
    erwartet = hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(erwartet, header.removeprefix("sha256="))


def nachrichten_aus_webhook(daten: dict) -> list[dict]:
    """Zieht die eingehenden Nachrichten aus dem verschachtelten Meta-Format."""
    out = []
    for entry in daten.get("entry", []) or []:
        for change in entry.get("changes", []) or []:
            value = change.get("value", {}) or {}
            for m in value.get("messages", []) or []:
                typ = m.get("type")
                text = ""
                if typ == "text":
                    text = m.get("text", {}).get("body", "")
                elif typ == "button":
                    text = m.get("button", {}).get("text", "")
                elif typ == "interactive":
                    inter = m.get("interactive", {})
                    text = (inter.get("button_reply") or inter.get("list_reply") or {}).get("title", "")
                out.append({"id": m.get("id", ""), "von": m.get("from", ""), "typ": typ, "text": text})
    return out


class WhatsApp:
    def __init__(self, s: Settings, http: httpx.AsyncClient):
        self.s = s
        self.http = http
        self.url = f"https://graph.facebook.com/{s.wa_api_version}/{s.wa_phone_number_id}/messages"

    def ist_ich(self, nummer: str) -> bool:
        return nur_ziffern(nummer) == nur_ziffern(self.s.wa_meine_nummer)

    async def senden(self, text: str, an: str | None = None) -> bool:
        an = nur_ziffern(an or self.s.wa_meine_nummer)
        ok = True
        for i in range(0, len(text), WA_MAX):
            r = await self.http.post(
                self.url,
                headers={"Authorization": f"Bearer {self.s.wa_token}"},
                json={
                    "messaging_product": "whatsapp",
                    "to": an,
                    "type": "text",
                    "text": {"body": text[i : i + WA_MAX], "preview_url": False},
                },
            )
            if r.status_code >= 400:
                log.error("WhatsApp senden fehlgeschlagen: %s %s", r.status_code, r.text[:300])
                ok = False
        return ok

    async def gelesen(self, nachricht_id: str) -> None:
        """Blaue Haken + Tipp-Anzeige, damit man sieht, dass er dran ist."""
        try:
            await self.http.post(
                self.url,
                headers={"Authorization": f"Bearer {self.s.wa_token}"},
                json={
                    "messaging_product": "whatsapp",
                    "status": "read",
                    "message_id": nachricht_id,
                    "typing_indicator": {"type": "text"},
                },
            )
        except httpx.HTTPError:
            pass


class Ntfy:
    def __init__(self, s: Settings, http: httpx.AsyncClient):
        self.url = f"{s.ntfy_server.rstrip('/')}/{s.ntfy_topic}"
        self.http = http
        self.titel = s.name

    async def senden(self, text: str, um: datetime | None = None) -> bool:
        """Schickt sofort oder – mit `um` – zeitversetzt (ntfy.sh erlaubt bis zu 3 Tage)."""
        headers = {"Title": self.titel}
        if um is not None:
            headers["At"] = str(int(um.timestamp()))
            headers["Tags"] = "alarm_clock"
        try:
            r = await self.http.post(self.url, content=text.encode(), headers=headers)
            return r.status_code < 400
        except httpx.HTTPError:
            log.exception("ntfy fehlgeschlagen")
            return False
