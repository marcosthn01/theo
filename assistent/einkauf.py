"""Einkaufslisten pro Laden ("Einkauf DM", "Einkauf Rewe", …) und Bestellhilfe.

Mit Google liegen die Listen in Google Tasks, sodass du sie im Laden in der Google-Tasks-App
(oder in Gmail/Kalender rechts) abhaken kannst. Ohne Google landen sie in einer Datei.
"""

from __future__ import annotations

import asyncio
import json
import re
import time
import uuid
from pathlib import Path
from typing import Protocol
from urllib.parse import quote_plus

from .google import Aufgaben

PRAEFIX = "Einkauf"

LAEDEN = {
    "dm": "DM", "drogerie": "DM", "rewe": "Rewe", "edeka": "Edeka", "aldi": "Aldi", "lidl": "Lidl",
    "penny": "Penny", "netto": "Netto", "kaufland": "Kaufland", "rossmann": "Rossmann", "müller": "Müller",
    "mueller": "Müller", "ikea": "Ikea", "obi": "Obi", "hornbach": "Hornbach", "baumarkt": "Baumarkt",
    "apotheke": "Apotheke", "amazon": "Amazon", "metzger": "Metzger", "bäcker": "Bäcker", "getränke": "Getränke",
}

# Suche im Onlineshop. Öffnet auf dem iPhone je nach Einstellung die Website oder die App.
SHOP_SUCHE = {
    "Rewe": "https://shop.rewe.de/productList?search={q}",
    "DM": "https://www.dm.de/search?query={q}",
    "Rossmann": "https://www.rossmann.de/de/search/?text={q}",
    "Müller": "https://www.mueller.de/search/?q={q}",
    "Amazon": "https://www.amazon.de/s?k={q}",
    "Ikea": "https://www.ikea.com/de/de/search/?q={q}",
}


_FUELL = {"einkaufsliste", "einkauf", "liste", "meine", "die", "der", "auf"}


def listenname(laden: str) -> str:
    """'dm', 'DM-Einkaufsliste', 'Einkauf Rewe' -> 'Einkauf DM' / 'Einkauf Rewe'; leer -> 'Einkauf'."""
    woerter = [w for w in re.split(r"[\s\-:]+", (laden or "").strip()) if w and w.lower() not in _FUELL]
    schluessel = " ".join(woerter).lower()
    if not woerter or schluessel in {"allgemein", "normal", "egal", "standard"}:
        return PRAEFIX
    name = LAEDEN.get(schluessel) or " ".join(w.capitalize() if w.islower() else w for w in woerter)
    return f"{PRAEFIX} {name}"


def _stamm(wort: str) -> str:
    w = wort.casefold().strip(" .,!?")
    for endung in ("en", "n", "e", "s"):
        if len(w) > 4 and w.endswith(endung):
            return w[: -len(endung)]
    return w


def _gleich(a: str, b: str) -> bool:
    """Gleicher Artikel? 'Tomate' = 'tomaten', aber 'Milch' ≠ 'Hafermilch'."""
    return [_stamm(w) for w in a.split()] == [_stamm(w) for w in b.split()]


def _passt(gesagt: str, eintrag: str) -> bool:
    """Zum Abhaken: alle gesagten Wörter kommen im Eintrag vor ('Tomaten' passt zu 'Tomaten 500 g')."""
    e = {_stamm(w) for w in eintrag.split()}
    return bool(gesagt.split()) and all(_stamm(w) in e for w in gesagt.split())


class ListenSpeicher(Protocol):
    async def namen(self) -> list[str]: ...
    async def eintraege(self, liste: str) -> list[dict]: ...
    async def hinzufuegen(self, liste: str, titel: str) -> None: ...
    async def abhaken(self, liste: str, eintrag_id: str) -> None: ...


class GoogleListen:
    def __init__(self, aufgaben: Aufgaben):
        self.a = aufgaben

    async def namen(self) -> list[str]:
        return list(await self.a.listen(neu_laden=True))

    async def eintraege(self, liste: str) -> list[dict]:
        if liste not in await self.a.listen():
            return []
        return [{"id": t["id"], "titel": t["titel"]} for t in await self.a.offene(liste)]

    async def hinzufuegen(self, liste: str, titel: str) -> None:
        await self.a.neu(titel, liste=liste, anlegen=True)

    async def abhaken(self, liste: str, eintrag_id: str) -> None:
        await self.a.erledigt(eintrag_id, liste=liste)


