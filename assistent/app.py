"""Der Webserver: Siri/Garmin rufen /frage auf, WhatsApp (Meta-Brille) ruft /whatsapp auf."""

from __future__ import annotations

import asyncio
import hmac
import json
import logging
from collections import deque
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

import anthropic
import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse

from .agent import Assistent
from .config import Settings
from .einkauf import DateiListen, Einkauf, GoogleListen
from .gedaechtnis import DateiGedaechtnis, GoogleGedaechtnis
from .google import Aufgaben, GmailPostfach, GoogleClient, Kalender, Kontakte
from .imap import ImapPostfach
from .kanaele import Ntfy, WhatsApp, nachrichten_aus_webhook, signatur_ok
from .tools import Werkzeuge
from .unterwegs import Unterwegs

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("assistent")


@dataclass
class Dienste:
    s: Settings
    assistent: Assistent
    whatsapp: WhatsApp | None
    ntfy: Ntfy | None
    hintergrund: set = field(default_factory=set)
    gesehen: deque = field(default_factory=lambda: deque(maxlen=500))

    def im_hintergrund(self, coro) -> asyncio.Task:
        task = asyncio.create_task(coro)
        self.hintergrund.add(task)
        task.add_done_callback(self.hintergrund.discard)
        return task

    async def nachschicken(self, text: str) -> bool:
        """Antwort, die für Siri zu lange gedauert hat, aufs Handy schicken."""
        if self.ntfy and await self.ntfy.senden(text):
            return True
        if self.whatsapp and await self.whatsapp.senden(text):
            return True
        return False


def baue_dienste(s: Settings, http: httpx.AsyncClient, client: anthropic.AsyncAnthropic | None = None) -> Dienste:
    kalender = aufgaben = kontakte = None
    postfaecher = []
    if s.google_aktiv:
        google = GoogleClient(s.google_client_id, s.google_client_secret, s.google_refresh_token, http)
        kalender = Kalender(google, s.zeitzone)
        aufgaben = Aufgaben(google)
        kontakte = Kontakte(google)
        if s.gmail_aktiv:
            postfaecher.append(GmailPostfach(google))
    if s.imap_konto:
        postfaecher.append(ImapPostfach(s.imap_konto))
    gedaechtnis = GoogleGedaechtnis(aufgaben, f"{s.name} – Gedächtnis") if aufgaben else DateiGedaechtnis(s.daten_ordner)
    ntfy = Ntfy(s, http) if s.ntfy_topic else None
    whatsapp = WhatsApp(s, http) if s.whatsapp_aktiv else None

    async def aufs_handy(text: str) -> bool:
        if ntfy and await ntfy.senden(text):
            return True
        return bool(whatsapp and await whatsapp.senden(text))

    einkauf = Einkauf(GoogleListen(aufgaben) if aufgaben else DateiListen(s.daten_ordner))
    werkzeuge = Werkzeuge(
        kalender=kalender,
        postfaecher=postfaecher,
        aufgaben=aufgaben,
        kontakte=kontakte,
        gedaechtnis=gedaechtnis,
        unterwegs=Unterwegs(http, stadt=s.stadt, zuhause=s.zuhause, zeitzone=s.zeitzone, oepnv_api=s.oepnv_api),
        push_spaeter=(lambda text, um: ntfy.senden(f"⏰ {text}", um)) if ntfy else None,
        einkauf=einkauf,
        aufs_handy=aufs_handy if (ntfy or whatsapp) else None,
        websuche=s.websuche,
        stadt=s.stadt,
        zeitzone=s.zeitzone,
    )
    client = client or anthropic.AsyncAnthropic(api_key=s.anthropic_api_key or None, timeout=90, max_retries=2)
    assistent = Assistent(
        client,
        werkzeuge,
        model=s.model,
        name=s.name,
        effort=s.effort,
        schnell=s.schnell,
        zeitzone=s.zeitzone,
        nutzername=s.nutzername,
        gespraech_minuten=s.gespraech_minuten,
    )
    return Dienste(
        s=s,
        assistent=assistent,
        whatsapp=whatsapp,
        ntfy=ntfy,
    )


