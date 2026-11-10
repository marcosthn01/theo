"""Schreibstil lernen: aus einem exportierten WhatsApp-Chat, wie du mit einer Person schreibst.

WhatsApp → Chat → Name oben → „Chat exportieren“ → „Ohne Medien“ → in Dateien sichern, dann in der Theo-App
hochladen. Theo schickt einmal einen Ausschnitt (die letzten Nachrichten) an Claude, merkt sich nur die
Zusammenfassung plus ein paar typische Nachrichten von dir – der Chat selbst wird nicht gespeichert.
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from collections import Counter

import anthropic

from .lernen import mit_art

ZEILE = [
    # iOS:  [10.11.26, 14:03:22] Jenny: Hallo
    re.compile(r"^‎?\[(\d{1,2}[./]\d{1,2}[./]\d{2,4}),? (\d{1,2}:\d{2})(?::\d{2})?\] ([^:]{1,60}): (.*)$"),
    # Android: 10.11.26, 14:03 - Jenny: Hallo
    re.compile(r"^‎?(\d{1,2}[./]\d{1,2}[./]\d{2,4}),? (\d{1,2}:\d{2}) - ([^:]{1,60}): (.*)$"),
]
UNWICHTIG = ("weggelassen", "omitted", "Medien ausgelassen", "Diese Nachricht wurde gelöscht",
             "This message was deleted", "Nachrichten und Anrufe sind Ende-zu-Ende", "<Media omitted>")

SCHEMA = {
    "type": "object",
    "properties": {"stil": {"type": "string"}, "beispiele": {"type": "array", "items": {"type": "string"}}},
    "required": ["stil", "beispiele"],
    "additionalProperties": False,
}


def text_aus_export(roh: bytes) -> str:
    if roh[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(roh)) as z:
            name = next((n for n in z.namelist() if n.endswith(".txt")), None)
            if not name:
                raise ValueError("Im ZIP ist kein Chat (.txt).")
            roh = z.read(name)
    return roh.decode("utf-8-sig", "replace").replace("\r\n", "\n")


def nachrichten(text: str) -> list[tuple[str, str]]:
    out: list[list[str]] = []
    for zeile in text.split("\n"):
        zeile = zeile.replace(" ", " ").rstrip()
        for muster in ZEILE:
            m = muster.match(zeile)
            if m:
                out.append([m.group(3).strip("‎ ").strip(), m.group(4)])
                break
        else:
            if out and zeile:
                out[-1][1] += "\n" + zeile  # mehrzeilige Nachricht
    return [(a, t.strip()) for a, t in out if t.strip() and not any(u in t for u in UNWICHTIG)]


def wer_bin_ich(liste: list[tuple[str, str]], kontakt: str, ich: str = "") -> tuple[str, str]:
    """Findet heraus, welcher Absender du bist und welcher die andere Person."""
    absender = [a for a, _ in Counter(a for a, _ in liste).most_common(2)]
    if len(absender) < 2:
        raise ValueError("Im Chat schreiben nicht zwei Personen – bitte einen Einzelchat exportieren.")
    k, i = kontakt.casefold().strip(), ich.casefold().strip()
    for a, b in (absender, absender[::-1]):
        if i and i in a.casefold():
            return a, b
        if k and k in b.casefold() and k not in a.casefold():
            return a, b
    raise ValueError(f"Wer bist du im Chat – „{absender[0]}“ oder „{absender[1]}“? Bitte bei „Dein Name im Chat“ eintragen.")


SYSTEM = """Du analysierst, wie {ich} mit {kontakt} auf WhatsApp schreibt, damit ein Assistent künftig \
Nachrichten an {kontakt} genau in diesem Ton formulieren kann. Beschreibe in 2–4 knappen Sätzen auf Deutsch: \
Anrede und Kosenamen, typische Länge, Groß-/Kleinschreibung, Satzzeichen, welche Emojis wie oft, typische \
Wörter, Grüße und Abkürzungen, Dialekt/Slang, wie liebevoll oder sachlich. Dann 5 typische, kurze \
Nachrichten von {ich} wörtlich aus dem Chat (nichts Intimes oder Sensibles, keine Adressen, Zahlen oder Namen \
Dritter)."""


async def stil_lernen(client: anthropic.AsyncAnthropic, model: str, roh: bytes, kontakt: str, ich: str = "") -> dict:
    liste = nachrichten(text_aus_export(roh))
    if len(liste) < 10:
        raise ValueError("Zu wenige Nachrichten gefunden – ist das ein WhatsApp-Export?")
    ich_name, du_name = wer_bin_ich(liste, kontakt, ich)
    ausschnitt, laenge = [], 0
    for a, t in reversed(liste[-400:]):
        zeile = f"{'ICH' if a == ich_name else kontakt}: {t[:300]}"
        if laenge + len(zeile) > 14000:
            break
        ausschnitt.append(zeile)
        laenge += len(zeile)
    resp = await client.messages.create(
        model=model,
        max_tokens=4000,
        system=SYSTEM.format(ich="ICH", kontakt=kontakt),
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": "Chatverlauf (älteste zuerst):\n" + "\n".join(reversed(ausschnitt))}],
    )
    if resp.stop_reason not in ("end_turn", "stop_sequence"):
        raise ValueError("Die Analyse hat nicht geklappt – bitte nochmal versuchen.")
    daten = json.loads(next(b.text for b in resp.content if b.type == "text"))
    beispiele = [b.strip() for b in daten.get("beispiele", []) if b.strip()][:5]
    eintrag = mit_art("person", f"Schreibstil mit {kontakt}: {daten['stil'].strip()}"
                      + (" Typisch: " + " · ".join(f"„{b}“" for b in beispiele) if beispiele else ""))
    return {"kontakt": kontakt, "ich_im_chat": ich_name, "anzahl": len(liste), "eintrag": eintrag,
            "stil": daten["stil"].strip(), "beispiele": beispiele}
