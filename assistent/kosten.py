"""Kostenüberblick: Was kostet Theo dich an Claude? (Idee aus OpenJarvis: Kosten als feste Kennzahl.)

Jede Claude-Antwort bringt ihren Verbrauch mit (Tokens, Cache, Websuchen). Daraus wird mit den Listenpreisen
der Betrag geschätzt und pro Monat gesammelt – im Speicher, und höchstens alle paar Minuten in die Ablage
geschrieben. Es ist eine Schätzung; maßgeblich ist die Abrechnung in der Claude Console.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime

from .ablage import Speicherstand

log = logging.getLogger("assistent.kosten")

# Dollar pro Million Tokens (Eingabe, Ausgabe); Cache lesen = 10 %, Cache schreiben = 125 % des Eingabepreises.
PREISE = {
    "claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-5": (2.0, 10.0), "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5": (2.0, 10.0), "claude-opus-5": (5.0, 25.0), "claude-fable-5-2": (8.0, 40.0),
    "claude-fable-5": (10.0, 50.0), "claude-opus-4": (5.0, 25.0), "claude-sonnet-4": (3.0, 15.0),
    "claude-haiku-4-5": (1.0, 5.0),
}
WEBSUCHE_USD = 0.01


def preis(modell: str) -> tuple[float, float]:
    for name in sorted(PREISE, key=len, reverse=True):  # das genaueste Präfix gewinnt
        if modell.startswith(name):
            return PREISE[name]
    return PREISE["claude-sonnet-5-5"]


def betrag(modell: str, usage) -> float:
    if usage is None:
        return 0.0
    ein, aus = preis(modell)
    g = lambda k: getattr(usage, k, 0) or 0  # noqa: E731
    web = getattr(getattr(usage, "server_tool_use", None), "web_search_requests", 0) or 0
    return (g("input_tokens") * ein + g("cache_creation_input_tokens") * ein * 1.25
            + g("cache_read_input_tokens") * ein * 0.1 + g("output_tokens") * aus) / 1_000_000 + web * WEBSUCHE_USD


class Kosten:
    def __init__(self, stand: Speicherstand | None):
        self.stand = stand
        self._daten: dict | None = None
        self._geschrieben = 0.0
        self._aufgaben: set = set()

    async def _laden(self) -> dict:
        if self._daten is None:
            self._daten = (await self.stand.lesen()) if self.stand else {}
        return self._daten

    def erfassen(self, modell: str, antwort) -> None:
        usage = getattr(antwort, "usage", None)
        if usage is None:
            return
        modell = getattr(antwort, "model", None) or modell
        usd = betrag(str(modell), usage)
        monat = datetime.now().strftime("%Y-%m")
        daten = self._daten if self._daten is not None else {}
        if self._daten is None:
            self._daten = daten
        m = daten.setdefault(monat, {"usd": 0.0, "anfragen": 0, "modelle": {}})
        m["usd"] = round(m["usd"] + usd, 6)
        m["anfragen"] += 1
        m["modelle"][str(modell)] = round(m["modelle"].get(str(modell), 0.0) + usd, 6)
        if self.stand and time.time() - self._geschrieben > 300:
            self._geschrieben = time.time()
            try:
                task = asyncio.get_running_loop().create_task(self._speichern())
                self._aufgaben.add(task)
                task.add_done_callback(self._aufgaben.discard)
            except RuntimeError:
                pass

    async def _speichern(self) -> None:
        gespeichert = await self.stand.lesen()  # mit dem Stand der Ablage zusammenführen
        for monat, werte in (self._daten or {}).items():
            gespeichert[monat] = werte
        self._daten = gespeichert
        await self.stand.schreiben()

    async def monat(self, monat: str = "") -> dict:
        if self._daten is None and self.stand:
            self._daten = await self.stand.lesen()
        monat = monat or datetime.now().strftime("%Y-%m")
        werte = (self._daten or {}).get(monat, {"usd": 0.0, "anfragen": 0, "modelle": {}})
        return {"monat": monat, **werte}


class ZaehlenderClient:
    """Schaltet sich vor den Anthropic-Client und zählt bei jeder Antwort die Kosten mit – für alle Teile von Theo."""

    def __init__(self, client, kosten: Kosten):
        self._client = client
        self.kosten = kosten
        self.messages = _Messages(getattr(client, "messages", None), kosten)
        beta = getattr(client, "beta", None)
        self.beta = _Beta(beta, kosten) if beta is not None else None

    def erfassen(self, modell: str, antwort) -> None:
        self.kosten.erfassen(modell, antwort)

    def __getattr__(self, name):
        return getattr(self._client, name)


class _Messages:
    def __init__(self, messages, kosten: Kosten):
        self._m, self._k = messages, kosten

    async def create(self, **kwargs):
        antwort = await self._m.create(**kwargs)
        try:
            self._k.erfassen(kwargs.get("model", ""), antwort)
        except Exception as e:  # Zählen darf nie eine Antwort kaputt machen
            log.info("Kosten nicht erfasst: %s", e)
        return antwort

    def __getattr__(self, name):
        return getattr(self._m, name)


class _Beta:
    def __init__(self, beta, kosten: Kosten):
        self._b = beta
        self.messages = _Messages(getattr(beta, "messages", None), kosten)

    def __getattr__(self, name):
        return getattr(self._b, name)