def create_app(
    settings: Settings | None = None,
    client: anthropic.AsyncAnthropic | None = None,
    http_transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    s = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with httpx.AsyncClient(timeout=25, transport=http_transport) as http:
            app.state.d = baue_dienste(s, http, client)
            d: Dienste = app.state.d
            log.info(
                "%s bereit – Modell %s, Google %s, Postfächer %s, WhatsApp %s, Push %s",
                s.name,
                s.model,
                "ja" if s.google_aktiv else "nein",
                ", ".join(d.assistent.werkzeuge.postfaecher) or "keine",
                "ja" if d.whatsapp else "nein",
                "ja" if d.ntfy else "nein",
            )
            yield

    app = FastAPI(title=s.name, lifespan=lifespan, docs_url=None, redoc_url=None)

    def pruefe_token(request: Request) -> None:
        if not s.token:
            raise HTTPException(500, "ASSISTENT_TOKEN ist nicht gesetzt.")
        auth = request.headers.get("authorization", "")
        geliefert = (
            auth.removeprefix("Bearer ").strip()
            or request.headers.get("x-token", "")
            or request.query_params.get("key", "")
        )
        if not hmac.compare_digest(geliefert.encode(), s.token.encode()):
            raise HTTPException(401, "Falscher Schlüssel.")

    @app.get("/", response_class=PlainTextResponse)
    async def status() -> str:
        return f"{s.name} läuft."

    # ------------------------------------------------------------------ Siri / Garmin

    @app.api_route("/frage", methods=["GET", "POST"], response_class=PlainTextResponse)
    async def frage(request: Request) -> PlainTextResponse:
        pruefe_token(request)
        d: Dienste = request.app.state.d
        text = request.query_params.get("text", "")
        kanal = request.query_params.get("kanal", "Siri")
        standort = request.query_params.get("standort", "")
        if request.method == "POST" and not text:
            roh = await request.body()
            try:
                daten = json.loads(roh) if roh else {}
                if isinstance(daten, dict):
                    text = str(daten.get("text", ""))
                    kanal = str(daten.get("kanal", kanal))
                    standort = _standort(daten.get("standort", standort))
                elif isinstance(daten, str):
                    text = daten
            except ValueError:
                text = roh.decode("utf-8", "replace")
        text = text.strip()
        if not text:
            return PlainTextResponse("Ja? Ich hab dich nicht verstanden.")

        task = d.im_hintergrund(d.assistent.frage(text, kanal, standort))
        try:
            antwort = await asyncio.wait_for(asyncio.shield(task), timeout=s.siri_budget_s)
            return PlainTextResponse(antwort)
        except asyncio.TimeoutError:
            async def spaeter() -> None:
                antwort = await task
                if not await d.nachschicken(antwort):
                    log.warning("Konnte verspätete Antwort nirgends hinschicken.")

            d.im_hintergrund(spaeter())
            if d.ntfy or d.whatsapp:
                hinweis = "Moment, das dauert etwas länger. Ich schick dir die Antwort gleich aufs Handy."
            else:
                hinweis = "Das dauert etwas länger. Frag mich gleich nochmal mit: und?"
            return PlainTextResponse(hinweis)

    # ------------------------------------------------------------------ Feste Aufträge (z. B. per cron-job.org)

    @app.api_route("/auftrag", methods=["GET", "POST"], response_class=PlainTextResponse)
    async def auftrag(request: Request) -> PlainTextResponse:
        """Führt einen Auftrag im Hintergrund aus und schickt das Ergebnis aufs Handy.

        Beispiel für jeden Morgen um 7: GET /auftrag?key=…&text=briefing
        """
        pruefe_token(request)
        d: Dienste = request.app.state.d
        text = request.query_params.get("text", "")
        if request.method == "POST" and not text:
            roh = await request.body()
            try:
                daten = json.loads(roh) if roh else {}
                text = str(daten.get("text", "")) if isinstance(daten, dict) else str(daten)
            except ValueError:
                text = roh.decode("utf-8", "replace")
        text = VORLAGEN.get(text.strip().lower(), text).strip()
        if not text:
            raise HTTPException(400, "text fehlt")
        if not (d.ntfy or d.whatsapp):
            raise HTTPException(400, "Für Aufträge NTFY_TOPIC oder WhatsApp einrichten.")

        async def ausfuehren() -> None:
            antwort = await d.assistent.frage(text, "Automatischer Auftrag (Antwort kommt als Push)")
            await d.nachschicken(antwort)

        d.im_hintergrund(ausfuehren())
        return PlainTextResponse("Angenommen.", status_code=202)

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
            if not d.whatsapp.ist_ich(n["von"]):
                log.warning("Nachricht von fremder Nummer ignoriert.")
                continue
            d.im_hintergrund(_whatsapp_beantworten(d, n))
        # Meta erwartet sofort ein 200, sonst wird die Nachricht erneut zugestellt.
        return {"ok": True}

    return app


VORLAGEN = {
    "briefing": (
        "Mach mir mein Morgen-Briefing als kurzen Text zum Lesen: Wetter heute, meine heutigen Termine, "
        "wichtige ungelesene Mails der letzten 24 Stunden (Werbung weglassen), fällige To-dos und was auf "
        "den Einkaufslisten steht. Höchstens 8 kurze Sätze."
    ),
    "abend": (
        "Kurzer Ausblick auf morgen: Termine (mit wann ich los muss, falls ein Ort dabei ist), Wetter, "
        "und ob ich an etwas denken muss. Höchstens 5 Sätze."
    ),
}


def _standort(wert) -> str:
    """Kurzbefehle schicken den Standort als Text oder als Objekt mit Koordinaten."""
    if isinstance(wert, dict):
        lat = wert.get("latitude") or wert.get("lat")
        lon = wert.get("longitude") or wert.get("lon")
        if lat is not None and lon is not None:
            return f"{float(lat):.5f},{float(lon):.5f}"
        return ", ".join(str(v) for v in wert.values() if isinstance(v, (str, int, float)))[:200]
    return " ".join(str(wert or "").split())[:200]


async def _whatsapp_beantworten(d: Dienste, n: dict) -> None:
    wa = d.whatsapp
    await wa.gelesen(n["id"])
    if not n["text"].strip():
        await wa.senden("Sprachnachrichten und Bilder kann ich noch nicht. Schick's mir bitte als Text.", n["von"])
        return
    try:
        antwort = await d.assistent.frage(n["text"], "WhatsApp/Meta-Brille")
    except Exception:
        log.exception("Fehler bei WhatsApp-Frage")
        antwort = "Da ist bei mir gerade was schiefgelaufen. Probier's nochmal."
    await wa.senden(antwort, n["von"])


app = create_app()
