"""Natürliche Stimme für Theos Antworten (statt der Siri-Stimme).

Anbieter (ASSISTENT_STIMME):
- "edge"        kostenlos, ohne Konto: die neuronalen Stimmen der Microsoft-Edge-Vorlesefunktion.
                Inoffizieller Zugang: klingt gut, kann aber irgendwann wegfallen.
- "openai"      sehr natürlich, ca. 1–2 Cent pro Minute Sprache (OPENAI_API_KEY).
- "elevenlabs"  die natürlichsten Stimmen, Gratis-Kontingent ca. 10.000 Zeichen/Monat (ELEVENLABS_API_KEY).
- "aus"         keine eigene Stimme, Siri liest vor.
"""

from __future__ import annotations

import asyncio
import logging
import os
import secrets
import time

import httpx

log = logging.getLogger("assistent.stimme")

STANDARD_STIMMEN = {
    "edge": "de-DE-FlorianMultilingualNeural",
    "openai": "ash",
    "elevenlabs": "JBFqnCBsd6RMkjVDRZzb",
}
OPENAI_ANWEISUNG = (
    "Sprich Deutsch, warm, locker und souverän – wie ein charmanter persönlicher Assistent mit leichtem Humor. "
    "Natürliches Tempo, keine übertriebene Betonung."
)


class Stimme:
    def __init__(self, http: httpx.AsyncClient, anbieter: str = "edge", stimme: str = "", tempo: str = "+8%"):
        self.http = http
        self.anbieter = (anbieter or "aus").lower()
        self.stimme = stimme or STANDARD_STIMMEN.get(self.anbieter, "")
        self.tempo = tempo
        self._ablage: dict[str, tuple[float, bytes]] = {}

    @property
    def aktiv(self) -> bool:
        return self.anbieter in STANDARD_STIMMEN

    async def _edge(self, text: str) -> bytes:
        import edge_tts

        teile = []
        async for stueck in edge_tts.Communicate(text, self.stimme, rate=self.tempo).stream():
            if stueck["type"] == "audio":
                teile.append(stueck["data"])
        return b"".join(teile)

    async def _openai(self, text: str) -> bytes:
        r = await self.http.post(
            "https://api.openai.com/v1/audio/speech",
            headers={"Authorization": f"Bearer {os.environ.get('OPENAI_API_KEY', '')}"},
            json={"model": "gpt-4o-mini-tts", "voice": self.stimme, "input": text,
                  "instructions": OPENAI_ANWEISUNG, "response_format": "mp3"},
            timeout=20,
        )
        r.raise_for_status()
        return r.content

    async def _elevenlabs(self, text: str) -> bytes:
        r = await self.http.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{self.stimme}",
            params={"output_format": "mp3_44100_128"},
            headers={"xi-api-key": os.environ.get("ELEVENLABS_API_KEY", "")},
            json={"text": text, "model_id": "eleven_flash_v2_5", "language_code": "de"},
            timeout=20,
        )
        r.raise_for_status()
        return r.content

    async def sprechen(self, text: str, timeout: float = 8) -> bytes | None:
        """MP3 der Antwort oder None (dann liest Siri den Text)."""
        if not self.aktiv or not text.strip():
            return None
        funktion = {"edge": self._edge, "openai": self._openai, "elevenlabs": self._elevenlabs}[self.anbieter]
        try:
            daten = await asyncio.wait_for(funktion(text), timeout)
            return daten or None
        except Exception as e:  # Stimme ist Kür: nie die Antwort daran scheitern lassen
            log.warning("Stimme (%s) fehlgeschlagen: %s", self.anbieter, e)
            return None

    def ablegen(self, mp3: bytes) -> str:
        """Legt die Audiodatei kurz ab und gibt eine nicht erratbare ID zurück."""
        jetzt = time.time()
        for k in [k for k, (t, _) in self._ablage.items() if jetzt - t > 600]:
            del self._ablage[k]
        aid = secrets.token_urlsafe(18)
        self._ablage[aid] = (jetzt, mp3)
        return aid

    def holen(self, aid: str) -> bytes | None:
        eintrag = self._ablage.get(aid)
        return eintrag[1] if eintrag else None
