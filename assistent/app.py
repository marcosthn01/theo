"""Der Webserver.

- /frage        Siri, Garmin, alles mit Text rein → Sprechtext raus
- /auftrag      feste Aufträge (Morgen-Briefing …) im Hintergrund, Ergebnis per Push
- /whatsapp     Webhook für die WhatsApp Cloud API (Meta-Brille)
- /einrichten   persönliche Einrichtungsseite (den Link bekommt jede Person)
- /verwaltung   Übersicht für den Hauptnutzer mit allen Einrichtungs-Links
- /listen       gemeinsame Einkaufslisten zum Abhaken im Laden
- /google/…     Google-Konto verbinden, direkt im Browser
"""

from __future__ import annotations

import asyncio
import hmac
import re
import json
import logging
import os
import secrets
import time
from collections import deque
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from urllib.parse import quote, urlencode
from zoneinfo import ZoneInfo

import anthropic
import httpx
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from starlette.exceptions import HTTPException as StarletteHTTPException
from pathlib import Path

from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response

from . import seiten
from .ablage import DateiAblage, DriveAblage, Speicherstand
from .agent import AUFTRAG, TELEFON, Assistent, Gespraech
from .autonom import Autopilot
from .config import Nutzer, Settings, nur_ziffern
from .einkauf import DateiListen, Einkauf, GoogleListen
from .gedaechtnis import DateiGedaechtnis, GoogleGedaechtnis
from .google import Aufgaben, GmailPostfach, GoogleClient, Kalender, Kontakte
from .imap import ImapPostfach
from .lernen import Lerner, art_von, mailstil_lernen, mit_art
from .planer import Planer, Verbrauch, naechster_termin
from .kanaele import Ntfy, WhatsApp, nachrichten_aus_webhook, signatur_ok
from .puls import Puls
from .stil import stil_lernen
from .stimme import AUSWAHL, Stimme
from .kosten import Kosten, ZaehlenderClient
from .skills import SkillSpeicher
from .telefon import Telefon
from .telefon import signatur_ok as twilio_echt
from .webpush import WebPush
from .tools import Werkzeuge
from .unterwegs import Unterwegs

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("assistent")

GOOGLE_SCOPES = [
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/tasks",
    "https://www.googleapis.com/auth/contacts.readonly",
    "https://www.googleapis.com/auth/contacts.other.readonly",
    "https://www.googleapis.com/auth/drive.appdata",  # Theos unsichtbarer Speicher (Planer, Verbrauch)
]

VORLAGEN = {
    "briefing": (
        "Mach mir mein Morgen-Briefing als kurzen Text zum Lesen: Wetter heute, meine heutigen Termine, "
        "Recovery und Training aus Puls (falls eingerichtet), wichtige ungelesene Mails der letzten 24 Stunden "
        "(Werbung weglassen), fällige To-dos und was auf den Einkaufslisten steht. Höchstens 8 kurze Sätze."
    ),
    "abend": (
        "Kurzer Ausblick auf morgen: Termine (mit wann ich los muss, falls ein Ort dabei ist), Wetter, "
        "und ob ich an etwas denken muss. Höchstens 5 Sätze."
    ),
}


@dataclass
class Person:
    nutzer: Nutzer
    assistent: Assistent
    ntfy: Ntfy | None
    google_verbunden: bool
    autopilot: Autopilot | None = None


@dataclass
class Dienste:
    s: Settings
    personen: dict[str, Person]
    whatsapp: WhatsApp | None
    einkauf: Einkauf
    planer: Planer | None = None
    stimme: Stimme | None = None
    webpush: WebPush | None = None
    lern_client: anthropic.AsyncAnthropic | None = None
    kennenlernen: Speicherstand | None = None
    telefon: Telefon | None = None
    kosten: Kosten | None = None
    _plan_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    hintergrund: set = field(default_factory=set)
    gesehen: deque = field(default_factory=lambda: deque(maxlen=500))

    @property
    def haupt(self) -> Person:
        return next(iter(self.personen.values()))

    def fuer_token(self, token: str) -> Person | None:
        if not token:
            return None
        treffer = None
        for p in self.personen.values():  # alle vergleichen, damit die Laufzeit nichts verrät
            if p.nutzer.token and hmac.compare_digest(token.encode(), p.nutzer.token.encode()):
                treffer = p
        return treffer

    def fuer_nummer(self, nummer: str) -> Person | None:
        z = nur_ziffern(nummer)
        return next((p for p in self.personen.values() if z and nur_ziffern(p.nutzer.whatsapp_nummer) == z), None)

    async def plaene_ausfuehren(self) -> int:
        """Fällige Erinnerungen und Nachkäufe erledigen (läuft bei jedem Wachhalte-Ping)."""
        if not self.planer:
            return 0
        async with self._plan_lock:
            faellig = await self.planer.faellige_entnehmen()
            for p in faellig:
                person = self.personen.get(p.get("person", "")) or self.haupt
                try:
                    if p["typ"] == "auftrag":
                        self.im_hintergrund(self.auftrag_ausfuehren(person, p))
                    elif p["typ"] == "anruf":
                        await self.anrufen(person.nutzer.id, p["text"])
                    elif p["typ"] == "nachkauf":
                        r = await self.einkauf.hinzufuegen(p.get("liste", ""), [p.get("artikel", p["text"])])
                        if r["hinzugefuegt"]:
                            laden = r["liste"].removeprefix("Einkauf").strip() or "Einkaufs"
                            await self.nachschicken(person, f"🛒 {p.get('artikel')} dürfte bald leer sein – "
                                                            f"steht jetzt auf der {laden}-Liste.")
                    else:
                        await self.nachschicken(person, f"⏰ {p['text']}")
                except Exception:
                    log.exception("Geplanter Eintrag fehlgeschlagen")
            return len(faellig)

    def fuer_telefon(self, nummer: str) -> Person | None:
        z = nur_ziffern(nummer)[-9:]
        return next((p for p in self.personen.values() if len(z) == 9 and nur_ziffern(p.nutzer.telefon)[-9:] == z), None)

    async def anrufen(self, nutzer_id: str, grund: str) -> str:
        """Theo ruft die Person an; geht das nicht, kommt der Anlass als Mitteilung."""
        person = self.personen.get(nutzer_id) or self.haupt
        if not self.telefon:
            await self.nachschicken(person, f"📞 {grund}")
            return "Telefon ist nicht eingerichtet – als Mitteilung geschickt."
        eroeffnung = f"Hey {person.nutzer.name or 'du'}, hier ist {self.s.name}. {grund}".strip()
        ergebnis = await self.telefon.anrufen(person, person.nutzer.telefon, eroeffnung, Gespraech())
        if not ergebnis.startswith("Ich rufe"):
            await self.nachschicken(person, f"📞 {grund}")
        return ergebnis

    async def auftrag_ausfuehren(self, person: Person, plan: dict) -> str:
        """Geplanter Auftrag: Theo erledigt ihn selbstständig, meldet das Ergebnis und plant das nächste Mal."""
        wiederholen = plan.get("wiederholen", "einmalig")
        nur_neues = bool(plan.get("nur_bei_neuigkeiten"))
        auftrag = f"Geplanter Auftrag ({wiederholen}): {plan['text']}"
        if plan.get("letztes"):
            auftrag += f"\n\nDein Ergebnis beim letzten Mal: {plan['letztes']}"
        if nur_neues:
            auftrag += "\n\nMelde dich nur, wenn es etwas Neues oder Relevantes gibt – sonst antworte nur NICHTS."
        text = ""
        try:
            text, benutzt = await person.assistent.selbststaendig(auftrag, kanal="Geplanter Auftrag", zusatz=AUFTRAG)
            text = text.strip()
            if text and not text.upper().startswith("NICHTS"):
                await self.nachschicken(person, f"🤖 {text}")
                if person.autopilot:
                    await person.autopilot.logbuch_schreiben(f"✓ Auftrag „{plan['text'][:80]}“: {text[:300]}", benutzt)
        except Exception:
            log.exception("Geplanter Auftrag fehlgeschlagen")
        finally:
            tz = ZoneInfo(self.s.zeitzone)
            naechstes = naechster_termin(datetime.fromisoformat(plan["wann"]), wiederholen, datetime.now(tz))
            if naechstes and self.planer:
                await self.planer.neu("auftrag", naechstes, plan["text"], plan.get("person", person.nutzer.id),
                                      wiederholen=wiederholen, nur_bei_neuigkeiten=nur_neues,
                                      letztes=(text or plan.get("letztes", ""))[:500])
        return text

    async def autopilot_takt(self, sofort: bool = False) -> None:
        for p in self.personen.values():
            if p.autopilot:
                try:
                    await p.autopilot.takt(sofort=sofort)
                except Exception:
                    log.exception("Autopilot (%s)", p.nutzer.id)

    async def selbst_kennenlernen(self) -> None:
        """Einmalig pro Person und ohne Zutun: Mail-Stil und wichtige Menschen aus den gesendeten Mails lernen."""
        if not (self.kennenlernen and self.s.lernen and self.lern_client):
            return
        erledigt = await self.kennenlernen.lesen()
        for p in self.personen.values():
            w = p.assistent.werkzeuge
            gmail = next((x for x in w.postfaecher.values() if isinstance(x, GmailPostfach)), None)
            if not gmail or not w.gedaechtnis or erledigt.get(p.nutzer.id):
                continue
            erledigt[p.nutzer.id] = datetime.now().isoformat(timespec="minutes")
            await self.kennenlernen.schreiben()
            try:
                neu = await mailstil_lernen(self.lern_client, self.s.lern_modell, gmail, w.gedaechtnis, p.nutzer.name)
                log.info("Kennengelernt (%s): %d Einträge aus gesendeten Mails", p.nutzer.id, len(neu))
            except Exception:
                log.exception("Kennenlernen fehlgeschlagen")

    async def vorwaermen(self) -> None:
        """Hält Listen, Gedächtnis und Google-Anmeldung warm, damit die erste Frage sofort geht."""
        aufgaben = [self.einkauf.vorwaermen(), self.plaene_ausfuehren(), self.selbst_kennenlernen()]
        for p in self.personen.values():
            w = p.assistent.werkzeuge
            if w.gedaechtnis:
                aufgaben.append(w.gedaechtnis.alle())
            if w.kalender:
                aufgaben.append(w.kalender.g._access_token())
        await asyncio.gather(*aufgaben, return_exceptions=True)

    def im_hintergrund(self, coro) -> asyncio.Task:
        task = asyncio.create_task(coro)
        self.hintergrund.add(task)
        task.add_done_callback(self.hintergrund.discard)
        return task

    async def nachschicken(self, person: Person, text: str) -> bool:
        """Aufs Handy der Person: Theo-App-Mitteilung, sonst ntfy, sonst WhatsApp."""
        if self.webpush:
            try:
                url = f"{self.s.adresse.rstrip('/')}/app?key={quote(person.nutzer.token, safe='')}" if self.s.adresse else ""
                if await self.webpush.senden(person.nutzer.id, self.s.name, text, url):
                    return True
            except Exception:
                log.exception("Web Push fehlgeschlagen")
        if person.ntfy and await person.ntfy.senden(text):
            return True
        if self.whatsapp and person.nutzer.whatsapp_nummer:
            return await self.whatsapp.senden(text, person.nutzer.whatsapp_nummer)
        return False


