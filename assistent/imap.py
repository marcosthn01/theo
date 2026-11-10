"""Yahoo-Mail (oder jedes andere Postfach) über IMAP/SMTP mit App-Passwort."""

from __future__ import annotations

import asyncio
import email
import imaplib
import smtplib
import ssl
from datetime import datetime, timedelta
from email import policy
from email.message import EmailMessage
from email.utils import make_msgid, parseaddr

from .config import ImapKonto
from .textutil import html_zu_text, kuerzen


def _imap_string(wert: str) -> str:
    return '"' + wert.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _text_aus_mail(msg: email.message.EmailMessage) -> str:
    teil = msg.get_body(preferencelist=("plain",))
    if teil is not None:
        return teil.get_content()
    teil = msg.get_body(preferencelist=("html",))
    if teil is not None:
        return html_zu_text(teil.get_content())
    return ""


class ImapPostfach:
    def __init__(self, konto: ImapKonto):
        self.k = konto
        self.name = konto.name

    async def adresse(self) -> str:
        return self.k.adresse

    def _verbinden(self) -> imaplib.IMAP4_SSL:
        conn = imaplib.IMAP4_SSL(self.k.imap_host, self.k.imap_port, timeout=20)
        conn.login(self.k.adresse, self.k.passwort)
        conn.select("INBOX", readonly=True)
        return conn

    # ---- suchen -------------------------------------------------------------

    def _suchen_sync(self, von, betreff, text, nur_ungelesen, tage, anzahl) -> list[dict]:
        kriterien: list[str] = []
        # imaplib kann nur einen Nicht-ASCII-Wert (Umlaute) als „Literal“ ganz am Ende schicken.
        literal: tuple[str, bytes] | None = None
        for schluessel, wert in (("FROM", von), ("SUBJECT", betreff), ("TEXT", text)):
            if not wert:
                continue
            if wert.isascii():
                kriterien += [schluessel, _imap_string(wert)]
            elif literal is None:
                literal = (schluessel, wert.encode("utf-8"))
        if nur_ungelesen:
            kriterien.append("UNSEEN")
        if tage:
            seit = datetime.now() - timedelta(days=int(tage))
            kriterien += ["SINCE", seit.strftime("%d-%b-%Y")]
        if not kriterien and literal is None:
            kriterien.append("ALL")

        conn = self._verbinden()
        try:
            if literal is not None:
                conn.literal = literal[1]
                typ, data = conn.uid("SEARCH", "CHARSET", "UTF-8", *kriterien, literal[0])
            else:
                typ, data = conn.uid("SEARCH", *kriterien)
            if typ != "OK":
                return []
            uids = data[0].split()[-min(anzahl, 20):][::-1]
            out = []
            for uid in uids:
                typ, teile = conn.uid(
                    "FETCH", uid, "(FLAGS BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)] BODY.PEEK[TEXT]<0.600>)"
                )
                if typ != "OK":
                    continue
                header_bytes = b""
                text_bytes = b""
                flags = b""
                for teil in teile:
                    if isinstance(teil, tuple):
                        if b"HEADER" in teil[0]:
                            header_bytes = teil[1]
                        else:
                            text_bytes = teil[1]
                        flags += teil[0]
                kopf = email.message_from_bytes(header_bytes, policy=policy.default)
                vorschau = text_bytes.decode("utf-8", "replace")
                if "<" in vorschau and ">" in vorschau:
                    vorschau = html_zu_text(vorschau)
                out.append(
                    {
                        "id": uid.decode(),
                        "von": str(kopf.get("From", "")),
                        "betreff": str(kopf.get("Subject", "")),
                        "datum": str(kopf.get("Date", "")),
                        "vorschau": kuerzen(" ".join(vorschau.split()), 160),
                        "ungelesen": b"\\Seen" not in flags,
                    }
                )
            return out
        finally:
            try:
                conn.logout()
            except Exception:
                pass

    async def suchen(self, von="", betreff="", text="", nur_ungelesen=False, tage=0, anzahl=8) -> list[dict]:
        return await asyncio.to_thread(self._suchen_sync, von, betreff, text, nur_ungelesen, tage, anzahl)

    # ---- lesen --------------------------------------------------------------

    def _lesen_sync(self, mail_id: str) -> dict:
        conn = self._verbinden()
        try:
            typ, teile = conn.uid("FETCH", mail_id.encode(), "(BODY.PEEK[])")
            raw = next((t[1] for t in teile if isinstance(t, tuple)), None)
            if typ != "OK" or raw is None:
                raise RuntimeError(f"Mail {mail_id} nicht gefunden")
            msg = email.message_from_bytes(raw, policy=policy.default)
            return {
                "id": mail_id,
                "von": str(msg.get("From", "")),
                "an": str(msg.get("To", "")),
                "betreff": str(msg.get("Subject", "")),
                "datum": str(msg.get("Date", "")),
                "text": kuerzen(_text_aus_mail(msg).strip(), 6000),
                "_message_id": str(msg.get("Message-ID", "")),
                "_antwort_an": str(msg.get("Reply-To") or msg.get("From", "")),
            }
        finally:
            try:
                conn.logout()
            except Exception:
                pass

    async def lesen(self, mail_id: str) -> dict:
        return await asyncio.to_thread(self._lesen_sync, mail_id)

    # ---- markieren / archivieren -------------------------------------------

    def _markieren_sync(self, mail_id: str, gelesen: bool | None, archivieren: bool) -> None:
        conn = imaplib.IMAP4_SSL(self.k.imap_host, self.k.imap_port, timeout=20)
        try:
            conn.login(self.k.adresse, self.k.passwort)
            conn.select("INBOX")
            uid = mail_id.encode()
            if gelesen is True:
                conn.uid("STORE", uid, "+FLAGS", "(\\Seen)")
            elif gelesen is False:
                conn.uid("STORE", uid, "-FLAGS", "(\\Seen)")
            if archivieren:
                typ, _ = conn.uid("MOVE", uid, "Archive")
                if typ != "OK":
                    conn.uid("COPY", uid, "Archive")
                    conn.uid("STORE", uid, "+FLAGS", "(\\Deleted)")
                    conn.expunge()
        finally:
            try:
                conn.logout()
            except Exception:
                pass

    async def markieren(self, mail_id: str, gelesen: bool | None = None, archivieren: bool = False) -> None:
        await asyncio.to_thread(self._markieren_sync, mail_id, gelesen, archivieren)

    # ---- senden -------------------------------------------------------------

    def _senden_sync(self, mail: EmailMessage) -> None:
        with smtplib.SMTP_SSL(self.k.smtp_host, self.k.smtp_port, context=ssl.create_default_context(), timeout=30) as s:
            s.login(self.k.adresse, self.k.passwort)
            s.send_message(mail)

    async def senden(self, an: str, betreff: str, text: str, antwort_auf: str = "") -> None:
        mail = EmailMessage()
        mail["To"] = an
        mail["From"] = self.k.adresse
        mail["Subject"] = betreff
        mail["Message-ID"] = make_msgid(domain=self.k.adresse.split("@")[-1])
        if antwort_auf:
            orig = await self.lesen(antwort_auf)
            if orig["_message_id"]:
                mail["In-Reply-To"] = orig["_message_id"]
                mail["References"] = orig["_message_id"]
        mail.set_content(text)
        await asyncio.to_thread(self._senden_sync, mail)

    def _bekannt_sync(self, adresse: str) -> bool:
        conn = self._verbinden()
        try:
            typ, data = conn.uid("SEARCH", "FROM", _imap_string(adresse))
            return typ == "OK" and bool(data and data[0].split())
        finally:
            try:
                conn.logout()
            except Exception:
                pass

    async def ist_bekannt(self, adresse: str) -> bool:
        """Hat dir die Adresse schon mal geschrieben?"""
        return await asyncio.to_thread(self._bekannt_sync, adresse)

    async def antwort_ziel(self, mail_id: str) -> tuple[str, str]:
        orig = await self.lesen(mail_id)
        betreff = orig["betreff"]
        if not betreff.lower().startswith("re:"):
            betreff = "Re: " + betreff
        return parseaddr(orig["_antwort_an"])[1] or orig["_antwort_an"], betreff
