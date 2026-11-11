"""Telefon: Theo ruft dich an (oder du ihn) – ein echtes Gespräch über Twilio.

Ablauf pro Gesprächsrunde: Twilio wandelt deine Sprache in Text (<Gather input="speech">), Theo denkt mit Claude
nach (eigener Gesprächsfaden mit Telefon-Regeln, alle Werkzeuge verfügbar) und antwortet mit seiner Stimme
(<Play> der Google-/Edge-Stimme, sonst Twilios eigene deutsche Stimme). Dauert das Nachdenken länger, sagt er
„Moment …“ und Twilio fragt kurz darauf nochmal nach.

Sicherheit: Jede Anfrage von Twilio wird mit der Signatur (X-Twilio-Signature) geprüft; Anrufe von fremden
Nummern werden abgewiesen.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import logging
import secrets
import time
from dataclasses import dataclass, field
from html import escape
from typing import Any, Awaitable, Callable

import httpx

log = logging.getLogger("assistent.telefon")

ERSATZSTIMME = "Polly.Daniel-Neural"  # Twilios deutsche Stimme, falls Theos eigene gerade nicht geht


def signatur(auth_token: str, url: str, params: dict[str, str]) -> str:
    """Twilios Verfahren: URL + alle POST-Felder sortiert, HMAC-SHA1, Base64."""
    daten = url + "".join(k + params[k] for k in sorted(params))
    return base64.b64encode(hmac.new(auth_token.encode(), daten.encode(), hashlib.sha1).digest()).decode()


def signatur_ok(auth_token: str, url: str, params: dict[str, str], erhalten: str) -> bool:
    return bool(erhalten) and hmac.compare_digest(signatur(auth_token, url, params), erhalten)


@dataclass
class Anruf:
    person: Any                      # app.Person
    gespraech: Any                   # agent.Gespraech (eigener Faden)
    eroeffnung: str                  # erster Satz
    zusatz: str = ""                 # Telefon-Regeln + Anlass
    erstellt: float = field(default_factory=time.time)
    leer: int = 0                    # wie oft nichts verstanden
    laufend: asyncio.Task | None = None
    vorab: list[str] = field(default_factory=list)


class Telefon:
    def __init__(self, http: httpx.AsyncClient, sid: str, token: str, nummer: str, basis: str,
                 sprechen: Callable[[str], Awaitable[str]] | None = None, max_pro_tag: int = 6):
        self.http, self.sid, self.token, self.nummer = http, sid, token, nummer
        self.basis = basis.rstrip("/")
        self.sprechen = sprechen          # Text → öffentliche MP3-URL (oder "")
        self.anrufe: dict[str, Anruf] = {}
        self.max_pro_tag = max_pro_tag
        self._heute: list[float] = []

    # ------------------------------------------------------------------ raus

    async def anrufen(self, person, an: str, eroeffnung: str, gespraech) -> str:
        if not an:
            return "Für ihn ist keine Telefonnummer eingetragen (MEINE_TELEFONNUMMER)."
        jetzt = time.time()
        self._heute = [t for t in self._heute if jetzt - t < 86400]
        if len(self._heute) >= self.max_pro_tag:
            return "Heute schon oft angerufen – stattdessen als Mitteilung schicken."
        aid = secrets.token_urlsafe(12)
        self._aufraeumen()
        self.anrufe[aid] = Anruf(person=person, gespraech=gespraech, eroeffnung=eroeffnung)
        r = await self.http.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{self.sid}/Calls.json",
            auth=(self.sid, self.token),
            data={"To": an, "From": self.nummer, "Url": f"{self.basis}/telefon/start?anruf={aid}", "Method": "POST",
                  "Timeout": "30", "MachineDetection": "Enable"},
            timeout=20,
        )
        if r.status_code >= 300:
            self.anrufe.pop(aid, None)
            log.warning("Twilio-Anruf abgelehnt: %s %s", r.status_code, r.text[:300])
            return f"Anruf ging nicht ({r.status_code}): {r.json().get('message', '') if 'json' in r.headers.get('content-type', '') else ''}"
        self._heute.append(jetzt)
        return "Ich rufe ihn jetzt an."

    def _aufraeumen(self) -> None:
        alt = time.time() - 3600
        for k in [k for k, a in self.anrufe.items() if a.erstellt < alt]:
            self.anrufe.pop(k, None)

    # ------------------------------------------------------------------ TwiML

    async def _stimme(self, text: str) -> str:
        if self.sprechen:
            try:
                url = await asyncio.wait_for(self.sprechen(text), 8)
                if url:
                    return f"<Play>{escape(url)}</Play>"
            except Exception as e:
                log.info("Eigene Stimme fürs Telefon ging nicht: %s", e)
        return f'<Say language="de-DE" voice="{ERSATZSTIMME}">{escape(text)}</Say>'

    async def sagen_und_zuhoeren(self, aid: str, text: str) -> str:
        stimme = await self._stimme(text)
        return ("<?xml version=\"1.0\" encoding=\"UTF-8\"?><Response>"
                f'<Gather input="speech" language="de-DE" speechTimeout="auto" actionOnEmptyResult="true" '
                f'action="{self.basis}/telefon/weiter?anruf={aid}" method="POST">{stimme}</Gather>'
                f'<Redirect method="POST">{self.basis}/telefon/weiter?anruf={aid}</Redirect></Response>')

    async def sagen_und_auflegen(self, text: str) -> str:
        return f'<?xml version="1.0" encoding="UTF-8"?><Response>{await self._stimme(text)}<Hangup/></Response>'

    async def warten(self, aid: str) -> str:
        return ("<?xml version=\"1.0\" encoding=\"UTF-8\"?><Response>"
                f'<Say language="de-DE" voice="{ERSATZSTIMME}">Moment.</Say><Pause length="2"/>'
                f'<Redirect method="POST">{self.basis}/telefon/fertig?anruf={aid}</Redirect></Response>')

    def echtzeit(self, aid: str, begruessung: str, stimme: str, anbieter: str, erkennung: str, modell: str) -> str:
        """TwiML für ConversationRelay: Twilio hört zu und spricht in Echtzeit, Theo denkt über den WebSocket."""
        wss = self.basis.replace("https://", "wss://").replace("http://", "ws://") + f"/telefon/relay?anruf={aid}"
        attr = {
            "url": wss, "welcomeGreeting": begruessung, "welcomeGreetingInterruptible": "any", "language": "de-DE",
            "ttsProvider": anbieter, "voice": stimme, "transcriptionProvider": erkennung, "speechModel": modell,
            "interruptible": "any", "dtmfDetection": "false",
        }
        felder = " ".join(f'{k}="{escape(v, quote=True)}"' for k, v in attr.items() if v)
        return ('<?xml version="1.0" encoding="UTF-8"?><Response>'
                f'<Connect action="{self.basis}/telefon/ende?anruf={aid}"><ConversationRelay {felder}/></Connect></Response>')

    @staticmethod
    def auflegen() -> str:
        return '<?xml version="1.0" encoding="UTF-8"?><Response><Hangup/></Response>'

    @staticmethod
    def ablehnen() -> str:
        return '<?xml version="1.0" encoding="UTF-8"?><Response><Reject reason="rejected"/></Response>'
