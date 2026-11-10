"""Google Kalender und Gmail über die REST-APIs, mit einem Refresh-Token."""

from __future__ import annotations

import asyncio
import base64
import time
from datetime import datetime, timedelta
from email.message import EmailMessage
from email.utils import parseaddr
from urllib.parse import quote
from zoneinfo import ZoneInfo

import httpx

from .textutil import html_zu_text, kuerzen

TOKEN_URL = "https://oauth2.googleapis.com/token"
CAL_URL = "https://www.googleapis.com/calendar/v3"
GMAIL_URL = "https://gmail.googleapis.com/gmail/v1/users/me"
TASKS_URL = "https://tasks.googleapis.com/tasks/v1"
PEOPLE_URL = "https://people.googleapis.com/v1"


class GoogleFehler(RuntimeError):
    pass


class GoogleClient:
    def __init__(self, client_id: str, client_secret: str, refresh_token: str, http: httpx.AsyncClient):
        self._client_id = client_id
        self._client_secret = client_secret
        self._refresh_token = refresh_token
        self._http = http
        self._token = ""
        self._token_bis = 0.0

    async def _access_token(self) -> str:
        if self._token and time.time() < self._token_bis - 60:
            return self._token
        r = await self._http.post(
            TOKEN_URL,
            data={
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "refresh_token": self._refresh_token,
                "grant_type": "refresh_token",
            },
        )
        if r.status_code != 200:
            raise GoogleFehler(
                "Google-Anmeldung abgelaufen oder ungültig. "
                "google_login.py nochmal ausführen und GOOGLE_REFRESH_TOKEN ersetzen. "
                f"({r.status_code}: {r.text[:200]})"
            )
        data = r.json()
        self._token = data["access_token"]
        self._token_bis = time.time() + int(data.get("expires_in", 3600))
        return self._token

    async def anfrage(self, methode: str, url: str, **kwargs) -> dict:
        token = await self._access_token()
        headers = kwargs.pop("headers", {}) | {"Authorization": f"Bearer {token}"}
        r = await self._http.request(methode, url, headers=headers, **kwargs)
        if r.status_code >= 400:
            raise GoogleFehler(f"Google-API Fehler {r.status_code}: {r.text[:300]}")
        return r.json() if r.content else {}


# --------------------------------------------------------------------------- Kalender


TAGE_KURZ = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
SEP = "::"  # Termin-IDs sind "kalender-id::event-id", damit auch Termine in Nebenkalendern änderbar sind


def _zeit_fuer_google(wert: str, tz: str) -> dict:
    """'2026-11-12' -> ganztägig, '2026-11-12T14:00' -> Uhrzeit in der Zeitzone."""
    if "T" not in wert:
        return {"date": wert}
    return {"dateTime": wert if len(wert) > 16 else wert + ":00", "timeZone": tz}


def _termin_kurz(e: dict, tz: ZoneInfo, cal_id: str = "primary") -> dict:
    start = e.get("start", {})
    ende = e.get("end", {})
    if "dateTime" in start:
        s = datetime.fromisoformat(start["dateTime"]).astimezone(tz)
        en = datetime.fromisoformat(ende["dateTime"]).astimezone(tz)
        zeit = f"{TAGE_KURZ[s.weekday()]} {s:%d.%m.%Y %H:%M}–{en:%H:%M}"
    else:
        d = datetime.fromisoformat(start.get("date", "1970-01-01"))
        zeit = f"{TAGE_KURZ[d.weekday()]} {d:%d.%m.%Y} ganztägig"
    out = {"id": f"{cal_id}{SEP}{e.get('id')}", "zeit": zeit, "titel": e.get("summary", "(ohne Titel)")}
    if e.get("location"):
        out["ort"] = e["location"]
    if e.get("calendar"):
        out["kalender"] = e["calendar"]
    return out


def _teile_id(termin_id: str) -> tuple[str, str]:
    if SEP in termin_id:
        cal, ev = termin_id.split(SEP, 1)
        return cal, ev
    return "primary", termin_id