def baue_dienste(s: Settings, http: httpx.AsyncClient, client: anthropic.AsyncAnthropic | None = None) -> Dienste:
    client = client or anthropic.AsyncAnthropic(api_key=s.anthropic_api_key or None, timeout=90, max_retries=2)
    unterwegs_basis = dict(stadt=s.stadt, zeitzone=s.zeitzone, oepnv_api=s.oepnv_api)
    whatsapp = WhatsApp(s, http) if s.whatsapp_aktiv else None
    alle = s.nutzer()

    # Gemeinsame Einkaufslisten: im Google Tasks des Hauptnutzers, sonst in einer Datei.
    haupt_aufgaben = None
    if s.google_app and alle[0].google_refresh_token:
        haupt_aufgaben = Aufgaben(GoogleClient(s.google_client_id, s.google_client_secret, alle[0].google_refresh_token, http))
    einkauf = Einkauf(GoogleListen(haupt_aufgaben) if haupt_aufgaben else DateiListen(s.daten_ordner))
    # Haushalts-Speicher für Planer und Verbrauch: im versteckten Drive-Ordner des Hauptnutzers, sonst Datei.
    ablage = DriveAblage(haupt_aufgaben.g) if haupt_aufgaben else DateiAblage(s.daten_ordner)
    planer = Planer(Speicherstand(ablage, "planer"), s.zeitzone)
    verbrauch = Verbrauch(Speicherstand(ablage, "verbrauch"))
    webpush = WebPush(Speicherstand(ablage, "push"), http, s.adresse)
    kosten = Kosten(Speicherstand(ablage, "kosten"))
    client = ZaehlenderClient(client, kosten)  # zählt bei jeder Claude-Antwort mit, was sie gekostet hat

    personen: dict[str, Person] = {}
    dienste: list[Dienste] = []  # wird unten gefüllt – für Rückrufe aus den Werkzeugen
    for n in alle:
        kalender = aufgaben = kontakte = None
        postfaecher = []
        google_ok = bool(s.google_app and n.google_refresh_token)
        if google_ok:
            google = GoogleClient(s.google_client_id, s.google_client_secret, n.google_refresh_token, http)
            kalender, kontakte = Kalender(google, s.zeitzone), Kontakte(google)
            aufgaben = haupt_aufgaben if n.hauptnutzer and haupt_aufgaben else Aufgaben(google)
            if s.gmail_aktiv:
                postfaecher.append(GmailPostfach(google))
        if n.imap:
            postfaecher.append(ImapPostfach(n.imap))
        ordner = s.daten_ordner if n.hauptnutzer else f"{s.daten_ordner}/{n.id}"
        gedaechtnis = GoogleGedaechtnis(aufgaben, f"{s.name} – Gedächtnis") if aufgaben else DateiGedaechtnis(ordner)
        ntfy = Ntfy(s.ntfy_server, n.ntfy_topic, s.name, http) if n.ntfy_topic else None

        async def aufs_handy(text: str, _ntfy=ntfy, _nummer=n.whatsapp_nummer, _id=n.id) -> bool:
            try:
                if await webpush.senden(_id, s.name, text):
                    return True
            except Exception:
                log.exception("Web Push fehlgeschlagen")
            if _ntfy and await _ntfy.senden(text):
                return True
            return bool(whatsapp and _nummer and await whatsapp.senden(text, _nummer))

        werkzeuge = Werkzeuge(
            kalender=kalender,
            postfaecher=postfaecher,
            aufgaben=aufgaben,
            kontakte=kontakte,
            gedaechtnis=gedaechtnis,
            unterwegs=Unterwegs(http, zuhause=n.zuhause, **unterwegs_basis),
            push_spaeter=(lambda text, um, _ntfy=ntfy: _ntfy.senden(f"⏰ {text}", um)) if ntfy else None,
            einkauf=einkauf,
            aufs_handy=aufs_handy,
            puls=Puls(http, n.puls_url, n.puls_passwort) if n.puls_url and n.puls_passwort else None,
            planer=planer,
            verbrauch=verbrauch,
            person=n.id,
            mail_direkt=s.mail_direkt,
            websuche=s.websuche,
            stadt=s.stadt,
            zeitzone=s.zeitzone,
            skills=SkillSpeicher(Speicherstand(ablage, f"skills-{n.id}")),
            anrufen=(lambda grund, _id=n.id: dienste[0].anrufen(_id, grund)) if s.telefon_aktiv and n.telefon else None,
        )
        andere = [x.name for x in alle if x is not n and x.name]
        assistent = Assistent(
            client, werkzeuge, model=s.model, name=s.name, effort=s.effort, schnell=s.schnell,
            zeitzone=s.zeitzone, nutzername=n.name, mitbewohner=andere, gespraech_minuten=s.gespraech_minuten,
            lerner=Lerner(client, s.lern_modell, gedaechtnis, n.name) if s.lernen else None,
        )
        autopilot = None
        if s.autonomie != "aus" and postfaecher:
            autopilot = Autopilot(assistent, Speicherstand(ablage, f"autonom-{n.id}"), aufs_handy, s.zeitzone,
                                  minuten=s.autonom_minuten, abendbericht=s.abendbericht, modus=s.autonomie)
            assistent.logbuch_quelle = autopilot.logbuch
        personen[n.id] = Person(n, assistent, ntfy, google_ok, autopilot)
    stimme = Stimme(http, s.stimme, openai_key=s.openai_key, elevenlabs_key=s.elevenlabs_key, google_key=s.google_tts_key,
                    stimmen={"google": s.google_stimme, "openai": s.openai_stimme, "elevenlabs": s.elevenlabs_stimme,
                             "edge": s.edge_stimme},
                    zaehler=Speicherstand(ablage, "stimme"), google_grenze=s.google_stimme_grenze)
    telefon = None
    if s.telefon_aktiv and s.adresse:
        async def stimme_url(text: str) -> str:
            mp3 = await stimme.sprechen(text) if stimme.aktiv else None
            return f"{s.adresse.rstrip('/')}/audio/{stimme.ablegen(mp3)}.mp3" if mp3 else ""

        telefon = Telefon(http, s.twilio_sid, s.twilio_token, s.twilio_nummer, s.adresse, sprechen=stimme_url)
    d = Dienste(s=s, personen=personen, whatsapp=whatsapp, einkauf=einkauf, planer=planer, stimme=stimme,
                webpush=webpush, lern_client=client, kennenlernen=Speicherstand(ablage, "kennenlernen"), telefon=telefon,
                kosten=kosten)
    dienste.append(d)
    return d


