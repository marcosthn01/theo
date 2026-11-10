"""Anbindung an die Puls-App (github.com/marcosthn01/puls).

Puls legt bei jedem Abruf eine kleine verschlüsselte Datei für das iPhone-Widget auf seine Seite:
Recovery, Schlaf, Strain, HRV, Ruhepuls, Training heute, Woche, Infekt-Stufe. Theo liest dieselbe Datei
mit demselben Verfahren (siehe app/widget.js in Puls) – an Puls muss nichts geändert werden.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json

import httpx

ZONEN = {"green": "grün (bereit für Belastung)", "yellow": "gelb (mittel)", "red": "rot (Erholung nötig)"}


class PulsFehler(RuntimeError):
    pass


def _hm(key: bytes, data: bytes) -> bytes:
    return hmac.new(key, data, hashlib.sha256).digest()


def dateiname(passwort: str) -> str:
    return "w-" + _hm(passwort.encode(), b"puls-widget-v1").hex()[:24] + ".json"


def entschluesseln(box: dict, passwort: str) -> dict:
    key = _hm(passwort.encode(), b"puls-widget-key-v1")
    iv, ct, mac = (base64.b64decode(box[k]) for k in ("iv", "ct", "mac"))
    if not hmac.compare_digest(_hm(key, iv + ct), mac):
        raise PulsFehler("Puls-Daten passen nicht zum Passwort (PULS_PASSWORT prüfen).")
    pt = bytearray(len(ct))
    for blk in range(0, (len(ct) + 31) // 32):
        ks = _hm(key, iv + blk.to_bytes(4, "big"))
        for j in range(32):
            i = blk * 32 + j
            if i >= len(ct):
                break
            pt[i] = ct[i] ^ ks[j]
    return json.loads(pt.decode("utf-8"))


def _min_zu_text(m) -> str | None:
    if m is None:
        return None
    return f"{int(m) // 60}:{int(m) % 60:02d} h"


def zusammenfassen(d: dict) -> dict:
    """Macht aus den Widget-Kennzahlen etwas, das Claude gut vorlesen kann."""
    out: dict = {"stand": d.get("at") or d.get("date"), "tag": d.get("date")}
    if d.get("recovery") is not None:
        out["recovery"] = f"{d['recovery']} % – {ZONEN.get(d.get('zone'), d.get('zone') or '')}".strip(" –")
        if d.get("recY") is not None:
            out["recovery_gestern"] = f"{d['recY']} %"
    if d.get("sleep") is not None:
        out["schlaf"] = f"{d['sleep']} % des Bedarfs ({_min_zu_text(d.get('sleepMin'))} von {_min_zu_text(d.get('needMin'))})"
    if d.get("strain") is not None:
        ziel = d.get("target")
        out["strain"] = f"{d['strain']}" + (f" (Tagesziel {ziel[0]}–{ziel[1]})" if ziel else "")
    if d.get("hrv") is not None:
        out["hrv"] = f"{d['hrv']} ms (normal {d.get('hrvBase')} ms)"
    if d.get("rhr") is not None:
        out["ruhepuls"] = f"{d['rhr']} (normal {d.get('rhrBase')})"
    if d.get("steps") is not None:
        out["schritte"] = f"{d['steps']} von {d.get('stepGoal')}"
    if d.get("bb") is not None:
        out["body_battery"] = d["bb"]
    if d.get("stress") is not None:
        out["stress"] = d["stress"]
    if d.get("plan"):
        p = d["plan"]
        out["training_heute"] = " – ".join(x for x in (p.get("title"), p.get("sub")) if x)
    if d.get("ill", {}).get("level"):
        out["infekt_warnung"] = d["ill"].get("label")
    if d.get("bed"):
        out["schlafenszeit_empfohlen"] = d["bed"]
    if d.get("week"):
        out["woche"] = d["week"] + (f" (Vorwoche {d['wkPrev']})" if d.get("wkPrev") is not None else "")
    return out


class Puls:
    def __init__(self, http: httpx.AsyncClient, url: str, passwort: str):
        self.http = http
        self.url = url.rstrip("/") + "/" + dateiname(passwort)
        self.passwort = passwort

    async def _roh(self) -> dict:
        r = await self.http.get(self.url, timeout=15, headers={"Cache-Control": "no-cache"})
        if r.status_code == 404:
            raise PulsFehler("Puls-Datei nicht gefunden – PULS_URL/PULS_PASSWORT prüfen oder Puls einmal öffnen.")
        if r.status_code >= 400:
            raise PulsFehler(f"Puls nicht erreichbar ({r.status_code}).")
        return entschluesseln(r.json(), self.passwort)

    async def heute(self) -> dict:
        return zusammenfassen(await self._roh())

    async def kennzahlen(self) -> dict:
        """Zahlen für die App (Ringe & Kacheln) plus die lesbare Zusammenfassung."""
        d = await self._roh()
        plan = d.get("plan") or {}
        return {
            "recovery": d.get("recovery"), "zone": d.get("zone"), "schlaf": d.get("sleep"),
            "schlaf_min": d.get("sleepMin"), "bedarf_min": d.get("needMin"), "strain": d.get("strain"),
            "ziel": d.get("target"), "hrv": d.get("hrv"), "hrv_normal": d.get("hrvBase"), "ruhepuls": d.get("rhr"),
            "ruhepuls_normal": d.get("rhrBase"), "schritte": d.get("steps"), "schritt_ziel": d.get("stepGoal"),
            "body_battery": d.get("bb"), "training": " – ".join(x for x in (plan.get("title"), plan.get("sub")) if x),
            "infekt": (d.get("ill") or {}).get("label") if (d.get("ill") or {}).get("level") else "",
            "schlafenszeit": d.get("bed") or "", "text": zusammenfassen(d),
        }