class Kalender:
    def __init__(self, google: GoogleClient, zeitzone: str):
        self.g = google
        self.tz_name = zeitzone
        self.tz = ZoneInfo(zeitzone)

    def _url(self, cal_id: str, event_id: str = "") -> str:
        url = f"{CAL_URL}/calendars/{quote(cal_id, safe='')}/events"
        return f"{url}/{quote(event_id, safe='')}" if event_id else url

    async def termine(self, von: str, bis: str, suche: str = "") -> list[dict]:
        def grenze(wert: str, ende: bool) -> str:
            if "T" in wert:
                dt = datetime.fromisoformat(wert)
            else:
                dt = datetime.fromisoformat(wert + "T00:00")
                if ende:
                    dt += timedelta(days=1)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=self.tz)
            return dt.isoformat()

        kalender = await self.g.anfrage("GET", f"{CAL_URL}/users/me/calendarList", params={"minAccessRole": "reader"})
        ziele = [
            (c["id"], c.get("summaryOverride") or c.get("summary", ""))
            for c in kalender.get("items", [])
            if c.get("selected", True)
        ] or [("primary", "")]

        async def lade(cal_id: str, cal_name: str) -> list[tuple[dict, str]]:
            params = {
                "timeMin": grenze(von, False),
                "timeMax": grenze(bis, True),
                "singleEvents": "true",
                "orderBy": "startTime",
                "maxResults": "50",
            }
            if suche:
                params["q"] = suche
            try:
                data = await self.g.anfrage("GET", self._url(cal_id), params=params)
            except GoogleFehler:
                return []
            out = []
            for e in data.get("items", []):
                if e.get("status") == "cancelled":
                    continue
                if len(ziele) > 1 and cal_name:
                    e["calendar"] = cal_name
                out.append((e, cal_id))
            return out

        alle = [x for teil in await asyncio.gather(*(lade(c, n) for c, n in ziele[:10])) for x in teil]

        def sortkey(x: tuple[dict, str]) -> str:
            s = x[0].get("start", {})
            if "dateTime" in s:
                return datetime.fromisoformat(s["dateTime"]).astimezone(self.tz).isoformat()
            return s.get("date", "") + "T00:00"

        alle.sort(key=sortkey)
        return [_termin_kurz(e, self.tz, cal) for e, cal in alle[:60]]

    async def eintragen(
        self, titel: str, start: str, ende: str = "", ort: str = "", notiz: str = "", erinnerung_min: int | None = None
    ) -> dict:
        if not ende:
            if "T" in start:
                ende = (datetime.fromisoformat(start) + timedelta(hours=1)).isoformat(timespec="minutes")
            else:
                ende = (datetime.fromisoformat(start) + timedelta(days=1)).date().isoformat()
        elif "T" not in start and "T" not in ende and ende == start:
            ende = (datetime.fromisoformat(ende) + timedelta(days=1)).date().isoformat()
        body: dict = {
            "summary": titel,
            "start": _zeit_fuer_google(start, self.tz_name),
            "end": _zeit_fuer_google(ende, self.tz_name),
        }
        if ort:
            body["location"] = ort
        if notiz:
            body["description"] = notiz
        if erinnerung_min is not None:
            body["reminders"] = {"useDefault": False, "overrides": [{"method": "popup", "minutes": erinnerung_min}]}
        e = await self.g.anfrage("POST", self._url("primary"), json=body)
        return _termin_kurz(e, self.tz)

    async def holen(self, termin_id: str) -> dict:
        cal, ev = _teile_id(termin_id)
        return await self.g.anfrage("GET", self._url(cal, ev))

    async def aendern(self, termin_id: str, titel: str = "", start: str = "", ende: str = "", ort: str | None = None) -> dict:
        cal, ev = _teile_id(termin_id)
        alt = await self.holen(termin_id)
        body: dict = {}
        if titel:
            body["summary"] = titel
        if ort is not None:
            body["location"] = ort
        if start:
            body["start"] = _zeit_fuer_google(start, self.tz_name)
            if not ende:
                # Dauer beibehalten
                a_s, a_e = alt.get("start", {}), alt.get("end", {})
                if "dateTime" in a_s and "T" in start:
                    dauer = datetime.fromisoformat(a_e["dateTime"]) - datetime.fromisoformat(a_s["dateTime"])
                    ende = (datetime.fromisoformat(start) + dauer).isoformat(timespec="minutes")
                elif "T" in start:
                    ende = (datetime.fromisoformat(start) + timedelta(hours=1)).isoformat(timespec="minutes")
                else:
                    ende = (datetime.fromisoformat(start) + timedelta(days=1)).date().isoformat()
        if ende:
            body["end"] = _zeit_fuer_google(ende, self.tz_name)
        if not body:
            raise ValueError("Nichts zu ändern angegeben.")
        e = await self.g.anfrage("PATCH", self._url(cal, ev), json=body)
        return _termin_kurz(e, self.tz, cal)

    async def loeschen(self, termin_id: str) -> None:
        cal, ev = _teile_id(termin_id)
        await self.g.anfrage("DELETE", self._url(cal, ev))


# --------------------------------------------------------------------------- Aufgaben (Google Tasks)


