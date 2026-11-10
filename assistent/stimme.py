"""Natürliche Stimme für Theos Antworten (statt der Siri-Stimme).

ASSISTENT_STIMME:
- "auto" (Standard)  nimmt die beste eingerichtete Stimme und fällt bei Problemen automatisch zurück:
                     OpenAI (falls OPENAI_API_KEY) → ElevenLabs (falls ELEVENLABS_API_KEY) → Edge → Siri.
- "openai"           die Stimmen aus dem ChatGPT-Sprachmodus, sehr menschlich, ca. 1–2 € im Monat.
- "elevenlabs"       ebenfalls sehr menschlich, kleines Gratis-Kontingent.
- "edge"             kostenlos ohne Konto (Microsoft-Edge-Vorlesestimmen), gut, aber hörbar „Vorlesestimme“.
- "aus"              Siri liest vor.
"""

from __future__ import annotations

import asyncio
import logging
import secrets
import time

import httpx

log = logging.getLogger("assistent.stimme")

ANBIETER = ("openai", "elevenlabs", "edge")
STANDARD = {"openai": "ash", "elevenlabs": "JBFqnCBsd6RMkjVDRZzb", "edge": "de-DE-FlorianMultilingualNeural"}

# Zum Probehören auf der Übersichtsseite
AUSWAHL = {
    "openai": [("ash", "männlich, locker"), ("ballad", "männlich, warm"), ("verse", "männlich, lebhaft"),
               ("onyx", "männlich, tief"), ("echo", "männlich, ruhig"), ("cedar", "männlich, natürlich (neu)"),
               ("coral", "weiblich, freundlich"), ("sage", "weiblich, ruhig"), ("nova", "weiblich, hell"),
               ("marin", "weiblich, natürlich (neu)")],
    "elevenlabs": [("JBFqnCBsd6RMkjVDRZzb", "George – männlich, warm"), ("nPczCjzI2devNBz1zQrb", "Brian – männlich, tief"),
                   ("onwK4e9ZLuTAKqWW03F9", "Daniel – männlich, ruhig"), ("EXAVITQu4vr4xnSDxMaL", "Sarah – weiblich")],
    "edge": [("de-DE-FlorianMultilingualNeural", "Florian – männlich"), ("de-DE-ConradNeural", "Conrad – männlich"),
             ("de-DE-KillianNeural", "Killian – männlich"), ("en-US-AndrewMultilingualNeural", "Andrew – männlich, mit Akzent"),
             ("de-DE-SeraphinaMultilingualNeural", "Seraphina – weiblich"), ("de-DE-KatjaNeural", "Katja – weiblich")],
}

OPENAI_ANWEISUNG = (
    "Du bist Theo, ein persönlicher Assistent. Sprich Deutsch wie ein echter Mensch im Gespräch: warm, "
    "locker, souverän, mit natürlichem Tempo und leichtem Lächeln in der Stimme. Kein Vorlese-Ton."
)


class Stimme:
    def __init__(self, http: httpx.AsyncClient | None, anbieter: str = "auto", *, openai_key: str = "",
                 elevenlabs_key: str = "", stimmen: dict[str, str] | None = None, tempo: str = "+8%"):
        self.http = http
        self.openai_key = openai_key
        self.elevenlabs_key = elevenlabs_key
        self.stimmen = {**STANDARD, **{k: v for k, v in (stimmen or {}).items() if v}}
        self.tempo = tempo
        anbieter = (anbieter or "auto").lower()
        if anbieter == "aus":
            self.reihenfolge: list[str] = []
        else:
            verfuegbar = [a for a in ANBIETER if self.hat_zugang(a)]
            # gewünschter Anbieter zuerst, dann die übrigen als Rückfall
            self.reihenfolge = ([anbieter] if anbieter in verfuegbar else []) + [a for a in verfuegbar if a != anbieter]
        self._ablage: dict[str, tuple[float, bytes]] = {}

    def hat_zugang(self, anbieter: str) -> bool:
        return {"openai": bool(self.openai_key), "elevenlabs": bool(self.elevenlabs_key), "edge": True}.get(anbieter, False)

    @property
    def aktiv(self) -> bool:
        return bool(self.reihenfolge)

    @property
    def haupt(self) -> str:
        return self.reihenfolge[0] if self.reihenfolge else "aus"

    async def _edge(self, text: str, stimme: str) -> bytes:
        import edge_tts

        teile = []
        async for stueck in edge_tts.Communicate(text, stimme, rate=self.tempo).stream():
            if stueck["type"] == "audio":
                teile.append(stueck["data"])
        return b"".join(teile)

    async def _openai(self, text: str, stimme: str) -> bytes:
        r = await self.http.post(
            "https://api.openai.com/v1/audio/speech",
            headers={"Authorization": f"Bearer {self.openai_key}"},
            json={"model": "gpt-4o-mini-tts", "voice": stimme, "input": text,
                  "instructions": OPENAI_ANWEISUNG, "response_format": "mp3"},
            timeout=20,
        )
        r.raise_for_status()
        return r.content

    async def _elevenlabs(self, text: str, stimme: str) -> bytes:
        r = await self.http.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{stimme}",
            params={"output_format": "mp3_44100_128"},
            headers={"xi-api-key": self.elevenlabs_key},
            json={"text": text, "model_id": "eleven_flash_v2_5", "language_code": "de"},
            timeout=20,
        )
        r.raise_for_status()
        return r.content

    async def einzeln(self, anbieter: str, text: str, stimme: str = "", timeout: float = 8) -> bytes | None:
        if anbieter not in ANBIETER or not self.hat_zugang(anbieter) or not text.strip():
            return None
        funktion = {"openai": self._openai, "elevenlabs": self._elevenlabs, "edge": self._edge}[anbieter]
        try:
            return await asyncio.wait_for(funktion(text, stimme or self.stimmen[anbieter]), timeout) or None
        except Exception as e:  # Stimme ist Kür: nie die Antwort daran scheitern lassen
            log.warning("Stimme %s fehlgeschlagen: %s", anbieter, e)
            return None

    async def sprechen(self, text: str, timeout: float = 8) -> bytes | None:
        """MP3 der Antwort mit der besten funktionierenden Stimme – oder None (dann liest Siri)."""
        for anbieter in self.reihenfolge:
            mp3 = await self.einzeln(anbieter, text, timeout=timeout)
            if mp3:
                return mp3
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
