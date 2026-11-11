"""Autopilot: Theo arbeitet selbstständig im Hintergrund.

Alle paar Minuten (ASSISTENT_AUTONOM_MINUTEN) schaut Theo still nach, was neu ist – ungelesene Mails, neue oder
geänderte Termine der nächsten zwei Tage. Ist etwas dabei, entscheidet er wie ein persönlicher Assistent:
selbst erledigen, dir kurz Bescheid geben, im Notfall anrufen – oder ignorieren. Was er tut, schreibt er ins
Logbuch; daraus wird abends der Bericht (ASSISTENT_ABENDBERICHT, z. B. 20:30).

Ohne Neuigkeiten kostet ein Rundgang nichts (keine KI-Anfrage). Beim allerersten Rundgang merkt er sich nur den
Stand, damit nicht alte Mails auf einmal bearbeitet werden.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta
from typing import Awaitable, Callable
from zoneinfo import ZoneInfo

from .ablage import Speicherstand

log = logging.getLogger("assistent.autonom")

MAILFILTER = "in:inbox -category:promotions -category:social -category:forums"


class Autopilot:
    def __init__(self, assistent, stand: Speicherstand, melden: Callable[[str], Awaitable[bool]], zeitzone: str,
                 minuten: float = 15, abendbericht: str = "20:30", modus: str = "voll"):
        self.a = assistent
        self.w = assistent.werkzeuge
        self.stand = stand
        self.melden = melden
        self.tz = ZoneInfo(zeitzone)
        self.minuten = max(3.0, minuten)
        self.abendbericht = abendbericht.strip()
        self.modus = modus  # voll | melden | aus
        self._zuletzt = 0.0
        self._laeuft = False

    @property
    def aktiv(self) -> bool:
        return self.modus != "aus" and bool(self.w.postfaecher or self.w.kalender)

    # ------------------------------------------------------------------ Takt

    async def takt(self, sofort: bool = False) -> str | None:
        """Wird alle 30 s aufgerufen; arbeitet nur, wenn es wieder Zeit ist. Gibt den Logbuch-Eintrag zurück."""
        if not self.aktiv or self._laeuft or (not sofort and time.time() - self._zuletzt < self.minuten * 60):
            return None
        self._laeuft, self._zuletzt = True, time.time()
        try:
            eintrag = await self._rundgang()
            await self._abendbericht_faellig()
            return eintrag
        finally:
            self._laeuft = False

    async def _rundgang(self) -> str | None:
        daten = await self.stand.lesen()
        erstes_mal = "start" not in daten
        neu = await self._neuigkeiten(daten)
        if erstes_mal:
            daten["start"] = datetime.now(self.tz).isoformat(timespec="minutes")
            await self.stand.schreiben()
            log.info("Autopilot: Ausgangsstand gemerkt (%d Mails/Termine)", len(neu))
            return None
        await self.stand.schreiben()
        if not neu:
            return None
        auftrag = ("Selbstständiger Rundgang. Neu seit deinem letzten Blick:\n" + "\n".join(f"- {n}" for n in neu))
        if self.modus == "melden":
            auftrag += ("\n\nHeute nur beobachten: Antworte selbst auf keine Mail und trag nichts ein – melde Wichtiges "
                        "per push_senden und schreib den Rest ins Logbuch.")
        text, benutzt = await self.a.selbststaendig(auftrag)
        text = text.strip()
        if not text or text.upper().startswith("NICHTS"):
            return None
        await self.logbuch_schreiben(text, benutzt)
        return text

    async def _neuigkeiten(self, daten: dict) -> list[str]:
        neu: list[str] = []
        gesehen = daten.setdefault("mails", [])
        for name, p in self.w.postfaecher.items():
            try:
                gmail = type(p).__name__ == "GmailPostfach"
                mails = await p.suchen(text=MAILFILTER if gmail else "", nur_ungelesen=True, tage=2, anzahl=15)
            except Exception as e:
                log.info("Autopilot: Postfach %s nicht lesbar: %s", name, e)
                continue
            for m in mails:
                schluessel = f"{name}:{m['id']}"
                if schluessel in gesehen:
                    continue
                gesehen.append(schluessel)
                neu.append(f"Mail ({name}, id {m['id']}) von {m.get('von', '?')}: „{m.get('betreff', '')}“ – {m.get('vorschau', '')}")
        daten["mails"] = gesehen[-600:]

        if self.w.kalender:
            heute = datetime.now(self.tz).date()
            try:
                termine = await self.w.kalender.termine(heute.isoformat(), (heute + timedelta(days=2)).isoformat())
            except Exception as e:
                log.info("Autopilot: Kalender nicht lesbar: %s", e)
                termine = []
            bekannt = set(daten.get("termine", []))
            aktuell = []
            for t in termine:
                k = f"{t['id']}|{t['zeit']}|{t['titel']}"
                aktuell.append(k)
                if k not in bekannt and bekannt:
                    neu.append(f"Neuer oder geänderter Termin: {t['zeit']} {t['titel']}" + (f" ({t['ort']})" if t.get("ort") else ""))
            weg = [k for k in bekannt if k not in aktuell and k.count("|") >= 2]
            for k in weg[:5]:
                _, zeit, titel = k.split("|", 2)
                if zeit[3:13] in {f"{heute:%d.%m.%Y}", f"{heute + timedelta(days=1):%d.%m.%Y}"}:
                    neu.append(f"Termin abgesagt oder verschoben: {zeit} {titel}")
            daten["termine"] = aktuell
        return neu

    # ------------------------------------------------------------------ Logbuch & Abendbericht

    async def logbuch_schreiben(self, text: str, benutzt: list[str] | None = None) -> None:
        daten = await self.stand.lesen()
        buch = daten.setdefault("logbuch", [])
        buch.append({"zeit": datetime.now(self.tz).isoformat(timespec="minutes"), "text": text[:2000],
                     "werkzeuge": (benutzt or [])[:12]})
        grenze = (datetime.now(self.tz) - timedelta(days=7)).isoformat()
        daten["logbuch"] = [e for e in buch if e["zeit"] >= grenze][-200:]
        await self.stand.schreiben()

    async def logbuch(self, tage: int = 1) -> list[dict]:
        daten = await self.stand.lesen()
        ab = (datetime.now(self.tz) - timedelta(days=tage - 1)).date().isoformat()
        return [e for e in daten.get("logbuch", []) if e["zeit"][:10] >= ab]

    async def _abendbericht_faellig(self) -> None:
        if not self.abendbericht:
            return
        jetzt = datetime.now(self.tz)
        try:
            stunde, minute = (int(x) for x in self.abendbericht.split(":"))
        except ValueError:
            return
        daten = await self.stand.lesen()
        if jetzt.hour * 60 + jetzt.minute < stunde * 60 + minute or daten.get("bericht_am") == jetzt.date().isoformat():
            return
        if jetzt.hour * 60 + jetzt.minute > stunde * 60 + minute + 180:  # Server schlief: zu spät, nicht nachts nachholen
            daten["bericht_am"] = jetzt.date().isoformat()
            await self.stand.schreiben()
            return
        daten["bericht_am"] = jetzt.date().isoformat()
        await self.stand.schreiben()
        await self.melden(await self.bericht())

    async def bericht(self) -> str:
        eintraege = await self.logbuch(1)
        buch = "\n".join(f"[{e['zeit'][11:16]}] {e['text']}" for e in eintraege) or "(heute keine Einträge)"
        auftrag = (
            "Schreib meinen Abendbericht als Mitteilung zum Lesen. Grundlage ist dein Logbuch von heute:\n"
            f"{buch}\n\nAufbau: ein lockerer Einstiegssatz; dann „Erledigt:“ mit den wichtigsten ✓-Punkten; dann "
            "„Wartet auf dich:“ (nur wenn es etwas gibt); dann „Morgen:“ – schau dafür in den Kalender und die fälligen "
            "Aufgaben. Höchstens 10 kurze Zeilen, keine Floskeln. Antworte nur mit dem Bericht."
        )
        text, _ = await self.a.selbststaendig(auftrag, kanal="Abendbericht")
        return text if text and not text.upper().startswith("NICHTS") else "Ruhiger Tag – nichts, worum du dich kümmern musst. 🌙"