class Aufgaben:
    def __init__(self, google: GoogleClient):
        self.g = google
        self._listen: dict[str, str] = {}

    async def listen(self, neu_laden: bool = False) -> dict[str, str]:
        if neu_laden or not self._listen:
            data = await self.g.anfrage("GET", f"{TASKS_URL}/users/@me/lists", params={"maxResults": "100"})
            self._listen = {l["title"]: l["id"] for l in data.get("items", [])}
        return self._listen

    async def liste_id(self, name: str = "", anlegen: bool = False) -> str:
        listen = await self.listen()
        if not name:
            return next(iter(listen.values()), "@default")
        for titel, lid in listen.items():
            if titel.lower() == name.lower():
                return lid
        if not anlegen:
            raise ValueError(f"Liste {name!r} gibt es nicht. Vorhanden: {', '.join(listen) or 'keine'}")
        neu = await self.g.anfrage("POST", f"{TASKS_URL}/users/@me/lists", json={"title": name})
        self._listen[name] = neu["id"]
        return neu["id"]

    async def offene(self, liste: str = "") -> list[dict]:
        lid = await self.liste_id(liste)
        data = await self.g.anfrage(
            "GET", f"{TASKS_URL}/lists/{lid}/tasks", params={"showCompleted": "false", "maxResults": "100"}
        )
        out = []
        for t in data.get("items", []):
            eintrag = {"id": t["id"], "titel": t.get("title", "")}
            if t.get("due"):
                eintrag["faellig"] = t["due"][:10]
            if t.get("notes"):
                eintrag["notiz"] = kuerzen(t["notes"], 200)
            out.append(eintrag)
        return out

    async def neu(self, titel: str, liste: str = "", faellig: str = "", notiz: str = "", anlegen: bool = True) -> dict:
        lid = await self.liste_id(liste, anlegen=anlegen)
        body: dict = {"title": titel}
        if faellig:
            body["due"] = faellig[:10] + "T00:00:00.000Z"
        if notiz:
            body["notes"] = notiz
        t = await self.g.anfrage("POST", f"{TASKS_URL}/lists/{lid}/tasks", json=body)
        return {"id": t["id"], "titel": t.get("title", titel)}

    async def erledigt(self, aufgabe_id: str, liste: str = "") -> None:
        lid = await self.liste_id(liste)
        await self.g.anfrage("PATCH", f"{TASKS_URL}/lists/{lid}/tasks/{aufgabe_id}", json={"status": "completed"})

    async def loeschen(self, aufgabe_id: str, liste: str = "") -> None:
        lid = await self.liste_id(liste)
        await self.g.anfrage("DELETE", f"{TASKS_URL}/lists/{lid}/tasks/{aufgabe_id}")


# --------------------------------------------------------------------------- Kontakte


class Kontakte:
    def __init__(self, google: GoogleClient):
        self.g = google
        self._aufgewaermt = False

    async def suchen(self, name: str) -> list[dict]:
        mask = "names,emailAddresses,phoneNumbers"
        if not self._aufgewaermt:
            # Google verlangt eine leere „Aufwärm“-Anfrage, damit der Suchindex aktuell ist.
            for pfad in ("people:searchContacts", "otherContacts:search"):
                try:
                    await self.g.anfrage("GET", f"{PEOPLE_URL}/{pfad}", params={"query": "", "readMask": mask})
                except GoogleFehler:
                    pass
            self._aufgewaermt = True

        async def suche(pfad: str, readmask: str) -> list[dict]:
            try:
                data = await self.g.anfrage(
                    "GET", f"{PEOPLE_URL}/{pfad}", params={"query": name, "readMask": readmask, "pageSize": "10"}
                )
            except GoogleFehler:
                return []
            return [r.get("person", {}) for r in data.get("results", [])]

        gespeichert, andere = await asyncio.gather(
            suche("people:searchContacts", mask), suche("otherContacts:search", "names,emailAddresses,phoneNumbers")
        )
        out, gesehen = [], set()
        for quelle, personen in (("Kontakt", gespeichert), ("schon gemailt", andere)):
            for p in personen:
                eintrag = {
                    "name": (p.get("names") or [{}])[0].get("displayName", ""),
                    "mails": [m["value"] for m in p.get("emailAddresses", []) if m.get("value")],
                    "telefon": [t["value"] for t in p.get("phoneNumbers", []) if t.get("value")],
                    "quelle": quelle,
                }
                schluessel = (eintrag["name"], tuple(eintrag["mails"]))
                if schluessel in gesehen or not (eintrag["mails"] or eintrag["telefon"]):
                    continue
                gesehen.add(schluessel)
                out.append(eintrag)
        return out[:10]


# --------------------------------------------------------------------------- Gmail


