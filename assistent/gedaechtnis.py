"""Dauerhaftes Gedächtnis („Merk dir, dass …“).

Mit Google landet es als eigene Liste in Google Tasks. So bleibt es auch erhalten, wenn der
Server neu startet, und du kannst es in der Google-Tasks-App ansehen und bearbeiten. Ohne
Google wird eine Datei im Daten-Ordner benutzt.
"""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from datetime import date
from pathlib import Path

from .google import Aufgaben


class DateiGedaechtnis:
    def __init__(self, ordner: str):
        self.pfad = Path(ordner) / "gedaechtnis.json"
        self._lock = asyncio.Lock()

    def _laden(self) -> list[dict]:
        try:
            return json.loads(self.pfad.read_text("utf-8"))
        except (FileNotFoundError, ValueError):
            return []

    def _speichern(self, eintraege: list[dict]) -> None:
        self.pfad.parent.mkdir(parents=True, exist_ok=True)
        self.pfad.write_text(json.dumps(eintraege, ensure_ascii=False, indent=1), "utf-8")

    async def alle(self) -> list[dict]:
        return [{"id": e["id"], "text": e["text"], "seit": e.get("seit", "")} for e in self._laden()]

    async def merken(self, text: str) -> str:
        async with self._lock:
            eintraege = self._laden()
            eid = uuid.uuid4().hex[:8]
            eintraege.append({"id": eid, "text": text, "seit": date.today().isoformat()})
            self._speichern(eintraege)
            return eid

    async def vergessen(self, eid: str) -> None:
        async with self._lock:
            eintraege = self._laden()
            neu = [e for e in eintraege if e["id"] != eid]
            if len(neu) == len(eintraege):
                raise ValueError(f"Eintrag {eid} gibt es nicht.")
            self._speichern(neu)


class GoogleGedaechtnis:
    def __init__(self, aufgaben: Aufgaben, listenname: str):
        self.a = aufgaben
        self.liste = listenname
        self._cache: tuple[float, list[dict]] | None = None

    async def alle(self) -> list[dict]:
        if self._cache and time.monotonic() - self._cache[0] < 600:
            return list(self._cache[1])
        try:
            await self.a.liste_id(self.liste)
        except ValueError:
            eintraege: list[dict] = []  # Liste gibt es noch nicht
        else:
            eintraege = [
                {"id": t["id"], "text": t["titel"] + (f" ({t['notiz']})" if t.get("notiz") else "")}
                for t in await self.a.offene(self.liste)
            ]
        self._cache = (time.monotonic(), eintraege)
        return list(eintraege)

    async def merken(self, text: str) -> str:
        self._cache = None
        t = await self.a.neu(text, liste=self.liste, notiz=f"gemerkt am {date.today():%d.%m.%Y}", anlegen=True)
        return t["id"]

    async def vergessen(self, eid: str) -> None:
        self._cache = None
        await self.a.loeschen(eid, liste=self.liste)
