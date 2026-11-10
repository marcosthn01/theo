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
- person: wichtige Menschen und wie {name} sie nennt („Schatz ist Jenny, seine Freundin“) – und wie er \
mit ihnen schreibt. Achte besonders auf Nachrichten, die Theo verschickt hat (nachricht_senden), auf \
Formulierungen, die {name} selbst diktiert, und auf seine Korrekturen dazu. Halte das als EINEN Eintrag pro \
Person fest: „Schreibstil mit Jenny: nennt sie Maus, schreibt klein, kurz, gern ❤️“ – und ergänze ihn, \
indem du den alten Eintrag unter „veraltet“ nennst und die erweiterte Fassung neu schreibst.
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


MAILSTIL_SYSTEM = """Du lernst, wie {name} E-Mails schreibt, damit sein Assistent künftig Mails in seinem \
Stil formulieren kann. Unten stehen Ausschnitte aus seinen gesendeten Mails. Beschreibe knapp auf Deutsch: \
Du/Sie und wann, typische Anreden, Grußformeln, Signatur (wörtlich, ohne Telefonnummern), Länge und Ton. \
Gib außerdem bis zu 5 Menschen an, mit denen er erkennbar oft und vertraut schreibt, mit ihrer Rolle \
(z. B. „Thomas – Kollege“), aber nur wenn das klar aus den Mails hervorgeht. Nichts Sensibles."""

MAILSTIL_SCHEMA = {
    "type": "object",
    "properties": {
        "stil": {"type": "string"},
        "menschen": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["stil", "menschen"],
    "additionalProperties": False,
}


async def mailstil_lernen(client: anthropic.AsyncAnthropic, model: str, postfach, gedaechtnis, name: str) -> list[str]:
    """Einmalig und von selbst: liest die letzten gesendeten Mails und merkt sich den Schreibstil."""
    gesendet = await postfach.suchen(text="in:sent", tage=365, anzahl=20)
    auszuege = []
    for m in gesendet[:20]:
        try:
            mail = await postfach.lesen(m["id"])
        except Exception:
            continue
        text = mail.get("text", "")
        # zitierte Antworten abschneiden
        for marke in ("\nAm ", "\nOn ", "\n-----", "\n>", "\nVon:"):
            if marke in text:
                text = text.split(marke)[0]
        if len(text.strip()) > 30:
            auszuege.append(f"An: {mail.get('an', '')}\nBetreff: {mail.get('betreff', '')}\n{text.strip()[:700]}")
    if len(auszuege) < 3:
        return []
    resp = await client.messages.create(
        model=model,
        max_tokens=4000,
        system=MAILSTIL_SYSTEM.format(name=name or "der Nutzer"),
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": MAILSTIL_SCHEMA}},
        messages=[{"role": "user", "content": "\n\n---\n\n".join(auszuege)}],
    )
    if resp.stop_reason not in ("end_turn", "stop_sequence"):
        return []
    daten = json.loads(next(b.text for b in resp.content if b.type == "text"))
    neu = [mit_art("regel", f"E-Mail-Stil: {daten['stil'].strip()}")]
    neu += [mit_art("person", m.strip()) for m in daten.get("menschen", [])[:5] if m.strip()]
    for eintrag in neu:
        await gedaechtnis.merken(eintrag)
    return neu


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