_TERMIN = re.compile(r"\w+ (\d{2})\.(\d{2})\.(\d{4})(?: (\d{2}:\d{2})–(\d{2}:\d{2}))?")


def _termin_app(t: dict) -> dict:
    """„Di 10.11.2026 19:00–20:00“ → Felder für die App."""
    m = _TERMIN.match(t.get("zeit", ""))
    datum = f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else ""
    von, bis = (m.group(4) or "", m.group(5) or "") if m else ("", "")
    return {"id": t.get("id", ""), "datum": datum, "von": von, "bis": bis, "ganztag": not von,
            "titel": t.get("titel", ""), "ort": t.get("ort", ""), "kalender": t.get("kalender", "")}


def _basis(s: Settings, request: Request) -> str:
    if s.adresse:
        return s.adresse.rstrip("/")
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    host = request.headers.get("x-forwarded-host", request.headers.get("host", request.url.netloc))
    return f"{proto}://{host}"


def _sig(s: Settings, text: str) -> str:
    return hmac.new(s.token.encode(), text.encode(), "sha256").hexdigest()[:32]


async def _text_aus(request: Request) -> tuple[str, dict]:
    text = request.query_params.get("text", "")
    daten: dict = {}
    if request.method == "POST" and not text:
        roh = await request.body()
        try:
            geparst = json.loads(roh) if roh else {}
            if isinstance(geparst, dict):
                daten = geparst
                text = str(geparst.get("text", ""))
            elif isinstance(geparst, str):
                text = geparst
        except ValueError:
            text = roh.decode("utf-8", "replace")
    return text.strip(), daten


