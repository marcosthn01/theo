"""Werkzeuge, die Claude benutzen darf, und ihre Ausführung."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Awaitable, Callable, Protocol
from zoneinfo import ZoneInfo

from .einkauf import Einkauf, listenname
from .lernen import ARTEN, mit_art
from .planer import WIEDERHOLUNGEN, Planer, Verbrauch, artikel_schluessel
from .google import Aufgaben, Kalender, Kontakte
from .puls import Puls
from .unterwegs import Unterwegs

# Modelle, die die neuen Web-Werkzeuge (mit dynamischer Filterung) kennen.
_NEUE_WEBTOOLS = ("claude-fable", "claude-mythos", "claude-opus-5", "claude-opus-4-8", "claude-opus-4-7",
                  "claude-opus-4-6", "claude-sonnet-5", "claude-sonnet-4-6")


class Postfach(Protocol):
    name: str

    async def adresse(self) -> str: ...
    async def suchen(self, von="", betreff="", text="", nur_ungelesen=False, tage=0, anzahl=8) -> list[dict]: ...
    async def lesen(self, mail_id: str) -> dict: ...
    async def senden(self, an: str, betreff: str, text: str, antwort_auf: str = "") -> None: ...
    async def antwort_ziel(self, mail_id: str) -> tuple[str, str]: ...
    async def markieren(self, mail_id: str, gelesen: bool | None = None, archivieren: bool = False) -> None: ...


class Gedaechtnis(Protocol):
    async def alle(self) -> list[dict]: ...
    async def merken(self, text: str) -> str: ...
    async def vergessen(self, eid: str) -> None: ...


@dataclass
class Vorhaben:
    """Etwas, das erst nach ausdrücklicher Zustimmung passiert (Mail senden, Termin löschen)."""

    beschreibung: str
    ausfuehren: Callable[[], Awaitable[str]]
    runde: int  # in welcher Nutzer-Runde es vorbereitet wurde


class ToolFehler(Exception):
    pass


def _obj(props: dict, required: list[str] | None = None) -> dict:
    schema: dict = {"type": "object", "properties": props}
    if required:
        schema["required"] = required
    return schema


S = {"type": "string"}
DATUM = {"type": "string", "description": "YYYY-MM-DD oder YYYY-MM-DDTHH:MM (Ortszeit)"}
ORT = {"type": "string", "description": "Adresse, Ort oder 'lat,lon'. Leer = Zuhause/Heimatstadt bzw. aktueller Standort aus der Nachricht"}


def _json(daten: Any) -> str:
    return json.dumps(daten, ensure_ascii=False)


class Werkzeuge:
    def __init__(
        self,
        kalender: Kalender | None = None,
        postfaecher: list[Postfach] | None = None,
        aufgaben: Aufgaben | None = None,
        kontakte: Kontakte | None = None,
        gedaechtnis: Gedaechtnis | None = None,
        unterwegs: Unterwegs | None = None,
        push_spaeter: Callable[[str, datetime], Awaitable[bool]] | None = None,
        einkauf: Einkauf | None = None,
        puls: Puls | None = None,
        planer: Planer | None = None,
        verbrauch: Verbrauch | None = None,
        person: str = "",
        mail_direkt: bool = True,
        aufs_handy: Callable[[str], Awaitable[bool]] | None = None,
        websuche: bool = True,
        stadt: str = "",
        zeitzone: str = "Europe/Berlin",
        skills=None,
        anrufen: Callable[[str], Awaitable[str]] | None = None,
    ):
        self.kalender = kalender
        self.postfaecher = {p.name: p for p in postfaecher or []}
        self.aufgaben = aufgaben
        self.kontakte = kontakte
        self.gedaechtnis = gedaechtnis
        self.unterwegs = unterwegs
        self.push_spaeter = push_spaeter
        self.einkauf = einkauf
        self.puls = puls
        self.planer = planer
        self.verbrauch = verbrauch
        self.person = person
        self.mail_direkt = mail_direkt
        self.aufs_handy = aufs_handy
        self.websuche = websuche
        self.stadt = stadt
        self.zeitzone = zeitzone
        self.tz = ZoneInfo(zeitzone)
        self.skills = skills
        self.anrufen = anrufen

    # ------------------------------------------------------------------ Definitionen

    def definitionen(self, model: str = "") -> list[dict]:
        t: list[dict] = []

        def tool(name: str, beschreibung: str, schema: dict) -> None:
            t.append({"name": name, "description": beschreibung, "input_schema": schema})

        if self.unterwegs:
            tool("wetter", "Aktuelles Wetter und Vorhersage (bis 14 Tage). Kostenlos, zuerst hiernach greifen.",
                 _obj({"ort": ORT, "tage": {"type": "integer", "description": "Vorhersagetage, Standard 3"}}))
            tool("orte_suchen",
                 "Findet Geschäfte, Lokale, Ärzte usw. in der Nähe mit Adresse, Entfernung, Telefon und Öffnungszeiten "
                 "(OpenStreetMap-Format, z. B. 'Mo-Sa 08:00-20:00', selbst für heute auswerten). Kostenlos.",
                 _obj({"was": {"type": "string", "description": "Name (z. B. 'Edeka', 'Rewe') oder Kategorie (z. B. 'Apotheke', 'Tankstelle', 'Pizza')"},
                       "wo": ORT, "radius_m": {"type": "integer", "description": "Suchradius, Standard 1500"}}, ["was"]))
            tool("fahrzeit", "Fahrzeit und Entfernung mit Auto, Fahrrad oder zu Fuß (ohne Live-Verkehr). Kostenlos.",
                 _obj({"von": ORT, "nach": ORT, "mit": {"type": "string", "enum": ["auto", "fahrrad", "zu fuß"]}}, ["nach"]))
            tool("oepnv_abfahrten", "Nächste Abfahrten (S-/U-Bahn, Tram, Bus, Bahn) an einer Haltestelle, mit Verspätungen.",
                 _obj({"haltestelle": S, "minuten": {"type": "integer", "description": "Zeitfenster, Standard 30"}}, ["haltestelle"]))
            tool("oepnv_verbindung", "Verbindungen mit öffentlichen Verkehrsmitteln zwischen zwei Haltestellen/Orten.",
                 _obj({"von": S, "nach": S, "abfahrt": DATUM}, ["von", "nach"]))

        if self.kalender:
            tool("termine_abrufen", "Termine aus allen Google-Kalendern im Zeitraum von–bis (inklusive). Für 'heute' von=bis=heute.",
                 _obj({"von": DATUM, "bis": DATUM, "suche": {"type": "string", "description": "optionaler Suchbegriff"}}, ["von", "bis"]))
            tool("termin_eintragen", "Trägt einen Termin ein. Nur Datum = ganztägig, ohne Ende = 1 Stunde.",
                 _obj({"titel": S, "start": DATUM, "ende": DATUM, "ort": S, "notiz": S}, ["titel", "start"]))
            tool("termin_aendern", "Verschiebt oder ändert einen Termin (id aus termine_abrufen). Ohne neues Ende bleibt die Dauer gleich.",
                 _obj({"id": S, "titel": S, "start": DATUM, "ende": DATUM, "ort": S}, ["id"]))
            tool("termin_loeschen", "Bereitet das Löschen eines Termins vor. Wird erst nach Zustimmung über bestaetigt_ausfuehren gelöscht.",
                 _obj({"id": S}, ["id"]))

        if self.puls:
            tool("puls_heute",
                 "Heutige Werte aus der Puls-App (Garmin): Recovery, Schlaf, Strain, HRV, Ruhepuls, Schritte, Body Battery, "
                 "Stress, empfohlenes Training, Trainingswoche, Infekt-Warnung, empfohlene Schlafenszeit.", _obj({}))

        if self.einkauf:
            laden = {"type": "string", "description": "Laden, z. B. 'DM', 'Rewe', 'Ikea'. Leer = allgemeine Einkaufsliste"}
            artikel = {"type": "array", "items": {"type": "string"}, "description": "Artikel, je einer pro Eintrag, z. B. ['Tomaten', 'Backpapier']"}
            tool("einkauf_hinzufuegen",
                 "Setzt Artikel auf die Einkaufsliste eines Ladens (wird bei Bedarf angelegt). Doppelte werden erkannt.",
                 _obj({"laden": laden, "artikel": artikel}, ["artikel"]))
            tool("einkauf_anzeigen", "Zeigt eine Einkaufsliste. Ohne Laden: alle Einkaufslisten.", _obj({"laden": laden}))
            tool("einkauf_abhaken", "Streicht gekaufte Artikel von der Liste.", _obj({"laden": laden, "artikel": artikel}, ["artikel"]))
            tool("einkauf_bestellen",
                 "Für Online-Bestellungen (Rewe, DM, …): Den Warenkorb im Shop kann niemand von außen befüllen. Stattdessen "
                 "kommt die Liste mit einem Such-Link pro Artikel aufs Handy, dann nur noch antippen und in den Warenkorb legen.",
                 _obj({"laden": laden}, ["laden"]))

        if self.aufgaben:
            tool("aufgaben_anzeigen", "Offene Aufgaben/To-dos aus Google Tasks (auch Einkaufsliste o. Ä., wenn so eine Liste existiert).",
                 _obj({"liste": {"type": "string", "description": "Listenname, leer = Standardliste"}}))
            tool("aufgabe_hinzufuegen",
                 "Neue Aufgabe in Google Tasks (erscheint mit Datum auch im Google Kalender). Für alles, was der Nutzer "
                 "erledigen muss: „ich muss noch …“, „denk dran …“, „schreib dir auf …“. Ohne Datum: fällig heute. "
                 "Nicht für Einkaufslisten (dafür einkauf_hinzufuegen).",
                 _obj({"titel": S, "liste": {"type": "string", "description": "Liste, leer = Standardliste"},
                       "faellig": {"type": "string", "description": "YYYY-MM-DD, Standard heute"}, "notiz": S}, ["titel"]))
            tool("aufgabe_erledigt", "Hakt eine Aufgabe ab (id aus aufgaben_anzeigen).", _obj({"id": S, "liste": S}, ["id"]))

        if self.kontakte:
            tool("kontakt_suchen", "Findet Mailadressen und Telefonnummern von Personen (Google-Kontakte und Leute, mit denen gemailt wurde).",
                 _obj({"name": S}, ["name"]))

        if self.postfaecher:
            namen = list(self.postfaecher)
            pf = {"type": "string", "enum": namen, "description": f"Postfach, Standard: {namen[0]}"}
            tool("mails_suchen", "Sucht E-Mails. Ohne Filter: die neuesten im Posteingang. Liefert id, Absender, Betreff, Datum, Vorschau.",
                 _obj({"postfach": pf, "von": {"type": "string", "description": "Name oder Adresse"}, "betreff": S,
                       "text": {"type": "string", "description": "Suchwort im Inhalt"}, "nur_ungelesen": {"type": "boolean"},
                       "tage": {"type": "integer", "description": "nur die letzten N Tage"},
                       "anzahl": {"type": "integer", "description": "höchstens so viele, Standard 8"}}))
            tool("mail_lesen", "Liest eine E-Mail vollständig.", _obj({"postfach": pf, "id": S}, ["id"]))
            tool("mail_markieren", "Markiert eine Mail als gelesen/ungelesen und/oder archiviert sie.",
                 _obj({"postfach": pf, "id": S, "gelesen": {"type": "boolean"}, "archivieren": {"type": "boolean"}}, ["id"]))
            tool("mail_entwurf",
                 "Schreibt eine E-Mail. An bekannte Kontakte (schon mal Mails ausgetauscht, oder Antworten) geht sie SOFORT raus – "
                 "dann kurz sagen, an wen und was. An neue Adressen wird sie nur vorbereitet: dann Empfänger und Kern vorlesen und "
                 "um Zustimmung bitten. Bei Antworten antwort_auf_id setzen (Empfänger/Betreff automatisch). Adresse unbekannt: "
                 "erst kontakt_suchen.",
                 _obj({"postfach": pf, "an": S, "betreff": S, "text": {"type": "string", "description": "fertiger Mailtext mit Anrede und Gruß"},
                       "antwort_auf_id": S}, ["text"]))

        if self.aufs_handy:
            tool("push_senden",
                 "Schickt dem Nutzer sofort eine Mitteilung aufs Handy – z. B. „schick mir das aufs Handy“, eine Adresse, "
                 "eine Liste, ein Rezept, eine Zusammenfassung zum Nachlesen.",
                 _obj({"text": S}, ["text"]))

        tool("nachricht_senden",
             "Schickt eine WhatsApp- oder iMessage-Nachricht in deinem Namen. Formuliere den Text selbst, natürlich und "
             "im Ton des Nutzers (ohne Anführungszeichen, ohne Signatur). Das iPhone verschickt sie nach deiner Antwort. "
             "an = Kontaktname wie im iPhone gespeichert (z. B. 'Jenny', 'Mama').",
             _obj({"an": S, "text": S, "app": {"type": "string", "enum": ["WhatsApp", "iMessage"], "description": "Standard WhatsApp"}},
                  ["an", "text"]))

        tool("bestaetigt_ausfuehren",
             "Führt das zuletzt vorbereitete Vorhaben aus (Mail senden, Termin löschen). Nur aufrufen, wenn der Nutzer in seiner "
             "LETZTEN Nachricht ausdrücklich zugestimmt hat.", _obj({}))

        if self.gedaechtnis:
            tool("merken",
                 "Merkt sich etwas dauerhaft. art=regel für Korrekturen/Vorlieben, wie du Dinge erledigen sollst "
                 "(„nee, mach das so“, „immer …“, „nie …“) – daran hältst du dich ab sofort; fakt für Fakten "
                 "(„Auto steht auf Ebene 3“, Größen); person für Menschen („Schatz ist Jenny“); gewohnheit für Muster.",
                 _obj({"text": S, "art": {"type": "string", "enum": list(ARTEN)}}, ["text"]))
            tool("vergessen", "Löscht einen gemerkten Eintrag (id aus der Gedächtnis-Liste).", _obj({"id": S}, ["id"]))

        if self.push_spaeter or self.kalender or self.planer:
            tool("erinnerung", "Erinnert den Nutzer zu einem Zeitpunkt per Push aufs Handy – auch in Wochen oder Monaten.",
                 _obj({"text": S, "wann": {"type": "string", "description": "YYYY-MM-DDTHH:MM Ortszeit"}}, ["text", "wann"]))
        if self.planer:
            tool("nachkauf_planen",
                 "Für Verbrauchsartikel (Klopapier, Spülmittel, Kaffee, Zahnpasta, Waschmittel …): setzt den Artikel kurz bevor "
                 "er wieder leer sein dürfte von selbst auf die Liste und schickt einen Hinweis. Ohne Erfahrungswert schätze, "
                 "wie lange er in diesem Haushalt hält. Hat Theo schon einen gelernten Abstand, plant er automatisch – dann "
                 "nicht nochmal aufrufen.",
                 _obj({"artikel": S, "laden": S, "in_tagen": {"type": "integer", "description": "in wie vielen Tagen er wieder fehlt"}},
                      ["artikel", "in_tagen"]))
            tool("auftrag_planen",
                 "Gibt DIR einen Auftrag für später oder regelmäßig: du erledigst ihn dann selbstständig im Hintergrund "
                 "(mit allen Werkzeugen) und schickst ihm das Ergebnis als Mitteilung. Für wiederkehrende Checks, Wächter "
                 "(„sag mir Bescheid, wenn …“ → nur_bei_neuigkeiten=true) und längere Recherchen (wann='jetzt').",
                 _obj({"auftrag": {"type": "string", "description": "was genau zu tun ist, vollständig formuliert"},
                       "wann": {"type": "string", "description": "YYYY-MM-DDTHH:MM Ortszeit des ersten Mals, oder 'jetzt'"},
                       "wiederholen": {"type": "string", "enum": WIEDERHOLUNGEN},
                       "nur_bei_neuigkeiten": {"type": "boolean", "description": "nur melden, wenn es etwas Neues/Relevantes gibt"}},
                      ["auftrag", "wann"]))
            tool("geplant_anzeigen", "Zeigt geplante Erinnerungen, Nachkäufe und Aufträge.", _obj({}))
            tool("plan_loeschen", "Löscht eine geplante Erinnerung/einen Nachkauf (id aus geplant_anzeigen).", _obj({"id": S}, ["id"]))

        if self.skills:
            tool("skill_speichern",
                 "Hält ein Vorgehen als eigenen Skill fest, damit du es nächstes Mal genauso und schneller machst – z. B. "
                 "nachdem du eine neue Art Aufgabe gelöst hast oder er dir erklärt hat, wie er etwas will. Gleicher Name "
                 "überschreibt (verbessern erlaubt).",
                 _obj({"name": {"type": "string", "description": "kurz, z. B. 'Rechnung vom Vermieter'"},
                       "wann": {"type": "string", "description": "wann der Skill passt"},
                       "anleitung": {"type": "string", "description": "konkrete Schritte, Werkzeuge, Vorlieben"}},
                      ["name", "wann", "anleitung"]))
            tool("skill_lesen", "Liest einen deiner Skills (Name aus der Skill-Liste), bevor du so eine Aufgabe erledigst.",
                 _obj({"name": S}, ["name"]))
            tool("skill_loeschen", "Löscht einen Skill, der nicht mehr stimmt.", _obj({"name": S}, ["name"]))

        if self.anrufen:
            tool("anrufen",
                 "Ruft ihn auf dem Handy an – ein echtes Telefonat mit dir. Für Dringendes, oder wenn er sagt „ruf mich an“ "
                 "(auch zu einer Uhrzeit: wann setzen). grund = dein erster Satz am Telefon, gesprochen formuliert.",
                 _obj({"grund": S, "wann": {"type": "string", "description": "optional YYYY-MM-DDTHH:MM Ortszeit; leer = sofort"}},
                      ["grund"]))

        if self.websuche:
            neu = model.startswith(_NEUE_WEBTOOLS)
            suche: dict[str, Any] = {"type": "web_search_20260209" if neu else "web_search_20250305", "name": "web_search", "max_uses": 2}
            if self.stadt:
                suche["user_location"] = {"type": "approximate", "city": self.stadt, "country": "DE", "timezone": self.zeitzone}
            t.append(suche)
            t.append({"type": "web_fetch_20260209" if neu else "web_fetch_20250910", "name": "web_fetch",
                      "max_uses": 2, "max_content_tokens": 6000})
        return t

    # ------------------------------------------------------------------ Ausführung

    def _postfach(self, name: str | None) -> Postfach:
        if not self.postfaecher:
            raise ToolFehler("Kein Postfach eingerichtet.")
        if not name:
            return next(iter(self.postfaecher.values()))
        if name not in self.postfaecher:
            raise ToolFehler(f"Unbekanntes Postfach {name!r}. Vorhanden: {', '.join(self.postfaecher)}")
        return self.postfaecher[name]

    async def ausfuehren(self, name: str, e: dict, gespraech) -> str:
        if not isinstance(e, dict):
            raise ToolFehler("Eingabe muss ein Objekt sein.")
        g = lambda k, d="": str(e.get(k) or d)  # noqa: E731
        u = self.unterwegs

        # --- unterwegs (kostenlos)
        if name == "wetter" and u:
            return _json(await u.wetter(g("ort"), int(e.get("tage") or 3)))
        if name == "orte_suchen" and u:
            return _json(await u.orte_suchen(g("was"), g("wo"), int(e.get("radius_m") or 1500)) or "Nichts gefunden.")
        if name == "fahrzeit" and u:
            return _json(await u.fahrzeit(g("von"), g("nach"), g("mit", "auto")))
        if name == "oepnv_abfahrten" and u:
            return _json(await u.abfahrten(g("haltestelle"), int(e.get("minuten") or 30)))
        if name == "oepnv_verbindung" and u:
            return _json(await u.verbindung(g("von"), g("nach"), g("abfahrt")))

        # --- Kalender
        k = self.kalender
        if name == "termine_abrufen" and k:
            return _json(await k.termine(g("von"), g("bis"), g("suche")) or "Keine Termine.")
        if name == "termin_eintragen" and k:
            return _json({"eingetragen": await k.eintragen(g("titel"), g("start"), g("ende"), g("ort"), g("notiz"))})
        if name == "termin_aendern" and k:
            ort = e.get("ort")
            return _json({"geaendert": await k.aendern(g("id"), g("titel"), g("start"), g("ende"), str(ort) if ort is not None else None)})
        if name == "termin_loeschen" and k:
            termin = await k.holen(g("id"))
            titel = termin.get("summary", "(ohne Titel)")
            tid = g("id")

            async def loeschen() -> str:
                await k.loeschen(tid)
                return _json({"status": "gelöscht", "titel": titel})

            gespraech.vorhaben = Vorhaben(f"Termin '{titel}' löschen", loeschen, gespraech.runde)
            return _json({"status": "Vorbereitet, NICHT gelöscht. Nutzer fragen, ob wirklich gelöscht werden soll.", "titel": titel})

        # --- Puls
        if name == "puls_heute" and self.puls:
            return _json(await self.puls.heute())

        # --- Einkauf
        ek = self.einkauf
        if ek and name.startswith("einkauf_"):
            liste = e.get("artikel") or []
            if isinstance(liste, str):
                liste = [x.strip() for x in liste.replace(" und ", ",").split(",")]
            if name == "einkauf_hinzufuegen":
                ergebnis = await ek.hinzufuegen(g("laden"), liste)
                if self.verbrauch:
                    ergebnis["verbrauch"] = await self._verbrauch_lernen(ergebnis["liste"], ergebnis["hinzugefuegt"])
                return _json(ergebnis)
            if name == "einkauf_anzeigen":
                return _json(await ek.anzeigen(g("laden")))
            if name == "einkauf_abhaken":
                return _json(await ek.abhaken(g("laden"), liste))
            if name == "einkauf_bestellen":
                inhalt = await ek.anzeigen(g("laden"))
                if not inhalt.get("artikel"):
                    return _json({"status": "Die Liste ist leer.", "liste": inhalt["liste"]})
                if not self.aufs_handy:
                    return _json({"status": "Kein Push/WhatsApp eingerichtet, Liste bitte vorlesen.", **inhalt})
                ok = await self.aufs_handy(ek.bestelltext(inhalt["liste"], inhalt["artikel"]))
                return _json({"status": "aufs Handy geschickt" if ok else "Senden fehlgeschlagen", **inhalt})

        # --- Aufgaben
        a = self.aufgaben
        if name == "aufgaben_anzeigen" and a:
            return _json(await a.offene(g("liste")) or "Keine offenen Aufgaben.")
        if name == "aufgabe_hinzufuegen" and a:
            faellig = g("faellig") or datetime.now(self.tz).date().isoformat()
            return _json({"hinzugefuegt": await a.neu(g("titel"), g("liste"), faellig, g("notiz")), "faellig": faellig})
        if name == "aufgabe_erledigt" and a:
            await a.erledigt(g("id"), g("liste"))
            return _json({"status": "erledigt"})

        # --- Kontakte
        if name == "kontakt_suchen" and self.kontakte:
            return _json(await self.kontakte.suchen(g("name")) or "Niemanden gefunden.")

        # --- Mails
        if name == "mails_suchen":
            p = self._postfach(e.get("postfach"))
            mails = await p.suchen(von=g("von"), betreff=g("betreff"), text=g("text"),
                                   nur_ungelesen=bool(e.get("nur_ungelesen")), tage=int(e.get("tage") or 0),
                                   anzahl=int(e.get("anzahl") or 8))
            return _json(mails or "Keine passenden Mails.")
        if name == "mail_lesen":
            mail = await self._postfach(e.get("postfach")).lesen(g("id"))
            return _json({k_: v for k_, v in mail.items() if not k_.startswith("_")})
        if name == "mail_markieren":
            gelesen = e.get("gelesen")
            await self._postfach(e.get("postfach")).markieren(g("id"), None if gelesen is None else bool(gelesen), bool(e.get("archivieren")))
            return _json({"status": "erledigt"})
        if name == "mail_entwurf":
            p = self._postfach(e.get("postfach"))
            an, betreff, antwort_auf = g("an").strip(), g("betreff").strip(), g("antwort_auf_id").strip()
            if antwort_auf:
                ziel, re_betreff = await p.antwort_ziel(antwort_auf)
                an, betreff = an or ziel, betreff or re_betreff
            if "@" not in an:
                raise ToolFehler("Keine gültige Empfängeradresse. Mit kontakt_suchen oder mails_suchen finden oder nachfragen.")
            betreff = betreff or "(ohne Betreff)"
            text = g("text")

            async def senden() -> str:
                await p.senden(an, betreff, text, antwort_auf)
                return _json({"status": "gesendet", "an": an, "betreff": betreff})

            bekannt = bool(antwort_auf)
            if self.mail_direkt and not bekannt and hasattr(p, "ist_bekannt"):
                try:
                    bekannt = await p.ist_bekannt(an)
                except Exception:
                    bekannt = False
            if self.mail_direkt and bekannt:
                return await senden()
            gespraech.vorhaben = Vorhaben(f"Mail an {an}", senden, gespraech.runde)
            return _json({"status": "Neue Adresse – Entwurf gespeichert, NICHT gesendet. Jetzt vorlesen und um Zustimmung bitten.",
                          "an": an, "betreff": betreff})

        if name == "push_senden" and self.aufs_handy:
            ok = await self.aufs_handy(g("text"))
            return _json({"status": "aufs Handy geschickt" if ok else "Senden fehlgeschlagen"})

        if name == "nachricht_senden":
            if not getattr(gespraech, "geraet_kann_senden", False):
                raise ToolFehler(
                    "Nachrichten verschicken geht nur über den Siri-Kurzbefehl (Version mit Stimme). Sag dem Nutzer, "
                    "er soll es per „Hey Siri, Theo“ sagen – oder nenne ihm den formulierten Text."
                )
            an, text = g("an").strip(), g("text").strip()
            if not an or not text:
                raise ToolFehler("Empfänger und Text werden gebraucht.")
            gespraech.geraet_aktion = {"nachricht_an": an, "nachricht_text": text, "nachricht_app": g("app", "WhatsApp")}
            return _json({"status": "Wird nach deiner Antwort vom iPhone verschickt.", "an": an, "text": text})

        if name == "bestaetigt_ausfuehren":
            v: Vorhaben | None = gespraech.vorhaben
            if v is None:
                raise ToolFehler("Es ist nichts vorbereitet.")
            if v.runde >= gespraech.runde:
                raise ToolFehler("Der Nutzer hat noch nicht zugestimmt. Erst fragen und auf seine Antwort warten.")
            gespraech.vorhaben = None
            return await v.ausfuehren()

        # --- Gedächtnis
        if name == "merken" and self.gedaechtnis:
            text = mit_art(g("art", "fakt"), g("text"))
            eid = await self.gedaechtnis.merken(text)
            return _json({"gemerkt": text, "id": eid})
        if name == "vergessen" and self.gedaechtnis:
            await self.gedaechtnis.vergessen(g("id"))
            return _json({"status": "vergessen"})

        # --- Erinnerung
        if name == "erinnerung":
            wann = datetime.fromisoformat(g("wann"))
            if wann.tzinfo is None:
                wann = wann.replace(tzinfo=self.tz)
            jetzt = datetime.now(self.tz)
            if wann <= jetzt:
                raise ToolFehler("Der Zeitpunkt liegt in der Vergangenheit.")
            if self.planer:
                await self.planer.neu("push", wann, g("text"), self.person)
                return _json({"status": "Erinnerung geplant", "wann": f"{wann:%d.%m. %H:%M}"})
            if self.push_spaeter and wann - jetzt < timedelta(days=3) - timedelta(minutes=5):
                if await self.push_spaeter(g("text"), wann):
                    return _json({"status": "Push-Erinnerung gestellt", "wann": f"{wann:%d.%m. %H:%M}"})
            if k:
                await k.eintragen(f"Erinnerung: {g('text')}", wann.strftime("%Y-%m-%dT%H:%M"),
                                  (wann + timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M"), erinnerung_min=0)
                return _json({"status": "als Kalender-Erinnerung eingetragen", "wann": f"{wann:%d.%m. %H:%M}"})
            raise ToolFehler("Erinnerungen gehen nur mit eingerichtetem ntfy (bis 3 Tage) oder Google Kalender.")

        # --- Planer
        if name == "nachkauf_planen" and self.planer:
            tage = max(1, min(int(e.get("in_tagen") or 14), 365))
            plan = await self._nachkauf(g("artikel"), listenname(g("laden")), tage)
            return _json({"status": "Nachkauf geplant", "artikel": g("artikel"), "am": plan["wann"][:10]})
        if name == "auftrag_planen" and self.planer:
            jetzt = datetime.now(self.tz)
            wann = jetzt if g("wann", "jetzt").strip().lower() in {"jetzt", "sofort", ""} else datetime.fromisoformat(g("wann"))
            if wann.tzinfo is None:
                wann = wann.replace(tzinfo=self.tz)
            wiederholen = g("wiederholen", "einmalig")
            if wiederholen not in WIEDERHOLUNGEN:
                raise ToolFehler(f"wiederholen muss eins von {', '.join(WIEDERHOLUNGEN)} sein.")
            plan = await self.planer.neu("auftrag", max(wann, jetzt), g("auftrag"), self.person, wiederholen=wiederholen,
                                         nur_bei_neuigkeiten=bool(e.get("nur_bei_neuigkeiten")))
            return _json({"status": "Auftrag geplant", "erstes_mal": plan["wann"][:16].replace("T", " "), "wiederholen": wiederholen})
        if name == "geplant_anzeigen" and self.planer:
            plaene = await self.planer.offene(self.person)
            return _json([{"id": p["id"], "wann": p["wann"], "was": p["text"], "art": p["typ"],
                           **({"wiederholen": p["wiederholen"]} if p.get("wiederholen") else {})} for p in plaene] or "Nichts geplant.")
        if name == "plan_loeschen" and self.planer:
            return _json({"status": "gelöscht" if await self.planer.loeschen(g("id")) else "gab es nicht"})

        # --- Skills
        if name == "skill_speichern" and self.skills:
            s_ = await self.skills.speichern(g("name"), g("wann"), g("anleitung"))
            return _json({"gespeichert": s_["name"]})
        if name == "skill_lesen" and self.skills:
            s_ = await self.skills.lesen(g("name"))
            return _json(s_ or "Diesen Skill gibt es nicht.")
        if name == "skill_loeschen" and self.skills:
            return _json({"status": "gelöscht" if await self.skills.loeschen(g("name")) else "gab es nicht"})

        # --- Anrufen
        if name == "anrufen" and self.anrufen:
            if g("wann"):
                wann = datetime.fromisoformat(g("wann"))
                if wann.tzinfo is None:
                    wann = wann.replace(tzinfo=self.tz)
                if wann > datetime.now(self.tz) + timedelta(minutes=1):
                    if not self.planer:
                        raise ToolFehler("Geplante Anrufe brauchen den Planer.")
                    await self.planer.neu("anruf", wann, g("grund"), self.person)
                    return _json({"status": "Anruf geplant", "wann": f"{wann:%d.%m. %H:%M}"})
            return _json({"status": await self.anrufen(g("grund"))})

        raise ToolFehler(f"Werkzeug {name} ist nicht eingerichtet.")

    async def _nachkauf(self, artikel: str, liste: str, in_tagen: int) -> dict:
        schluessel = artikel_schluessel(artikel)
        await self.planer.nachkauf_entfernen(schluessel)
        wann = (datetime.now(self.tz) + timedelta(days=in_tagen)).replace(hour=9, minute=0, second=0, microsecond=0)
        return await self.planer.neu("nachkauf", wann, f"{artikel} dürfte bald leer sein", self.person,
                                     artikel=artikel, liste=liste, schluessel=schluessel)

    async def _verbrauch_lernen(self, liste: str, neu: list[str]) -> dict:
        """Notiert, dass etwas leer ist, und plant den Nachkauf selbst, sobald Theo den Rhythmus kennt."""
        infos = {}
        for artikel in neu:
            info = await self.verbrauch.notieren(artikel)
            if self.planer:
                if info.get("haelt_etwa_tage"):
                    plan = await self._nachkauf(artikel, liste, max(1, info["haelt_etwa_tage"] - 2))
                    info["nachkauf_automatisch_geplant"] = plan["wann"][:10]
                else:
                    # Alte Planung ist überholt (ist ja jetzt leer). Gerade eben angelegte Planungen bleiben,
                    # damit ein gleichzeitiger nachkauf_planen-Aufruf nicht wieder gelöscht wird.
                    await self.planer.nachkauf_entfernen(info["schluessel"], vor=datetime.now(self.tz) - timedelta(minutes=2))
            info.pop("schluessel", None)
            infos[artikel] = info
        return infos
