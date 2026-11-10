"""Theo lernt mit: nach jeder Runde schaut er im Hintergrund, was er sich dauerhaft merken sollte.

Das läuft nach der Antwort (du wartest nicht darauf) mit dem kleinen Modell und kostet pro Runde
Bruchteile eines Cents. Gespeichert wird im normalen Gedächtnis, das du in der Theo-App ansehen und
aufräumen kannst.
"""

from __future__ import annotations

import json
import logging

import anthropic

log = logging.getLogger("assistent.lernen")

ARTEN = {"regel": "Regel", "fakt": "Fakt", "person": "Person", "gewohnheit": "Gewohnheit"}


def mit_art(art: str, text: str) -> str:
    text = text.strip()
    praefix = ARTEN.get(art)
    if not praefix or text.lower().startswith(praefix.lower() + ":"):
        return text
    return f"{praefix}: {text}"


def art_von(text: str) -> tuple[str, str]:
    for art, praefix in ARTEN.items():
        if text.startswith(praefix + ":"):
            return art, text[len(praefix) + 1:].strip()
    return "fakt", text


SYSTEM = """Du bist das Langzeitgedächtnis von Theo, dem persönlichen Assistenten von {name}. Lies den \
letzten Gesprächsausschnitt und entscheide, ob Theo sich etwas DAUERHAFT merken sollte, um {name} \
künftig besser und schneller zu helfen – wie ein guter Mitarbeiter, der seinen Chef jede Woche besser kennt.

Arten:
- regel: Korrekturen und Vorlieben, wie Dinge erledigt werden sollen. Typisch nach „nee“, „lieber“, \
„immer“, „nie“, „mach das so“. Beispiele: „Nachrichten an Jenny immer mit Herz-Emoji“, „Drogerie-Sachen \
kommen auf die Rossmann-Liste, nicht DM“, „Termine immer mit Erinnerung 30 Minuten vorher“.
- fakt: stabile Fakten über {name} (Arbeit, Wohnort, Auto, Größen, Allergien, Abos, Geräte).
- person: wichtige Menschen und wie {name} sie nennt („Schatz ist Jenny, seine Freundin“).
- gewohnheit: wiederkehrende Muster („kauft samstags bei Rewe ein“, „trainiert meist abends“).

Nur Neues und Konkretes, das auch nächsten Monat noch gilt. Nichts Einmaliges (einzelne Termine, \
einzelne Einkäufe, das heutige Wetter) und nichts, was schon im Gedächtnis steht. Ist ein bestehender \
Eintrag überholt oder widerspricht dem Neuen, nenne seine id unter „veraltet“ und schreibe die neue \
Fassung unter „lernen“. Meistens ist die richtige Antwort: nichts (zwei leere Listen). Jeder Eintrag \
ist ein kurzer, eigenständiger deutscher Satz ohne Datum."""

SCHEMA = {
    "type": "object",
    "properties": {
        "lernen": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"art": {"type": "string", "enum": list(ARTEN)}, "text": {"type": "string"}},
                "required": ["art", "text"],
                "additionalProperties": False,
            },
        },
        "veraltet": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["lernen", "veraltet"],
    "additionalProperties": False,
}


class Lerner:
    def __init__(self, client: anthropic.AsyncAnthropic, model: str, gedaechtnis, nutzername: str = ""):
        self.client = client
        self.model = model
        self.gedaechtnis = gedaechtnis
        self.name = nutzername or "dem Nutzer"

    async def nach_runde(self, protokoll: list[str]) -> dict:
        """Wertet die letzten Runden aus und schreibt Gelerntes ins Gedächtnis. Gibt zurück, was sich änderte."""
        if not protokoll:
            return {"lernen": [], "veraltet": []}
        bisher = await self.gedaechtnis.alle()
        bekannt = "\n".join(f"({e['id']}) {e['text']}" for e in bisher) or "(noch leer)"
        resp = await self.client.messages.create(
            model=self.model,
            max_tokens=4000,
            system=SYSTEM.format(name=self.name),
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
            messages=[{"role": "user", "content": f"Gedächtnis bisher:\n{bekannt}\n\nLetzte Runden:\n" + "\n".join(protokoll)}],
        )
        if resp.stop_reason not in ("end_turn", "stop_sequence"):
            return {"lernen": [], "veraltet": []}
        roh = next((b.text for b in resp.content if b.type == "text"), "{}")
        try:
            ergebnis = json.loads(roh)
        except ValueError:
            return {"lernen": [], "veraltet": []}
        ids = {e["id"] for e in bisher}
        texte = {e["text"].casefold() for e in bisher}
        veraltet = [i for i in ergebnis.get("veraltet", []) if i in ids][:3]
        for eid in veraltet:
            await self.gedaechtnis.vergessen(eid)
        neu = []
        for eintrag in ergebnis.get("lernen", [])[:3]:
            text = mit_art(eintrag.get("art", "fakt"), str(eintrag.get("text", "")))
            if len(text) > 6 and text.casefold() not in texte:
                await self.gedaechtnis.merken(text)
                neu.append(text)
        if neu or veraltet:
            log.info("Gelernt: %d neu, %d ersetzt", len(neu), len(veraltet))
        return {"lernen": neu, "veraltet": veraltet}