def create_app(
    settings: Settings | None = None,
    client: anthropic.AsyncAnthropic | None = None,
    http_transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    s = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with httpx.AsyncClient(timeout=25, transport=http_transport) as http:
            app.state.http = http
            app.state.d = baue_dienste(s, http, client)
            d: Dienste = app.state.d
            for p in d.personen.values():
                w = p.assistent.werkzeuge
                log.info(
                    "%s für %s – Google %s, Postfächer %s, Push %s, WhatsApp %s, Puls %s",
                    s.name, p.nutzer.name or p.nutzer.id, "ja" if p.google_verbunden else "nein",
                    ", ".join(w.postfaecher) or "keine", "ja" if p.ntfy else "nein",
                    "ja" if d.whatsapp and p.nutzer.whatsapp_nummer else "nein", "ja" if w.puls else "nein",
                )
            log.info("Modell %s", s.model)

            async def plan_schleife() -> None:
                # Solange der Server wach ist (Wachhalte-Ping), werden Erinnerungen auf ~30 s genau ausgelöst.
                while True:
                    try:
                        await d.plaene_ausfuehren()
                    except Exception:
                        log.exception("Planer")
                    d.im_hintergrund(d.autopilot_takt())  # arbeitet nur alle ASSISTENT_AUTONOM_MINUTEN wirklich
                    await asyncio.sleep(30)

            schleife = asyncio.create_task(plan_schleife())
            yield
            schleife.cancel()

    app = FastAPI(title=s.name, lifespan=lifespan, docs_url=None, redoc_url=None)

    def person(request: Request) -> Person:
        if not s.token:
            raise HTTPException(500, "ASSISTENT_TOKEN ist nicht gesetzt.")
        auth = request.headers.get("authorization", "")
        geliefert = (
            re.sub(r"^\s*bearer\s*", "", auth, flags=re.I).strip()
            or request.headers.get("x-token", "")
            or request.query_params.get("key", "")
        )
        # Render erzeugt Schlüssel mit „+“, „/“ und „=“. In einer Web-Adresse wird „+“ zum Leerzeichen – zurückdrehen.
        geliefert = geliefert.strip().replace(" ", "+")
        p = request.app.state.d.fuer_token(geliefert)
        if p is None:
            request.state.geliefert = geliefert  # für eine hilfreiche Fehlermeldung an Siri
            raise HTTPException(401, "Falscher Schlüssel.")
        return p

    @app.get("/")
    async def status(request: Request) -> Response:
        # Der Wachhalte-Ping (cron-job.org) wärmt gleich alles vor.
        request.app.state.d.im_hintergrund(request.app.state.d.vorwaermen())
        if "text/html" in request.headers.get("accept", ""):
            return HTMLResponse(seiten.start(assistent=s.name))  # im Browser: Schlüssel eingeben
        return PlainTextResponse(f"{s.name} läuft.")

    # ------------------------------------------------------------------ Siri / Garmin

    @app.api_route("/frage", methods=["GET", "POST"])
    async def frage(request: Request) -> Response:
        """Standard: Text rein, Sprechtext raus.

        Mit ?format=json (Kurzbefehl mit Stimme) kommt zurück:
        {"antwort", "audio" (MP3-Link oder ""), "weiter" ("ja"/"nein"),
         "nachricht_an", "nachricht_text", "nachricht_app"}
        """
        p = person(request)
        d: Dienste = request.app.state.d
        text, daten = await _text_aus(request)
        kanal = str(daten.get("kanal") or request.query_params.get("kanal", "Siri"))
        standort = _standort(daten.get("standort", request.query_params.get("standort", "")))
        als_json = request.query_params.get("format") == "json" or daten.get("format") == "json"
        # format=mp3: Antwort kommt direkt als Sprachdatei – der Kurzbefehl spielt sie nur noch ab („Ton abspielen“).
        als_mp3 = request.query_params.get("format") == "mp3"
        # stimme=geraet: das iPhone spricht selbst (Kurzbefehl „Text sprechen“) – dann keine Audiodatei erzeugen
        geraetestimme = (request.query_params.get("stimme") or daten.get("stimme")) == "geraet"

        vorab_stimme: dict[str, asyncio.Task] = {}

        def vorab(t: str) -> None:
            if (als_json or als_mp3) and not geraetestimme and d.stimme and d.stimme.aktiv and t not in vorab_stimme:
                vorab_stimme[t] = d.im_hintergrund(d.stimme.sprechen(t))

        async def antworten(antwort: str, aktion: dict | None = None, weiter: bool = False) -> Response:
            if als_mp3:
                return await _als_mp3(request, antwort, vorab_stimme.get(antwort))
            if not als_json:
                return PlainTextResponse(antwort)
            audio = ""
            if d.stimme and d.stimme.aktiv and not geraetestimme:
                mp3 = await (vorab_stimme.get(antwort) or d.stimme.sprechen(antwort))
                if mp3:
                    audio = f"{_basis(s, request)}/audio/{d.stimme.ablegen(mp3)}.mp3"
            aktion = aktion or {}
            daten_aus = {
                "antwort": antwort,
                "audio": audio,
                "weiter": "ja" if weiter else "",
                "nachricht_an": aktion.get("nachricht_an", ""),
                "nachricht_text": aktion.get("nachricht_text", ""),
                "nachricht_app": aktion.get("nachricht_app", ""),
            }
            # Leere Felder ganz weglassen: Im Kurzbefehl prüft man dann einfach „hat einen beliebigen Wert“.
            return JSONResponse({k: v for k, v in daten_aus.items() if v})

        if not text:
            return await antworten("Okay." if als_json else "Ja? Ich hab dich nicht verstanden.")
        if (als_json or als_mp3) and _ist_abschied(text):
            p.assistent.gespraech.zuletzt = 0  # nächstes Mal frisch anfangen
            return await antworten("Gerne!")

        # Siri wartet nur kurz; die Theo-App darf länger warten (?warten=90).
        budget = s.siri_budget_s
        try:
            budget = max(budget, min(float(request.query_params.get("warten") or 0), 120))
        except ValueError:
            pass
        task = d.im_hintergrund(p.assistent.frage_geraet(text, kanal, standort, kann_senden=als_json, vorab=vorab))
        try:
            antwort, aktion = await asyncio.wait_for(asyncio.shield(task), timeout=budget)
        except asyncio.TimeoutError:
            async def spaeter() -> None:
                if not await d.nachschicken(p, (await task)[0]):
                    log.warning("Konnte verspätete Antwort nirgends hinschicken.")

            d.im_hintergrund(spaeter())
            if p.ntfy or (d.whatsapp and p.nutzer.whatsapp_nummer):
                return await antworten("Moment, das dauert etwas länger. Ich schick dir die Antwort gleich aufs Handy.")
            return await antworten("Das dauert etwas länger. Frag mich gleich nochmal mit: und?")
        weiter = antwort.rstrip().endswith("?") or s.gespraechsmodus
        return await antworten(antwort, aktion, weiter=weiter and not aktion)

    # ------------------------------------------------------------------ Theo-App: Symbol, Manifest, Push

    statisch = Path(__file__).parent / "statisch"

    @app.get("/icon-192.png")
    async def icon192() -> FileResponse:
        return FileResponse(statisch / "icon-192.png", media_type="image/png")

    @app.get("/icon-512.png")
    async def icon512() -> FileResponse:
        return FileResponse(statisch / "icon-512.png", media_type="image/png")

    @app.get("/apple-touch-icon.png")
    async def apple_icon() -> FileResponse:
        return FileResponse(statisch / "apple-touch-icon.png", media_type="image/png")

    @app.get("/app.css")
    async def app_css() -> FileResponse:
        return FileResponse(statisch / "app.css", media_type="text/css", headers={"Cache-Control": "public, max-age=31536000, immutable"})

    @app.get("/app.js")
    async def app_js() -> FileResponse:
        return FileResponse(statisch / "app.js", media_type="application/javascript",
                            headers={"Cache-Control": "public, max-age=31536000, immutable"})

    @app.get("/manifest.webmanifest")
    async def manifest(request: Request) -> JSONResponse:
        p = person(request)
        return JSONResponse({
            "name": s.name, "short_name": s.name, "start_url": f"/app?key={quote(p.nutzer.token, safe='')}", "scope": "/",
            "display": "standalone", "background_color": "#f2f2f7", "theme_color": "#f2f2f7", "lang": "de",
            "icons": [{"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
                      {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"}],
        }, media_type="application/manifest+json")

    @app.get("/sw.js")
    async def service_worker() -> Response:
        return Response(seiten.SERVICE_WORKER, media_type="application/javascript",
                        headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})

    @app.get("/api/push/schluessel")
    async def push_schluessel(request: Request) -> dict:
        person(request)
        return {"schluessel": await request.app.state.d.webpush.oeffentlicher_schluessel()}

    @app.post("/api/push/abo")
    async def push_abo(request: Request) -> dict:
        p = person(request)
        try:
            await request.app.state.d.webpush.abonnieren(p.nutzer.id, await request.json())
        except ValueError as e:
            raise HTTPException(400, str(e))
        return {"ok": True}

    @app.post("/api/push/test")
    async def push_test(request: Request) -> dict:
        p = person(request)
        ok = await request.app.state.d.nachschicken(p, f"Hey {p.nutzer.name or ''}! Ab jetzt melde ich mich hier. 👋".replace("Hey !", "Hey!"))
        return {"ok": ok}

    # ------------------------------------------------------------------ Schreibstil aus WhatsApp-Export

    @app.post("/api/stil")
    async def api_stil(request: Request) -> dict:
        p = person(request)
        d: Dienste = request.app.state.d
        kontakt = request.query_params.get("kontakt", "").strip()
        if not kontakt:
            raise HTTPException(400, "Mit wem ist der Chat? Bitte den Kontaktnamen eintragen.")
        roh = await request.body()
        if len(roh) > 20_000_000:
            raise HTTPException(400, "Die Datei ist zu groß – bitte „Ohne Medien“ exportieren.")
        try:
            ergebnis = await stil_lernen(d.lern_client, s.lern_modell, roh, kontakt,
                                         request.query_params.get("ich", "") or p.nutzer.name)
        except ValueError as e:
            raise HTTPException(400, str(e))
        ged = p.assistent.werkzeuge.gedaechtnis
        if ged:
            alt = f"Person: Schreibstil mit {kontakt}:".casefold()
            for e in await ged.alle():
                if e["text"].casefold().startswith(alt):
                    await ged.vergessen(e["id"])
            await ged.merken(ergebnis["eintrag"])
        p.assistent.gespraech.zuletzt = 0  # nächstes Gespräch kennt den Stil schon
        return {k: v for k, v in ergebnis.items() if k != "eintrag"}

    @app.get("/stimme/probe")
    async def stimme_probe(request: Request) -> Response:
        """Zum Probehören auf der Übersichtsseite."""
        person(request)
        d: Dienste = request.app.state.d
        q = request.query_params
        text = q.get("text") or (f"Hey, ich bin {s.name}. Klar, mach ich – Tomaten stehen auf der Rewe-Liste, "
                                 "und um sieben hast du Essen mit Jenny. Sonst noch was?")
        mp3 = await d.stimme.einzeln(q.get("anbieter", ""), text[:300], q.get("stimme", ""), timeout=15)
        if not mp3:
            raise HTTPException(502, "Diese Stimme geht gerade nicht (Schlüssel oder Name prüfen).")
        return Response(mp3, media_type="audio/mpeg")

    @app.get("/pruefen", response_class=HTMLResponse)
    async def pruefen(request: Request) -> HTMLResponse:
        """Selbsttest: zeigt genau, woran die Verbindung zu Claude hängt (ohne den Schlüssel preiszugeben)."""
        p = person(request)
        if not p.nutzer.hauptnutzer:
            raise HTTPException(403, "Nur für den Hauptnutzer.")
        d: Dienste = request.app.state.d
        key = s.anthropic_api_key
        roh = os.environ.get("ANTHROPIC_API_KEY", "")
        zeilen = [f"{s.name} – Selbsttest", ""]
        if not key:
            zeilen.append("✗ ANTHROPIC_API_KEY fehlt bei Render (Environment).")
        else:
            # So zeigt ihn auch die Console – zum Vergleichen, welcher Schlüssel wirklich eingetragen ist.
            zeilen.append(f"• Schlüssel: {key[:14]}...{key[-2:]} ({len(key)} Zeichen)")
            if not key.startswith("sk-ant-"):
                zeilen.append("  ✗ Ein Claude-Schlüssel beginnt mit „sk-ant-“. Falscher Schlüssel eingetragen?")
            if roh and roh.strip() != key:
                zeilen.append("  ✓ Mitkopierte Leer-/Sonderzeichen wurden automatisch entfernt.")
        zeilen.append(f"• Modell: {s.model}")
        zeilen.append(f"• Google: {'verbunden' if p.google_verbunden else 'nicht verbunden'}")
        if d.kosten:
            k = await d.kosten.monat()
            zeilen.append(f"• Claude-Kosten {k['monat']}: ca. {k['usd']:.2f} $ ({k['anfragen']} Anfragen, geschätzt)")
        if p.assistent.protokoll:
            zeilen.append("• Zuletzt bei Theo angekommen (Siri, App, Telefon):")
            zeilen += [f"    {z.splitlines()[0][:200]}" for z in p.assistent.protokoll[-8:]]
        if d.webpush:
            try:
                angemeldet = await d.webpush.hat_abo(p.nutzer.id)
            except Exception:  # noqa: BLE001
                angemeldet = False
            zeilen.append("• Mitteilungen: " + ("iPhone angemeldet" if angemeldet else
                                               "kein Gerät angemeldet → Theo-App öffnen, „Mitteilungen erlauben“"))
            if angemeldet:
                try:
                    zugestellt = await d.webpush.senden(p.nutzer.id, s.name, "Test vom Selbsttest ✓", "")
                except Exception as fehler:  # noqa: BLE001
                    zugestellt, d.webpush.letzter_fehler = False, f"{type(fehler).__name__}: {fehler}"
                zeilen.append("  ✓ Test-Mitteilung verschickt" if zugestellt else
                              f"  ✗ Test-Mitteilung abgelehnt: {d.webpush.letzter_fehler}")
        start = time.monotonic()
        try:
            await d.lern_client.messages.create(
                model=s.model, max_tokens=5, messages=[{"role": "user", "content": "Sag nur: ok"}])
            zeilen.append(f"✓ Claude antwortet ({time.monotonic() - start:.1f} s). Alles bereit!")
        except anthropic.APIStatusError as e:
            tipps = {
                401: "Schlüssel ungültig → in console.anthropic.com neuen Schlüssel erstellen und bei Render eintragen.",
                400: "Oft: kein Guthaben → console.anthropic.com → Billing → Credits kaufen (5 $ reichen lange).",
                403: "Schlüssel darf das nicht → in der Console prüfen, ob er aktiv ist.",
                404: "Modell unbekannt → ASSISTENT_MODELL bei Render löschen oder korrigieren.",
                429: "Limit erreicht oder kein Guthaben → console.anthropic.com → Billing / Limits.",
            }
            zeilen.append(f"✗ Claude sagt Fehler {e.status_code}: {getattr(e, 'message', str(e))[:300]}")
            zeilen.append("  → " + tipps.get(e.status_code, "Gleich nochmal probieren."))
            if e.status_code == 401 and key:
                zeilen.append("")
                zeilen.append(f"Gegenprobe (SDK {anthropic.__version__}):")
                async with httpx.AsyncClient(timeout=15) as roh_http:
                    for art, kopf in (("Authorization: Bearer", {"authorization": f"Bearer {key}"}),
                                      ("x-api-key", {"x-api-key": key})):
                        try:
                            r = await roh_http.get("https://api.anthropic.com/v1/models", headers={
                                **kopf, "anthropic-version": "2023-06-01"})
                            zeilen.append(f"  {art}: {r.status_code} {r.text[:160]}")
                        except Exception as fehler:  # noqa: BLE001
                            zeilen.append(f"  {art}: {type(fehler).__name__}")
        except anthropic.APIConnectionError as e:
            ursache = e.__cause__ or e
            zeilen.append(f"✗ Keine Verbindung: {type(ursache).__name__}: {str(ursache)[:300]}")
            zeilen.append("  → Meist ein kaputter Schlüssel (falsch kopiert). Neu kopieren und bei Render ersetzen.")
        except Exception as e:  # noqa: BLE001
            zeilen.append(f"✗ {type(e).__name__}: {str(e)[:300]}")
        from html import escape as _esc
        k = quote(p.nutzer.token, safe="")
        return HTMLResponse(
            '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<body style="font-family:-apple-system,sans-serif;padding:16px">'
            f'<pre style="white-space:pre-wrap;font-size:14px">{_esc(chr(10).join(zeilen))}</pre>'
            f'<p><a href="/app?key={k}" style="display:block;text-align:center;background:#2f6b4f;color:#fff;'
            'padding:16px;border-radius:12px;text-decoration:none;font-size:18px;font-weight:600">Theo-App öffnen</a></p>'
            f'<p><a href="/einrichten?key={k}" style="display:block;text-align:center;padding:12px;color:#2f6b4f">'
            'Einrichtungsseite</a></p></body>')

    @app.get("/datenschutz", response_class=HTMLResponse)
    async def datenschutz() -> str:
        """Für Googles Anmeldeseite (App „In Produktion“) nötig."""
        return seiten._seite(s.name, f"""<h1>Datenschutz</h1><div class="karte">
<p>{s.name} ist ein privater Assistent für einen kleinen Haushalt und wird nicht öffentlich angeboten.</p>
<p>Mit deiner Zustimmung liest und schreibt {s.name} deinen Google-Kalender, deine Aufgaben, Kontakte und Mails
sowie eigene Einstellungen in einem versteckten Drive-Ordner – nur, um deine Anfragen zu erledigen.</p>
<p>Die Daten werden nicht verkauft, nicht für Werbung genutzt und nicht an Dritte weitergegeben, außer an die
KI (Anthropic Claude), die deine Anfrage beantwortet. Du kannst den Zugriff jederzeit unter
myaccount.google.com/permissions widerrufen.</p></div>""")

    @app.get("/audio/{aid}.mp3")
    async def audio(aid: str, request: Request) -> Response:
        d: Dienste = request.app.state.d
        mp3 = d.stimme.holen(aid) if d.stimme else None
        if mp3 is None:
            raise HTTPException(404, "Audio abgelaufen.")
        return Response(mp3, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})

    # ------------------------------------------------------------------ feste Aufträge

    @app.api_route("/auftrag", methods=["GET", "POST"], response_class=PlainTextResponse)
    async def auftrag(request: Request) -> PlainTextResponse:
        """Beispiel für jeden Morgen um 7 (cron-job.org): GET /auftrag?key=…&text=briefing"""
        p = person(request)
        d: Dienste = request.app.state.d
        text, _ = await _text_aus(request)
        text = VORLAGEN.get(text.lower(), text).strip()
        if not text:
            raise HTTPException(400, "text fehlt")
        if not (p.ntfy or (d.whatsapp and p.nutzer.whatsapp_nummer)):
            raise HTTPException(400, "Für Aufträge Push (ntfy) oder WhatsApp einrichten.")

        async def ausfuehren() -> None:
            await d.nachschicken(p, await p.assistent.frage(text, "Automatischer Auftrag (Antwort kommt als Push)"))

        d.im_hintergrund(ausfuehren())
        return PlainTextResponse("Angenommen.", status_code=202)

    # ------------------------------------------------------------------ Autopilot & Telefon

    @app.post("/api/autopilot/jetzt")
    async def autopilot_jetzt(request: Request) -> dict:
        """Rundgang sofort (zum Ausprobieren) – sonst läuft er von selbst alle paar Minuten."""
        p = person(request)
        if not p.autopilot:
            raise HTTPException(400, "Der Autopilot braucht ein verbundenes Postfach (Google).")
        eintrag = await p.autopilot.takt(sofort=True)
        return {"eintrag": eintrag or "Nichts Neues – alles im Griff."}

    @app.get("/api/kosten")
    async def api_kosten(request: Request) -> dict:
        person(request)
        d: Dienste = request.app.state.d
        return await d.kosten.monat(request.query_params.get("monat", "")) if d.kosten else {}

    @app.get("/api/logbuch")
    async def api_logbuch(request: Request) -> list:
        p = person(request)
        return await p.autopilot.logbuch(int(request.query_params.get("tage", "3"))) if p.autopilot else []

    @app.post("/api/abendbericht")
    async def api_abendbericht(request: Request) -> dict:
        p = person(request)
        if not p.autopilot:
            raise HTTPException(400, "Der Autopilot braucht ein verbundenes Postfach (Google).")
        text = await p.autopilot.bericht()
        await request.app.state.d.nachschicken(p, text)
        return {"bericht": text}

    @app.post("/api/hoeren")
    async def hoeren(request: Request) -> dict:
        """Sprache → Text für den Gesprächsmodus der App, falls das iPhone dort nicht selbst diktieren lässt.

        Google Speech-to-Text mit demselben Schlüssel wie die Stimme (GOOGLE_TTS_KEY); 60 Minuten im Monat gratis.
        Die App schickt 16-kHz-WAV (LINEAR16) als Base64.
        """
        person(request)
        if not s.google_tts_key:
            raise HTTPException(400, "Für Sprache braucht Theo GOOGLE_TTS_KEY (Speech-to-Text).")
        daten = await request.json()
        audio = str(daten.get("audio", ""))
        if not audio or len(audio) > 3_000_000:
            raise HTTPException(400, "Kein oder zu langes Audio.")
        r = await request.app.state.http.post(
            "https://speech.googleapis.com/v1/speech:recognize", params={"key": s.google_tts_key}, timeout=20,
            json={"config": {"encoding": "LINEAR16", "sampleRateHertz": int(daten.get("rate") or 16000),
                             "languageCode": "de-DE", "enableAutomaticPunctuation": True, "model": "latest_short"},
                  "audio": {"content": audio}})
        if r.status_code >= 400:
            log.warning("Speech-to-Text: %s %s", r.status_code, r.text[:300])
            raise HTTPException(502, "Spracherkennung ging nicht. In Google Cloud „Cloud Speech-to-Text API“ aktivieren "
                                     "und beim API-Schlüssel freigeben.")
        teile = [a["alternatives"][0].get("transcript", "") for a in r.json().get("results", []) if a.get("alternatives")]
        return {"text": " ".join(x.strip() for x in teile if x.strip())}

    def _twiml(xml: str) -> Response:
        return Response(xml, media_type="application/xml")

    async def _twilio(request: Request) -> dict[str, str]:
        d: Dienste = request.app.state.d
        if not d.telefon:
            raise HTTPException(404, "Telefon ist nicht eingerichtet.")
        params = {k: str(v) for k, v in (await request.form()).items()}
        url = s.adresse.rstrip("/") + request.url.path + (f"?{request.url.query}" if request.url.query else "")
        if not twilio_echt(s.twilio_token, url, params, request.headers.get("x-twilio-signature", "")):
            log.warning("Telefon: ungültige Twilio-Signatur für %s", request.url.path)
            raise HTTPException(403, "Signatur falsch.")
        return params

    @app.post("/telefon/start")
    async def telefon_start(request: Request) -> Response:
        params = await _twilio(request)
        d: Dienste = request.app.state.d
        tel = d.telefon
        aid = request.query_params.get("anruf", "")
        anruf = tel.anrufe.get(aid)
        if anruf is None:  # du rufst Theo an
            p = d.fuer_telefon(params.get("From", ""))
            if p is None:
                log.info("Telefon: fremder Anrufer abgewiesen")
                return _twiml(tel.ablehnen())
            from .telefon import Anruf
            aid = secrets.token_urlsafe(12)
            anruf = Anruf(person=p, gespraech=Gespraech(), eroeffnung=f"Hey {p.nutzer.name or ''}, was gibt's?".replace("Hey ,", "Hey,"))
            tel.anrufe[aid] = anruf
        elif params.get("AnsweredBy", "").startswith("machine"):
            return _twiml(await tel.sagen_und_auflegen(f"{anruf.eroeffnung} Ruf mich zurück, wenn du kannst."))
        anruf.zusatz = TELEFON + f"\n\nDas Gespräch begann mit deinem Satz: „{anruf.eroeffnung}“"
        if s.telefon_echtzeit:
            return _twiml(tel.echtzeit(aid, anruf.eroeffnung, s.telefon_stimme, s.telefon_stimme_anbieter,
                                       s.telefon_erkennung, s.telefon_erkennung_modell))
        return _twiml(await tel.sagen_und_zuhoeren(aid, anruf.eroeffnung))

    @app.post("/telefon/ende")
    async def telefon_ende(request: Request) -> Response:
        await _twilio(request)
        tel: Telefon = request.app.state.d.telefon
        tel.anrufe.pop(request.query_params.get("anruf", ""), None)
        return _twiml(tel.auflegen())

    @app.websocket("/telefon/relay")
    async def telefon_relay(ws: WebSocket) -> None:
        """Echtzeit-Gespräch: Twilio schickt erkannten Text, Theo antwortet Wort für Wort; Unterbrechung bricht ab."""
        d: Dienste = ws.app.state.d
        tel = d.telefon
        aid = ws.query_params.get("anruf", "")
        anruf = tel.anrufe.get(aid) if tel else None
        if anruf is None:  # nur Anrufe, die Twilio gerade über /telefon/start (signiert) angemeldet hat
            await ws.close(code=1008)
            return
        await ws.accept()
        laufend: asyncio.Task | None = None

        async def senden(stueck: str) -> None:
            if stueck:
                await ws.send_json({"type": "text", "token": stueck, "last": False})

        async def runde(gesagt: str) -> None:
            await anruf.person.assistent.live(gesagt, anruf.gespraech, anruf.zusatz, senden)
            await ws.send_json({"type": "text", "token": "", "last": True})

        async def verabschieden() -> None:
            await ws.send_json({"type": "text", "token": "Alles klar, bis später!", "last": True})
            await asyncio.sleep(2.5)
            await ws.send_json({"type": "end"})

        try:
            while True:
                nachricht = await ws.receive_json()
                art = nachricht.get("type")
                if art == "prompt":
                    gesagt = str(nachricht.get("voicePrompt", "")).strip()
                    if not gesagt:
                        continue
                    if laufend and not laufend.done():
                        laufend.cancel()
                    if _ist_telefon_abschied(gesagt) or _ist_abschied(gesagt):
                        laufend = asyncio.create_task(verabschieden())
                    else:
                        laufend = asyncio.create_task(runde(gesagt))
                elif art == "interrupt":
                    if laufend and not laufend.done():
                        laufend.cancel()
                    _gekuerzt(anruf.gespraech, str(nachricht.get("utteranceUntilInterrupt", "")))
                elif art == "error":
                    log.warning("Telefon (Echtzeit): %s", nachricht.get("description"))
        except WebSocketDisconnect:
            pass
        finally:
            if laufend and not laufend.done():
                laufend.cancel()
            tel.anrufe.pop(aid, None)

    async def _antwort_abwarten(tel: Telefon, aid: str, anruf, sekunden: float) -> Response:
        try:
            text, _ = await asyncio.wait_for(asyncio.shield(anruf.laufend), sekunden)
        except asyncio.TimeoutError:
            return _twiml(await tel.warten(aid))
        except Exception:
            log.exception("Telefon: Antwort fehlgeschlagen")
            anruf.laufend = None
            return _twiml(await tel.sagen_und_zuhoeren(aid, "Da hat bei mir was gehakt. Sag's bitte nochmal?"))
        anruf.laufend = None
        return _twiml(await tel.sagen_und_zuhoeren(aid, text))

    @app.post("/telefon/weiter")
    async def telefon_weiter(request: Request) -> Response:
        params = await _twilio(request)
        tel: Telefon = request.app.state.d.telefon
        aid = request.query_params.get("anruf", "")
        anruf = tel.anrufe.get(aid)
        if anruf is None:
            return _twiml(await tel.sagen_und_auflegen("Die Verbindung ist abgelaufen. Ruf einfach nochmal an."))
        gesagt = params.get("SpeechResult", "").strip()
        if not gesagt:
            anruf.leer += 1
            if anruf.leer >= 2:
                return _twiml(await tel.sagen_und_auflegen("Okay, ich bin da, wenn du mich brauchst. Bis dann!"))
            return _twiml(await tel.sagen_und_zuhoeren(aid, "Bist du noch dran?"))
        anruf.leer = 0
        if _ist_abschied(gesagt) or _ist_telefon_abschied(gesagt):
            tel.anrufe.pop(aid, None)
            return _twiml(await tel.sagen_und_auflegen("Alles klar, bis später!"))
        anruf.laufend = asyncio.create_task(anruf.person.assistent.frage_geraet(
            gesagt, "Telefon", gespraech=anruf.gespraech, system_zusatz=anruf.zusatz))
        return await _antwort_abwarten(tel, aid, anruf, 9)

    @app.post("/telefon/fertig")
    async def telefon_fertig(request: Request) -> Response:
        await _twilio(request)
        tel: Telefon = request.app.state.d.telefon
        aid = request.query_params.get("anruf", "")
        anruf = tel.anrufe.get(aid)
        if anruf is None or anruf.laufend is None:
            return _twiml(await tel.sagen_und_zuhoeren(aid, "Was kann ich noch für dich tun?") if anruf else
                          await tel.sagen_und_auflegen("Bis später!"))
        return await _antwort_abwarten(tel, aid, anruf, 10)

    # ------------------------------------------------------------------ Seiten

    @app.get("/kurzbefehl.shortcut")
    async def kurzbefehl_datei(request: Request) -> Response:
        """Fertiger Siri-Kurzbefehl mit eingebauter persönlicher Adresse (muss am Mac noch signiert werden)."""
        from .kurzbefehl import erzeugen, erzeugen_siri
        p = person(request)
        k = quote(p.nutzer.token, safe="")
        if request.query_params.get("version") == "1":  # Theos eigene Stimme (Siri spricht aber mit)
            datei = erzeugen(f"{_basis(s, request)}/frage?format=mp3&key={k}")
        else:  # Standard: Siri spricht Theos Antworten – eine Stimme, kein Durcheinander
            datei = erzeugen_siri(f"{_basis(s, request)}/frage?format=json&stimme=geraet&key={k}")
        return Response(datei, media_type="application/octet-stream",
                        headers={"Content-Disposition": 'attachment; filename="theo-roh.shortcut"'})

    @app.get("/einrichten", response_class=HTMLResponse)
    async def einrichten(request: Request) -> str:
        p = person(request)
        d: Dienste = request.app.state.d
        n = p.nutzer
        return seiten.einrichten(
            assistent=s.name, person=n.name, token=n.token, basis=_basis(s, request), kurzbefehl_link=s.kurzbefehl_link,
            ntfy_topic=n.ntfy_topic, ntfy_server=s.ntfy_server, google_moeglich=s.google_app,
            google_verbunden=p.google_verbunden, whatsapp_nummer_theo=s.wa_anzeige_nummer if d.whatsapp else "",
            whatsapp_eingerichtet=bool(n.whatsapp_nummer), hauptnutzer=d.haupt.nutzer.name, ist_haupt=n.hauptnutzer,
        )

    @app.get("/verwaltung", response_class=HTMLResponse)
    async def verwaltung(request: Request) -> str:
        p = person(request)
        if not p.nutzer.hauptnutzer:
            raise HTTPException(403, "Nur für den Hauptnutzer.")
        d: Dienste = request.app.state.d
        liste = []
        for x in d.personen.values():
            liste.append({
                "name": x.nutzer.name, "token": x.nutzer.token, "haupt": x.nutzer.hauptnutzer,
                "status": [("Google", x.google_verbunden), ("Push", bool(x.ntfy)),
                           ("WhatsApp", bool(d.whatsapp and x.nutzer.whatsapp_nummer)),
                           ("Puls", bool(x.assistent.werkzeuge.puls))],
            })
        hinweise = []
        if not s.google_app:
            hinweise.append("Google: GOOGLE_CLIENT_ID und GOOGLE_CLIENT_SECRET eintragen (siehe Anleitung).")
        if not s.kurzbefehl_link:
            hinweise.append("Siri-Kurzbefehl einmal bauen, per iCloud-Link teilen und als ASSISTENT_KURZBEFEHL_LINK "
                            "eintragen – dann geht die Einrichtung für andere mit einem Tipp.")
        if len(d.personen) == 1:
            hinweise.append("Weitere Personen: ASSISTENT_WEITERE_NUTZER=Jenny eintragen.")
        st = d.stimme
        stimmen = [
            {"anbieter": a, "aktiv": st.hat_zugang(a), "gewaehlt": st.stimmen[a], "haupt": st.haupt == a,
             "variable": {"google": "GOOGLE_STIMME", "openai": "OPENAI_STIMME", "elevenlabs": "ELEVENLABS_STIMME",
                          "edge": "EDGE_STIMME"}[a],
             "auswahl": AUSWAHL[a]}
            for a in ("google", "openai", "elevenlabs", "edge")
        ]
        if not (s.google_tts_key or s.openai_key):
            hinweise.append("Stimme wie bei ChatGPT, gratis: GOOGLE_TTS_KEY eintragen (Anleitung Schritt 2), dann unten probehören.")
        verbrauch = await st.google_verbrauch() if st.hat_zugang("google") else None
        return seiten.verwaltung(assistent=s.name, basis=_basis(s, request), personen=liste, hinweise=hinweise,
                                 stimmen=stimmen, token=p.nutzer.token, stimme_verbrauch=verbrauch)

    @app.get("/app", response_class=HTMLResponse)
    async def app_seite(request: Request) -> str:
        p = person(request)
        return seiten.app(assistent=s.name, basis=_basis(s, request), token=p.nutzer.token, person=p.nutzer.name)

    @app.get("/listen", response_class=HTMLResponse)
    async def listen_seite(request: Request) -> str:
        p = person(request)
        return seiten.listen(assistent=s.name, basis=_basis(s, request), token=p.nutzer.token, person=p.nutzer.name)

    @app.get("/api/heute")
    async def api_heute(request: Request) -> dict:
        """Dein Tag auf einen Blick – ohne KI, nur aus Kalender, Wetter, Puls, Aufgaben, Listen, Planer."""
        p = person(request)
        d: Dienste = request.app.state.d
        w = p.assistent.werkzeuge
        tz = ZoneInfo(s.zeitzone)
        heute = datetime.now(tz).date()

        async def sicher(coro):
            try:
                return await coro
            except Exception as e:
                log.info("Heute: %s", e)
                return None

        async def kalender():
            if not w.kalender:
                return None
            return [_termin_app(t) for t in await w.kalender.termine(heute.isoformat(), (heute + timedelta(days=6)).isoformat())]

        async def wetter():
            if not w.unterwegs or not (s.stadt or p.nutzer.zuhause):
                return None
            return await w.unterwegs.wetter_daten("")

        async def aufgaben():
            if not w.aufgaben:
                return None
            offen = await w.aufgaben.offene()
            for a in offen:
                a["ueberfaellig"] = bool(a.get("faellig") and a["faellig"] < heute.isoformat())
            return [a for a in offen if a.get("faellig", heute.isoformat()) <= heute.isoformat()][:12]

        async def geplant():
            return [{"id": x["id"], "wann": x["wann"], "text": x["text"], "typ": x.get("typ", "")}
                    for x in (await w.planer.offene(p.nutzer.id))[:6]] if w.planer else []

        k, we, pu, au, li, ge = await asyncio.gather(
            sicher(kalender()), sicher(wetter()), sicher(w.puls.kennzahlen()) if w.puls else sicher(asyncio.sleep(0)),
            sicher(aufgaben()), sicher(d.einkauf.uebersicht()), sicher(geplant()),
        )
        termine = None if k is None else [t for t in k if t["datum"] == heute.isoformat()]
        woche = None if k is None else [t for t in k if t["datum"] != heute.isoformat()][:12]
        logbuch = []
        if p.autopilot:
            try:
                logbuch = [{"zeit": e["zeit"], "text": e["text"]} for e in await p.autopilot.logbuch(1)][-8:]
            except Exception as e:
                log.info("Heute: Logbuch %s", e)
        return {"name": p.nutzer.name, "termine": termine, "woche": woche, "wetter": we, "puls": pu, "logbuch": logbuch,
                "aufgaben": au, "listen": li or {}, "geplant": ge or [], "google": p.google_verbunden}

    @app.post("/api/aufgaben")
    async def api_aufgabe_neu(request: Request) -> dict:
        p = person(request)
        w = p.assistent.werkzeuge
        if not w.aufgaben:
            raise HTTPException(400, "Google ist nicht verbunden.")
        daten = await request.json()
        titel = str(daten.get("titel", "")).strip()
        if not titel:
            raise HTTPException(400, "Titel fehlt.")
        faellig = str(daten.get("faellig") or datetime.now(ZoneInfo(s.zeitzone)).date().isoformat())
        return await w.aufgaben.neu(titel, faellig=faellig)

    @app.post("/api/aufgaben/erledigt")
    async def api_aufgabe_erledigt(request: Request) -> dict:
        p = person(request)
        w = p.assistent.werkzeuge
        if not w.aufgaben:
            raise HTTPException(400, "Google ist nicht verbunden.")
        await w.aufgaben.erledigt(str((await request.json())["id"]))
        return {"ok": True}

    @app.post("/api/gedaechtnis")
    async def api_gedaechtnis_neu(request: Request) -> dict:
        p = person(request)
        w = p.assistent.werkzeuge
        daten = await request.json()
        text = str(daten.get("text", "")).strip()
        if not text or not w.gedaechtnis:
            raise HTTPException(400, "Text fehlt.")
        art = str(daten.get("art") or "fakt")
        eid = await w.gedaechtnis.merken(mit_art(art, text))
        p.assistent.gespraech.zuletzt = 0  # nächstes Gespräch kennt es schon
        return {"id": eid, "art": art, "text": text}

    @app.get("/api/gedaechtnis")
    async def api_gedaechtnis(request: Request) -> dict:
        p = person(request)
        w = p.assistent.werkzeuge
        eintraege = []
        for e in (await w.gedaechtnis.alle() if w.gedaechtnis else []):
            art, text = art_von(e["text"])
            eintraege.append({"id": e["id"], "art": art, "text": text})
        verbrauch = await w.verbrauch.alle() if w.verbrauch else []
        return {"eintraege": eintraege, "verbrauch": verbrauch}

    @app.delete("/api/gedaechtnis/{eid}")
    async def api_gedaechtnis_weg(eid: str, request: Request) -> dict:
        p = person(request)
        await p.assistent.werkzeuge.gedaechtnis.vergessen(eid)
        return {"ok": True}

    @app.get("/api/geplant")
    async def api_geplant(request: Request) -> list:
        p = person(request)
        planer = request.app.state.d.planer
        return await planer.offene(p.nutzer.id) if planer else []

    @app.delete("/api/geplant/{pid}")
    async def api_geplant_weg(pid: str, request: Request) -> dict:
        p = person(request)
        planer = request.app.state.d.planer
        eigene = {x["id"] for x in await planer.offene(p.nutzer.id)} if planer else set()
        if pid not in eigene:
            raise HTTPException(404, "Gibt es nicht.")
        await planer.loeschen(pid)
        return {"ok": True}

    @app.get("/api/listen")
    async def api_listen(request: Request) -> dict:
        person(request)
        return await request.app.state.d.einkauf.details()

    @app.post("/api/listen")
    async def api_listen_neu(request: Request) -> dict:
        person(request)
        daten = await request.json()
        artikel = daten.get("artikel") or []
        if isinstance(artikel, str):
            artikel = [artikel]
        return await request.app.state.d.einkauf.hinzufuegen(str(daten.get("laden", "")), [str(a) for a in artikel])

    @app.post("/api/listen/abhaken")
    async def api_listen_abhaken(request: Request) -> dict:
        person(request)
        daten = await request.json()
        await request.app.state.d.einkauf.abhaken_id(str(daten["liste"]), str(daten["id"]))
        return {"ok": True}

    # ------------------------------------------------------------------ Google verbinden

    @app.get("/google/verbinden")
    async def google_verbinden(request: Request):
        p = person(request)
        if not s.google_app:
            return HTMLResponse(seiten.fehler("Google ist noch nicht eingerichtet (GOOGLE_CLIENT_ID/SECRET fehlen)."), 400)
        nonce = secrets.token_urlsafe(12)
        state = f"{p.nutzer.id}.{nonce}.{_sig(s, p.nutzer.id + '.' + nonce)}"
        url = "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
            "client_id": s.google_client_id, "redirect_uri": _basis(s, request) + "/google/fertig",
            "response_type": "code", "scope": " ".join(GOOGLE_SCOPES), "access_type": "offline",
            "prompt": "consent", "state": state,
        })
        return RedirectResponse(url)

    @app.get("/google/fertig", response_class=HTMLResponse)
    async def google_fertig(request: Request):
        d: Dienste = request.app.state.d
        q = request.query_params
        try:
            pid, nonce, sig = q.get("state", "").split(".")
        except ValueError:
            return HTMLResponse(seiten.fehler("Ungültige Anfrage."), 400)
        if not hmac.compare_digest(sig, _sig(s, pid + "." + nonce)) or pid not in d.personen:
            return HTMLResponse(seiten.fehler("Ungültige Anfrage."), 400)
        if "code" not in q:
            return HTMLResponse(seiten.fehler(f"Google hat abgebrochen: {q.get('error', 'unbekannt')}"), 400)
        r = await request.app.state.http.post("https://oauth2.googleapis.com/token", data={
            "code": q["code"], "client_id": s.google_client_id, "client_secret": s.google_client_secret,
            "redirect_uri": _basis(s, request) + "/google/fertig", "grant_type": "authorization_code",
        })
        refresh = r.json().get("refresh_token") if r.status_code == 200 else None
        if not refresh:
            try:
                grund = r.json()
            except ValueError:
                grund = {}
            text = f"Google hat keinen Zugang geliefert ({r.status_code}: {grund.get('error', '?')} – {grund.get('error_description', '')})."
            if grund.get("error") in ("invalid_client", "unauthorized_client"):
                sec, cid = s.google_client_secret, s.google_client_id
                text += (f" Bei Render eingetragen: GOOGLE_CLIENT_ID endet auf …{cid[-30:]}, GOOGLE_CLIENT_SECRET "
                         f"beginnt mit {sec[:7]} und endet auf …{sec[-4:]} ({len(sec)} Zeichen, richtig wären 35). "
                         "Vergleich das mit Google Cloud → Clients → Theo.")
            return HTMLResponse(seiten.fehler(text), 400)
        n = d.personen[pid].nutzer
        variable = "GOOGLE_REFRESH_TOKEN" if n.hauptnutzer else f"{n.id.upper()}_GOOGLE_REFRESH_TOKEN"
        return seiten.google_fertig(assistent=s.name, person=n.name, variable=variable, wert=refresh,
                                    ist_haupt=n.hauptnutzer, hauptnutzer=d.haupt.nutzer.name)

    # ------------------------------------------------------------------ WhatsApp

    @app.get("/whatsapp", response_class=PlainTextResponse)
    async def whatsapp_verifizieren(request: Request) -> str:
        q = request.query_params
        if q.get("hub.mode") == "subscribe" and s.wa_verify_token and hmac.compare_digest(
            q.get("hub.verify_token", "").encode(), s.wa_verify_token.encode()
        ):
            return q.get("hub.challenge", "")
        raise HTTPException(403, "Verify-Token falsch.")

    @app.post("/whatsapp")
    async def whatsapp_eingang(request: Request) -> dict:
        d: Dienste = request.app.state.d
        roh = await request.body()
        if not signatur_ok(s.wa_app_secret, roh, request.headers.get("x-hub-signature-256", "")):
            raise HTTPException(401, "Signatur falsch.")
        if not d.whatsapp:
            return {"ok": True}
        try:
            daten = json.loads(roh)
        except ValueError:
            return {"ok": True}
        for n in nachrichten_aus_webhook(daten):
            if n["id"] in d.gesehen:
                continue  # Meta schickt manchmal doppelt
            d.gesehen.append(n["id"])
            p = d.fuer_nummer(n["von"])
            if p is None:
                log.warning("Nachricht von unbekannter Nummer ignoriert.")
                continue
            d.im_hintergrund(_whatsapp_beantworten(d, p, n))
        # Meta erwartet sofort ein 200, sonst wird die Nachricht erneut zugestellt.
        return {"ok": True}

    @app.exception_handler(StarletteHTTPException)
    async def nicht_gefunden(request: Request, exc: StarletteHTTPException):
        if exc.status_code == 404:
            # Tippfehler in der Adresse verzeihen: „//einrichten“, „/Einrichten“, „/einrichten/SCHLÜSSEL“.
            roh = re.sub(r"/{2,}", "/", request.url.path)
            klein = roh.lower().rstrip("/") or "/"
            pfade = {getattr(r, "path", "") for r in request.app.routes}
            query = request.url.query
            if klein not in pfade:
                teile = roh.strip("/").split("/", 1)
                if len(teile) == 2 and f"/{teile[0].lower()}" in pfade and "key=" not in query:
                    klein = f"/{teile[0].lower()}"
                    query = "key=" + quote(teile[1], safe="") + (f"&{query}" if query else "")
            if klein in pfade and (klein != request.url.path or query != request.url.query):
                return RedirectResponse(klein + (f"?{query}" if query else ""), status_code=307)
            if request.method == "GET" and "text/html" in request.headers.get("accept", ""):
                return HTMLResponse(seiten.fehler(
                    "Diese Seite gibt es nicht. Prüf die Adresse – z. B. …/einrichten?key=DEIN-SCHLÜSSEL (alles klein)."), 404)
        return await http_fehler(request, exc)

    async def _als_mp3(request: Request, text: str, vorab: asyncio.Task | None = None) -> Response:
        d: Dienste = request.app.state.d
        mp3 = await vorab if vorab else None  # schon während der Ausführung erzeugt
        if not mp3 and d.stimme and d.stimme.aktiv:
            mp3 = await d.stimme.sprechen(text)
        if not mp3 and d.stimme:  # Hauptstimme weg → kostenlose Ersatzstimme
            mp3 = await d.stimme.einzeln("edge", text)
        if mp3:
            return Response(mp3, media_type="audio/mpeg", headers={"X-Theo-Antwort": quote(text[:500])})
        return PlainTextResponse(text)

    def _fuer_kurzbefehl(request: Request) -> bool:
        return request.url.path.rstrip("/") == "/frage" and request.query_params.get("format") == "json"

    @app.exception_handler(Exception)
    async def unerwartet(request: Request, exc: Exception):
        log.exception("Unerwarteter Fehler bei %s", request.url.path)
        if _fuer_kurzbefehl(request):
            return JSONResponse({"antwort": "Da ist bei mir gerade was schiefgelaufen. Probier's gleich nochmal."})
        return PlainTextResponse("Interner Fehler.", 500)

    @app.exception_handler(HTTPException)
    async def http_fehler(request: Request, exc: HTTPException):
        if request.url.path.rstrip("/") == "/frage" and request.query_params.get("format") == "mp3":
            return await _als_mp3(request, "Mein Schlüssel im Kurzbefehl stimmt nicht. Bitte die Adresse neu einsetzen."
                                  if exc.status_code == 401 else str(exc.detail))
        if _fuer_kurzbefehl(request):
            # Der Kurzbefehl erwartet immer JSON – sonst meldet Siri nur „Keine Konvertierung von Text in Wörterbuch“.
            if exc.status_code == 401:
                g = getattr(request.state, "geliefert", "")
                text = ("Der Schlüssel im Kurzbefehl stimmt nicht. " + (
                    f"Angekommen ist einer mit {len(g)} Zeichen, der mit {' '.join(g[:4])} beginnt. " if g else
                    "Es kam gar keiner an. ") + "Prüf im Kurzbefehl den Text-Block ganz oben und den Header Authorization.")
            else:
                text = str(exc.detail)
            return JSONResponse({"antwort": text})
        if request.method == "GET" and "text/html" in request.headers.get("accept", ""):
            return HTMLResponse(seiten.fehler(str(exc.detail)), exc.status_code)
        return JSONResponse({"detail": exc.detail}, exc.status_code) if request.url.path.startswith("/api") \
            else PlainTextResponse(str(exc.detail), exc.status_code)

    return app