def _b64url_decode(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def _gmail_text(payload: dict) -> str:
    """Sucht den Textteil einer Gmail-Nachricht (bevorzugt text/plain)."""
    plain: list[str] = []
    html: list[str] = []

    def walk(part: dict) -> None:
        mime = part.get("mimeType", "")
        data = part.get("body", {}).get("data")
        if data and mime == "text/plain":
            plain.append(_b64url_decode(data).decode("utf-8", "replace"))
        elif data and mime == "text/html":
            html.append(_b64url_decode(data).decode("utf-8", "replace"))
        for sub in part.get("parts", []) or []:
            walk(sub)

    walk(payload)
    if plain:
        return "\n".join(plain)
    return html_zu_text("\n".join(html))


class GmailPostfach:
    def __init__(self, google: GoogleClient, name: str = "gmail"):
        self.g = google
        self.name = name
        self._adresse = ""

    async def adresse(self) -> str:
        if not self._adresse:
            prof = await self.g.anfrage("GET", f"{GMAIL_URL}/profile")
            self._adresse = prof.get("emailAddress", "")
        return self._adresse

    async def suchen(self, von="", betreff="", text="", nur_ungelesen=False, tage=0, anzahl=8) -> list[dict]:
        teile = []
        if von:
            teile.append(f"from:({von})")
        if betreff:
            teile.append(f"subject:({betreff})")
        if text:
            teile.append(text)
        if nur_ungelesen:
            teile.append("is:unread")
        if tage:
            teile.append(f"newer_than:{int(tage)}d")
        teile.append("-in:spam -in:trash")
        if not (von or betreff or text):
            teile.append("in:inbox")
        data = await self.g.anfrage(
            "GET", f"{GMAIL_URL}/messages", params={"q": " ".join(teile), "maxResults": str(min(anzahl, 20))}
        )
        async def kopf(mid: str) -> dict:
            msg = await self.g.anfrage(
                "GET",
                f"{GMAIL_URL}/messages/{mid}",
                params=[("format", "metadata"), ("metadataHeaders", "From"), ("metadataHeaders", "Subject"), ("metadataHeaders", "Date")],
            )
            h = {x["name"].lower(): x["value"] for x in msg.get("payload", {}).get("headers", [])}
            return {
                "id": mid,
                "von": h.get("from", ""),
                "betreff": h.get("subject", ""),
                "datum": h.get("date", ""),
                "vorschau": kuerzen(msg.get("snippet", ""), 160),
                "ungelesen": "UNREAD" in msg.get("labelIds", []),
            }

        return list(await asyncio.gather(*(kopf(m["id"]) for m in data.get("messages", []))))

    async def markieren(self, mail_id: str, gelesen: bool | None = None, archivieren: bool = False) -> None:
        entfernen, hinzu = [], []
        if gelesen is True:
            entfernen.append("UNREAD")
        elif gelesen is False:
            hinzu.append("UNREAD")
        if archivieren:
            entfernen.append("INBOX")
        await self.g.anfrage(
            "POST", f"{GMAIL_URL}/messages/{mail_id}/modify", json={"addLabelIds": hinzu, "removeLabelIds": entfernen}
        )

    async def lesen(self, mail_id: str) -> dict:
        msg = await self.g.anfrage("GET", f"{GMAIL_URL}/messages/{mail_id}", params={"format": "full"})
        payload = msg.get("payload", {})
        h = {x["name"].lower(): x["value"] for x in payload.get("headers", [])}
        return {
            "id": mail_id,
            "von": h.get("from", ""),
            "an": h.get("to", ""),
            "betreff": h.get("subject", ""),
            "datum": h.get("date", ""),
            "text": kuerzen(_gmail_text(payload).strip(), 6000),
            "_message_id": h.get("message-id", ""),
            "_thread_id": msg.get("threadId", ""),
            "_antwort_an": h.get("reply-to") or h.get("from", ""),
        }

    async def senden(self, an: str, betreff: str, text: str, antwort_auf: str = "") -> None:
        mail = EmailMessage()
        mail["To"] = an
        mail["From"] = await self.adresse()
        mail["Subject"] = betreff
        body: dict = {}
        if antwort_auf:
            orig = await self.lesen(antwort_auf)
            if orig["_message_id"]:
                mail["In-Reply-To"] = orig["_message_id"]
                mail["References"] = orig["_message_id"]
            body["threadId"] = orig["_thread_id"]
        mail.set_content(text)
        body["raw"] = base64.urlsafe_b64encode(mail.as_bytes()).decode()
        await self.g.anfrage("POST", f"{GMAIL_URL}/messages/send", json=body)

    async def ist_bekannt(self, adresse: str) -> bool:
        """Hast du mit der Adresse schon mal Mails ausgetauscht?"""
        data = await self.g.anfrage("GET", f"{GMAIL_URL}/messages",
                                    params={"q": f"to:{adresse} OR from:{adresse}", "maxResults": "1"})
        return bool(data.get("messages"))

    async def antwort_ziel(self, mail_id: str) -> tuple[str, str]:
        orig = await self.lesen(mail_id)
        betreff = orig["betreff"]
        if not betreff.lower().startswith("re:"):
            betreff = "Re: " + betreff
        return parseaddr(orig["_antwort_an"])[1] or orig["_antwort_an"], betreff
