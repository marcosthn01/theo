"""Kleiner dauerhafter Speicher für Theos eigene Daten (Planer, Verbrauch).

Mit Google liegt alles im versteckten App-Ordner deines Google Drive („appDataFolder“): unsichtbar in
Drive, nur Theo kommt dran, und es übersteht jeden Neustart des Servers. Ohne Google: JSON-Dateien im
Daten-Ordner (bei Render nach einem Neustart weg).

Gelesen wird einmal, danach arbeitet Theo im Arbeitsspeicher und schreibt Änderungen sofort zurück.
"""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from typing import Protocol

from .google import GoogleClient

log = logging.getLogger("assistent.ablage")

DRIVE = "https://www.googleapis.com/drive/v3/files"
DRIVE_UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"


class Ablage(Protocol):
    async def laden(self, name: str) -> dict: ...
    async def speichern(self, name: str, daten: dict) -> None: ...


class DateiAblage:
    def __init__(self, ordner: str):
        self.ordner = Path(ordner)

    async def laden(self, name: str) -> dict:
        try:
            return json.loads((self.ordner / f"{name}.json").read_text("utf-8"))
        except (FileNotFoundError, ValueError):
            return {}

    async def speichern(self, name: str, daten: dict) -> None:
        self.ordner.mkdir(parents=True, exist_ok=True)
        (self.ordner / f"{name}.json").write_text(json.dumps(daten, ensure_ascii=False, indent=1), "utf-8")


class DriveAblage:
    def __init__(self, google: GoogleClient):
        self.g = google
        self._ids: dict[str, str] = {}

    async def _id(self, name: str) -> str | None:
        if name not in self._ids:
            daten = await self.g.anfrage(
                "GET", DRIVE, params={"spaces": "appDataFolder", "q": f"name = 'theo-{name}.json'", "fields": "files(id)"}
            )
            dateien = daten.get("files", [])
            if not dateien:
                return None
            self._ids[name] = dateien[0]["id"]
        return self._ids[name]

    async def laden(self, name: str) -> dict:
        fid = await self._id(name)
        if not fid:
            return {}
        token = await self.g._access_token()
        r = await self.g._http.get(f"{DRIVE}/{fid}", params={"alt": "media"}, headers={"Authorization": f"Bearer {token}"})
        if r.status_code >= 400:
            return {}
        try:
            return r.json()
        except ValueError:
            return {}

    async def speichern(self, name: str, daten: dict) -> None:
        inhalt = json.dumps(daten, ensure_ascii=False).encode()
        token = await self.g._access_token()
        kopf = {"Authorization": f"Bearer {token}"}
        fid = await self._id(name)
        if fid:
            r = await self.g._http.patch(f"{DRIVE_UPLOAD}/{fid}", params={"uploadType": "media"},
                                          content=inhalt, headers=kopf | {"Content-Type": "application/json"})
        else:
            grenze = "theo-grenze-7f3a"
            meta = json.dumps({"name": f"theo-{name}.json", "parents": ["appDataFolder"]})
            koerper = (f"--{grenze}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{meta}\r\n"
                       f"--{grenze}\r\nContent-Type: application/json\r\n\r\n").encode() + inhalt + f"\r\n--{grenze}--".encode()
            r = await self.g._http.post(DRIVE_UPLOAD, params={"uploadType": "multipart", "fields": "id"}, content=koerper,
                                         headers=kopf | {"Content-Type": f"multipart/related; boundary={grenze}"})
            if r.status_code < 400:
                self._ids[name] = r.json()["id"]
        if r.status_code >= 400:
            raise RuntimeError(f"Google Drive: {r.status_code} {r.text[:200]}")


class Speicherstand:
    """Ein JSON-Dokument, einmal geladen, danach im Speicher; Änderungen werden sofort zurückgeschrieben."""

    def __init__(self, ablage: Ablage, name: str):
        self.ablage = ablage
        self.name = name
        self._daten: dict | None = None
        self._lock = asyncio.Lock()

    async def lesen(self) -> dict:
        if self._daten is None:
            async with self._lock:
                if self._daten is None:
                    self._daten = await self.ablage.laden(self.name) or {}
        return self._daten

    async def schreiben(self) -> None:
        """Speichert zurück. Klappt das nicht (z. B. Google kurz weg), läuft Theo aus dem Arbeitsspeicher weiter."""
        if self._daten is not None:
            try:
                await self.ablage.speichern(self.name, self._daten)
            except Exception as e:
                log.warning("Konnte %s nicht speichern: %s", self.name, e)