_ABSCHIEDE = {"danke", "danke dir", "danke schön", "dankeschön", "passt", "passt so", "das wars", "das war's",
              "das war es", "tschüss", "tschau", "ciao", "stopp", "stop", "ende", "nichts", "nein danke", "gut ist",
              "alles klar danke", "okay danke", "ok danke", "super danke", "perfekt danke", "nee", "nein"}


def _ist_abschied(text: str) -> bool:
    t = " ".join(text.lower().replace(",", " ").replace(".", " ").replace("!", " ").split())
    return t in _ABSCHIEDE


def _gekuerzt(g: Gespraech, gehoert: str) -> None:
    """Nach einer Unterbrechung im Verlauf nur das stehen lassen, was er wirklich gehört hat."""
    if g.messages and g.messages[-1]["role"] == "assistant":
        inhalt = g.messages[-1]["content"]
        nur_text = isinstance(inhalt, str) or all(getattr(b, "type", None) == "text" for b in inhalt)
        if nur_text:
            g.messages = g.messages[:-1] + [{"role": "assistant", "content": (gehoert.strip() or "…") + " – (unterbrochen)"}]


def _ist_telefon_abschied(text: str) -> bool:
    t = " " + " ".join(text.lower().replace(",", " ").replace(".", " ").replace("!", " ").split()) + " "
    return len(t) < 60 and any(f" {w} " in t for w in (
        "tschüss", "tschüs", "ciao", "bis später", "bis dann", "bis gleich", "auf wiederhören", "leg auf", "das war's",
        "das wars", "bye", "servus"))


def _standort(wert) -> str:
    """Kurzbefehle schicken den Standort als Text oder als Objekt mit Koordinaten."""
    if isinstance(wert, dict):
        lat = wert.get("latitude") or wert.get("lat")
        lon = wert.get("longitude") or wert.get("lon")
        if lat is not None and lon is not None:
            return f"{float(lat):.5f},{float(lon):.5f}"
        return ", ".join(str(v) for v in wert.values() if isinstance(v, (str, int, float)))[:200]
    return " ".join(str(wert or "").split())[:200]


async def _whatsapp_beantworten(d: Dienste, p: Person, n: dict) -> None:
    wa = d.whatsapp
    await wa.gelesen(n["id"])
    if not n["text"].strip():
        await wa.senden("Sprachnachrichten und Bilder kann ich noch nicht. Schick's mir bitte als Text.", n["von"])
        return
    try:
        antwort = await p.assistent.frage(n["text"], "WhatsApp/Meta-Brille")
    except Exception:
        log.exception("Fehler bei WhatsApp-Frage")
        antwort = "Da ist bei mir gerade was schiefgelaufen. Probier's nochmal."
    await wa.senden(antwort, n["von"])


app = create_app()
