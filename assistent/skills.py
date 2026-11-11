"""Skills: Anleitungen, die Theo sich selbst schreibt – wie ein Mitarbeiter, der sich Abläufe notiert.

Löst Theo eine neue Art Aufgabe (z. B. „Rechnung vom Vermieter: Betrag prüfen, Aufgabe zum Überweisen anlegen,
Mail an Jenny“), speichert er das Vorgehen. Beim nächsten Mal liest er es nach und macht es genauso – schneller
und so, wie du es willst. Gespeichert wird im versteckten Drive-Ordner (Speicherstand).
"""

from __future__ import annotations

import re
from datetime import datetime

from .ablage import Speicherstand


def _schluessel(name: str) -> str:
    return re.sub(r"[^a-z0-9äöüß]+", "-", name.lower()).strip("-")[:60]


class SkillSpeicher:
    def __init__(self, stand: Speicherstand):
        self.stand = stand

    async def alle(self) -> list[dict]:
        daten = await self.stand.lesen()
        return sorted(daten.get("skills", {}).values(), key=lambda s: s.get("geaendert", ""), reverse=True)

    async def speichern(self, name: str, wann: str, anleitung: str) -> dict:
        name, wann, anleitung = name.strip(), wann.strip(), anleitung.strip()
        if not name or not anleitung:
            raise ValueError("Name und Anleitung werden gebraucht.")
        daten = await self.stand.lesen()
        skills = daten.setdefault("skills", {})
        alt = skills.get(_schluessel(name), {})
        eintrag = {"name": name, "wann": wann or alt.get("wann", ""), "anleitung": anleitung[:4000],
                   "geaendert": datetime.now().isoformat(timespec="minutes"), "benutzt": alt.get("benutzt", 0)}
        skills[_schluessel(name)] = eintrag
        await self.stand.schreiben()
        return eintrag

    async def lesen(self, name: str) -> dict | None:
        daten = await self.stand.lesen()
        skills = daten.get("skills", {})
        s = skills.get(_schluessel(name))
        if s is None:  # unscharf: Teilwort
            s = next((x for k, x in skills.items() if _schluessel(name) in k), None)
        if s is not None:
            s["benutzt"] = s.get("benutzt", 0) + 1
            await self.stand.schreiben()
        return s

    async def loeschen(self, name: str) -> bool:
        daten = await self.stand.lesen()
        weg = daten.get("skills", {}).pop(_schluessel(name), None)
        if weg is not None:
            await self.stand.schreiben()
        return weg is not None
