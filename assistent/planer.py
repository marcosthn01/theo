"""Planer (Erinnerungen und Nachkäufe zu beliebigen Zeitpunkten) und Verbrauch (wie lange hält was).

Der Planer braucht keinen eigenen Zeitgeber: Der Wachhalte-Ping (cron-job.org, alle 10 Minuten) fragt
nach fälligen Einträgen und führt sie aus. Also auf etwa 10 Minuten genau, dafür auch in Wochen.
"""

from __future__ import annotations

import secrets
import statistics
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .ablage import Speicherstand


def artikel_schluessel(artikel: str) -> str:
    """„Toilettenpapier“, „toilettenpapier 8 Rollen“ → derselbe Schlüssel."""
    woerter = [w for w in artikel.casefold().replace("-", " ").split() if not any(c.isdigit() for c in w)]
    woerter = [w for w in woerter if w not in {"rollen", "stück", "stk", "packung", "pack", "liter", "l", "kg", "g", "ml"}]
    stamm = []
    for w in woerter:
        for endung in ("en", "n", "e", "s"):
            if len(w) > 4 and w.endswith(endung):
                w = w[: -len(endung)]
                break
        stamm.append(w)
    return " ".join(stamm) or artikel.casefold().strip()


WIEDERHOLUNGEN = ["einmalig", "stündlich", "täglich", "werktags", "wöchentlich", "monatlich"]


def naechster_termin(wann: datetime, wiederholen: str, jetzt: datetime) -> datetime | None:
    """Nächster Zeitpunkt eines wiederkehrenden Auftrags – immer in der Zukunft (schlief der Server, wird übersprungen)."""
    if wiederholen not in WIEDERHOLUNGEN[1:]:
        return None
    for _ in range(400):
        if wiederholen == "stündlich":
            wann += timedelta(hours=1)
        elif wiederholen == "täglich":
            wann += timedelta(days=1)
        elif wiederholen == "werktags":
            wann += timedelta(days=1)
            while wann.weekday() >= 5:
                wann += timedelta(days=1)
        elif wiederholen == "wöchentlich":
            wann += timedelta(days=7)
        else:  # monatlich, gleicher Tag (am Monatsende gekürzt)
            jahr, monat = (wann.year + 1, 1) if wann.month == 12 else (wann.year, wann.month + 1)
            for tag in (wann.day, 30, 29, 28):
                try:
                    wann = wann.replace(year=jahr, month=monat, day=tag)
                    break
                except ValueError:
                    continue
        if wann > jetzt:
            return wann
    return None


class Planer:
    def __init__(self, stand: Speicherstand, zeitzone: str = "Europe/Berlin"):
        self.stand = stand
        self.tz = ZoneInfo(zeitzone)

    async def _liste(self) -> list[dict]:
        daten = await self.stand.lesen()
        return daten.setdefault("plaene", [])

    async def neu(self, typ: str, wann: datetime, text: str, person: str, **extra) -> dict:
        if wann.tzinfo is None:
            wann = wann.replace(tzinfo=self.tz)
        plan = {"id": secrets.token_hex(4), "typ": typ, "wann": wann.isoformat(timespec="minutes"), "text": text,
                "person": person, "erstellt": datetime.now(self.tz).isoformat(timespec="minutes"), **extra}
        (await self._liste()).append(plan)
        await self.stand.schreiben()
        return plan

    async def offene(self, person: str | None = None) -> list[dict]:
        plaene = [p for p in await self._liste() if person is None or p.get("person") == person]
        return sorted(plaene, key=lambda p: p["wann"])

    async def loeschen(self, plan_id: str) -> bool:
        liste = await self._liste()
        vorher = len(liste)
        liste[:] = [p for p in liste if p["id"] != plan_id]
        if len(liste) != vorher:
            await self.stand.schreiben()
        return len(liste) != vorher

    async def nachkauf_entfernen(self, schluessel: str, vor: datetime | None = None) -> None:
        liste = await self._liste()
        vorher = len(liste)

        def weg(p: dict) -> bool:
            if p["typ"] != "nachkauf" or p.get("schluessel") != schluessel:
                return False
            return vor is None or datetime.fromisoformat(p["erstellt"]) < vor

        liste[:] = [p for p in liste if not weg(p)]
        if len(liste) != vorher:
            await self.stand.schreiben()

    async def faellige_entnehmen(self, jetzt: datetime | None = None) -> list[dict]:
        """Gibt fällige Einträge zurück und entfernt sie (vor dem Ausführen – so gibt es nichts doppelt)."""
        jetzt = jetzt or datetime.now(self.tz)
        liste = await self._liste()
        faellig = [p for p in liste if datetime.fromisoformat(p["wann"]) <= jetzt]
        if faellig:
            liste[:] = [p for p in liste if p not in faellig]
            await self.stand.schreiben()
        return faellig


class Verbrauch:
    """Merkt sich, wann etwas leer war, und lernt daraus, wie lange es bei euch hält."""

    def __init__(self, stand: Speicherstand):
        self.stand = stand

    async def _artikel(self) -> dict:
        return (await self.stand.lesen()).setdefault("artikel", {})

    @staticmethod
    def _auswerten(name: str, daten: list[str]) -> dict:
        tage = sorted(date.fromisoformat(d) for d in daten)
        abstaende = [(b - a).days for a, b in zip(tage, tage[1:]) if (b - a).days >= 2]
        info: dict = {"artikel": name, "zuletzt_leer": tage[-1].isoformat() if tage else None, "mal_leer": len(tage)}
        if abstaende:
            abstand = round(statistics.median(abstaende))
            info["haelt_etwa_tage"] = abstand
            info["naechstes_mal_leer"] = (tage[-1] + timedelta(days=abstand)).isoformat()
        return info

    async def notieren(self, artikel: str, heute: date | None = None) -> dict:
        heute = heute or date.today()
        alle = await self._artikel()
        s = artikel_schluessel(artikel)
        eintrag = alle.setdefault(s, {"name": artikel, "leer": []})
        if not eintrag["leer"] or eintrag["leer"][-1] != heute.isoformat():
            # zweimal am selben Tag oder im Abstand < 2 Tagen zählt nicht doppelt
            if not eintrag["leer"] or (heute - date.fromisoformat(eintrag["leer"][-1])).days >= 2:
                eintrag["leer"] = (eintrag["leer"] + [heute.isoformat()])[-12:]
                await self.stand.schreiben()
        return {"schluessel": s, **self._auswerten(eintrag["name"], eintrag["leer"])}

    async def uebersicht(self) -> list[dict]:
        """Nur Artikel, deren Rhythmus Theo schon kennt."""
        return [i for i in await self.alle() if "haelt_etwa_tage" in i]

    async def alle(self) -> list[dict]:
        """Alles, was Theo zum Verbrauch weiß – auch Artikel, die erst einmal leer waren."""
        alle = await self._artikel()
        infos = [self._auswerten(e["name"], e["leer"]) for e in alle.values() if e["leer"]]
        return sorted(infos, key=lambda i: (i.get("naechstes_mal_leer") or "9999", i["artikel"].casefold()))