class DateiListen:
    def __init__(self, ordner: str):
        self.pfad = Path(ordner) / "listen.json"
        self._lock = asyncio.Lock()

    def _laden(self) -> dict[str, list[dict]]:
        try:
            return json.loads(self.pfad.read_text("utf-8"))
        except (FileNotFoundError, ValueError):
            return {}

    def _speichern(self, daten: dict) -> None:
        self.pfad.parent.mkdir(parents=True, exist_ok=True)
        self.pfad.write_text(json.dumps(daten, ensure_ascii=False, indent=1), "utf-8")

    async def namen(self) -> list[str]:
        return list(self._laden())

    async def eintraege(self, liste: str) -> list[dict]:
        return list(self._laden().get(liste, []))

    async def hinzufuegen(self, liste: str, titel: str) -> None:
        async with self._lock:
            d = self._laden()
            d.setdefault(liste, []).append({"id": uuid.uuid4().hex[:8], "titel": titel})
            self._speichern(d)

    async def abhaken(self, liste: str, eintrag_id: str) -> None:
        async with self._lock:
            d = self._laden()
            d[liste] = [e for e in d.get(liste, []) if e["id"] != eintrag_id]
            self._speichern(d)


class Einkauf:
    CACHE_S = 300  # Übersicht 5 Minuten zwischenspeichern; eigene Änderungen leeren den Speicher sofort

    def __init__(self, speicher: ListenSpeicher, shop_suche: dict[str, str] | None = None):
        self.s = speicher
        self.shop_suche = shop_suche or SHOP_SUCHE
        self._cache: tuple[float, dict[str, list[dict]]] | None = None

    def _geaendert(self) -> None:
        self._cache = None

    async def details(self) -> dict[str, list[dict]]:
        """Alle Einkaufslisten mit IDs (zwischengespeichert, damit Theo am Gesprächsanfang nicht warten muss)."""
        if self._cache and time.monotonic() - self._cache[0] < self.CACHE_S:
            return {k: list(v) for k, v in self._cache[1].items()}
        namen = [n for n in await self.s.namen() if n == PRAEFIX or n.startswith(PRAEFIX + " ")]
        inhalte = await asyncio.gather(*(self.s.eintraege(n) for n in namen))
        daten = dict(zip(namen, inhalte))
        self._cache = (time.monotonic(), daten)
        return {k: list(v) for k, v in daten.items()}

    async def uebersicht(self) -> dict[str, list[str]]:
        return {n: [e["titel"] for e in inhalt] for n, inhalt in (await self.details()).items()}

    async def vorwaermen(self) -> None:
        try:
            await self.details()
        except Exception:
            pass

    async def abhaken_id(self, liste: str, eintrag_id: str) -> None:
        self._geaendert()
        await self.s.abhaken(liste, eintrag_id)

    async def hinzufuegen(self, laden: str, artikel: list[str]) -> dict:
        liste = listenname(laden)
        vorhanden = await self.s.eintraege(liste)
        neu, schon = [], []
        for a in artikel:
            a = " ".join(str(a).split())
            if not a:
                continue
            if any(_gleich(a, e["titel"]) for e in vorhanden) or any(_gleich(a, n) for n in neu):
                schon.append(a)
                continue
            neu.append(a)
        self._geaendert()
        for a in neu:  # nacheinander, damit die Reihenfolge stimmt
            await self.s.hinzufuegen(liste, a)
        return {"liste": liste, "hinzugefuegt": neu, "stand_schon_drauf": schon}

    async def anzeigen(self, laden: str = "") -> dict:
        if not laden:
            return await self.uebersicht() or {"hinweis": "Noch keine Einkaufslisten."}
        liste = listenname(laden)
        return {"liste": liste, "artikel": [e["titel"] for e in await self.s.eintraege(liste)]}

    async def abhaken(self, laden: str, artikel: list[str]) -> dict:
        liste = listenname(laden)
        offen = await self.s.eintraege(liste)
        self._geaendert()
        erledigt, fehlt = [], []
        for a in artikel:
            treffer = next((e for e in offen if _gleich(str(a), e["titel"])), None) or next(
                (e for e in offen if _passt(str(a), e["titel"])), None
            )
            if treffer:
                await self.s.abhaken(liste, treffer["id"])
                offen.remove(treffer)
                erledigt.append(treffer["titel"])
            else:
                fehlt.append(str(a))
        return {"liste": liste, "abgehakt": erledigt, "nicht_auf_der_liste": fehlt}

    def bestelltext(self, liste: str, artikel: list[str]) -> str:
        laden = liste.removeprefix(PRAEFIX).strip()
        vorlage = self.shop_suche.get(laden)
        zeilen = [f"🛒 {liste} ({len(artikel)} Artikel)"]
        for a in artikel:
            zeilen.append(f"• {a}" + (f"\n  {vorlage.format(q=quote_plus(a))}" if vorlage else ""))
        if vorlage:
            zeilen.append("\nLink antippen → im Shop „In den Warenkorb“.")
        return "\n".join(zeilen)
