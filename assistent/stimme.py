"""Natürliche Stimme für Theos Antworten (statt der Siri-Stimme).

ASSISTENT_STIMME:
- "auto" (Standard)  nimmt die beste eingerichtete Stimme und fällt bei Problemen automatisch zurück:
                     Google (falls GOOGLE_TTS_KEY) → OpenAI → ElevenLabs → Edge → Siri.
- "google"           Googles „Chirp 3 HD“-Stimmen: sehr menschlich, 1 Mio. Zeichen im Monat gratis.
                     Theo hört genau dort auf und nimmt dann die nächste Stimme – bleibt also gratis.
- "openai"           die Stimmen aus dem ChatGPT-Sprachmodus, sehr menschlich, ca. 1–2 € im Monat.
- "elevenlabs"       ebenfalls sehr menschlich, kleines Gratis-Kontingent.
- "edge"             kostenlos ohne Konto (Microsoft-Edge-Vorlesestimmen), gut, aber hörbar „Vorlesestimme“.
- "aus"              Siri liest vor.
"""

from __future__ import annotations

import asyncio
import base64
import logging
from datetime import datetime
from zoneinfo import ZoneInfo
import secrets
import time

import httpx

log = logging.getLogger("assistent.stimme")

ANBIETER = ("google", "openai", "elevenlabs", "edge")
STANDARD = {"google": "de-DE-Chirp3-HD-Charon", "openai": "ash", "elevenlabs": "JBFqnCBsd6RMkjVDRZzb",
            "edge": "de-DE-FlorianMultilingualNeural"}
GOOGLE_FREI_ZEICHEN = 1_000_000  # Gratis-Kontingent von Google pro Monat


def _google_monat() -> str:
    # Google rechnet Kontingente nach US-Westküstenzeit ab – der Zählmonat beginnt deshalb zur selben Zeit.
    return datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%Y-%m")

# Zum Probehören auf der Übersichtsseite
AUSWAHL = {
    "google": [(f"de-DE-Chirp3-HD-{n}", f"{n} – {b}") for n, b in (
        ("Charon", "männlich, ruhig"), ("Fenrir", "männlich, lebhaft"), ("Orus", "männlich, tief"),
        ("Puck", "männlich, locker"), ("Iapetus", "männlich, klar"), ("Enceladus", "männlich, weich"),
        ("Aoede", "weiblich, warm"), ("Kore", "weiblich, klar"), ("Leda", "weiblich, jung"), ("Zephyr", "weiblich, hell"))],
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
                 elevenlabs_key: str = "", google_key: str = "", stimmen: dict[str, str] | None = None,
                 tempo: str = "+8%", zaehler=None, google_grenze: int = GOOGLE_FREI_ZEICHEN):
        self.http = http
        self.google_key = google_key
        self.zaehler = zaehler  # Speicherstand für den Google-Zeichenzähler
        self.google_grenze = google_grenze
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
        return {"google": bool(self.google_key), "openai": bool(self.openai_key),
                "elevenlabs": bool(self.elevenlabs_key), "edge": True}.get(anbieter, False)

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

    async def _google_frei(self, zeichen: int) -> bool:
        """Zählt die Zeichen des Monats mit; über dem Gratis-Kontingent wird Google ausgelassen."""
        if self.zaehler is None:
            return True
        daten = await self.zaehler.lesen()
        monat = _google_monat()
        if daten.get("monat") != monat:
            daten.clear()
            daten.update({"monat": monat, "zeichen": 0})
        if daten["zeichen"] + zeichen > self.google_grenze:
            return False
        daten["zeichen"] += zeichen
        await self.zaehler.schreiben()
        return True

    async def google_verbrauch(self) -> dict:
        """Wie viel vom Gratis-Kontingent diesen Monat verbraucht ist (für die Übersicht)."""
        if self.zaehler is None:
            return {"zeichen": 0, "grenze": self.google_grenze}
        daten = await self.zaehler.lesen()
        zeichen = daten.get("zeichen", 0) if daten.get("monat") == _google_monat() else 0
        return {"zeichen": zeichen, "grenze": self.google_grenze}

    async def _google(self, text: str, stimme: str) -> bytes:
        if not await self._google_frei(len(text)):
            raise RuntimeError("Gratis-Kontingent für diesen Monat aufgebraucht")
        sprache = "-".join(stimme.split("-")[:2]) or "de-DE"
        r = await self.http.post(
            "https://texttospeech.googleapis.com/v1/text:synthesize",
            headers={"X-Goog-Api-Key": self.google_key},
            json={"input": {"text": text}, "voice": {"languageCode": sprache, "name": stimme},
                  "audioConfig": {"audioEncoding": "MP3"}},
            timeout=20,
        )
        r.raise_for_status()
        return base64.b64decode(r.json()["audioContent"])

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
        funktion = {"google": self._google, "openai": self._openai, "elevenlabs": self._elevenlabs, "edge": self._edge}[anbieter]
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
