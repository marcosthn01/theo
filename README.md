# Theo: dein eigener Sprachassistent mit Claude

Theo ist ein kleiner Server, der rund um die Uhr läuft. Du sprichst über Siri, die Garmin-Uhr oder
die Meta-Brille mit ihm. Der Name lässt sich mit `ASSISTENT_NAME` ändern.

Mehrere Personen können Theo nutzen, z. B. du und Jenny. Kalender, Mails und Gedächtnis sind pro
Person getrennt, die Einkaufslisten teilt ihr euch.

## Was Theo kann

| Bereich | Beispiele |
|---|---|
| Fragen aller Art | „Wie lange kocht man ein Ei weich?“, „Was heißt Kündigungsfrist auf Englisch?“, „Rechne 17 % von 2.340“ |
| Kalender | „Was steht morgen an?“, „Trag Freitag 19 Uhr Essen mit Lisa ein“, „Verschieb den Zahnarzt auf Montag“, „Lösch den Termin“ (fragt vorher nach) |
| Mails (Gmail + Yahoo) | „Hab ich was von der Hausverwaltung?“, „Lies die letzte Mail von Thomas vor“, „Antworte ihm, dass Dienstag passt“ (fragt vorher nach), „Archivier die“ |
| Kontakte | „Schreib Lisa eine Mail …“: Er findet die Adresse selbst. |
| Einkaufslisten pro Laden | „Klarspüler fehlt, schreib's auf die DM-Liste“, „Tomaten und Zucchini auf die Rewe-Liste“, „Wir brauchen Backpapier“ (er wählt die passende Liste selbst), „Was brauch ich bei DM?“, „Tomaten hab ich“ |
| Bestellen | „Bestell mir bei Rewe Zucchini“: Er setzt sie auf die Liste und schickt dir die Liste mit einem Shop-Link pro Artikel aufs Handy (siehe unten) |
| To-dos | „Was steht auf meiner To-do-Liste?“, „Hak Steuer ab“ (Google Tasks) |
| Morgen-Briefing | Jeden Morgen automatisch per Push: Wetter, Termine, wichtige Mails, To-dos, Einkaufslisten |
| Erinnerungen | „Erinner mich in 20 Minuten an die Wäsche“, „… morgen um 8 an den Müll“ (Push aufs Handy) |
| Gedächtnis | „Merk dir, das Auto steht auf Ebene 3“, später „Wo steht mein Auto?“ |
| Training & Recovery (Puls) | „Wie ist meine Recovery?“, „Was soll ich heute trainieren?“, „Wie hab ich geschlafen?“ |
| Wetter | „Brauch ich morgen einen Schirm?“, „Wie wird das Wochenende in Garmisch?“ |
| Orte & Öffnungszeiten | „Hat die Apotheke hier noch offen?“, „Wo ist der nächste Edeka?“ |
| Unterwegs | „Wann fährt die nächste S-Bahn ab Feldmoching?“, „Wie komm ich mit den Öffis zum Ostbahnhof?“, „Wie lange mit dem Rad nach Hause?“ |
| Web | News, Preise, Öffnungszeiten von Webseiten, alles Aktuelle |

Außerdem merkt er sich das laufende Gespräch: „Und am Freitag?“ funktioniert.

### Einkaufslisten und Bestellen

Die Listen heißen „Einkauf DM“, „Einkauf Rewe“ usw.
- Im Laden öffnest du die **Listen-Seite** von Theo (als App auf dem Home-Bildschirm) und hakst dort
  ab. Jenny genauso, die Listen sind gemeinsam.
- Gespeichert sind sie in deinem Google Tasks, ohne Google in einer Datei auf dem Server.
- Doppelte Einträge erkennt Theo, z. B. „Tomate“ und „Tomaten“.

**Direkt in den Rewe- oder DM-Warenkorb kann Theo nichts legen.** Beide Shops haben keine
Schnittstelle dafür. Inoffizielle Wege würden gegen deren Nutzungsbedingungen verstoßen und dein
Konto riskieren. Das macht Theo stattdessen:
- Er schickt dir die Liste aufs Handy, mit einem Link pro Artikel, der direkt die Suche im Shop
  öffnet.
- Bestellen heißt dann: Link antippen und „In den Warenkorb“.

Die Links gibt es für Rewe, DM, Rossmann, Müller, Amazon und Ikea.

### Was er nicht kann, und was stattdessen hilft

- **WhatsApp, SMS und iMessage anderer Leute lesen oder schicken.** WhatsApp bietet für private
  Konten keine Schnittstelle. Inoffizielle Lösungen gibt es, aber dafür kann WhatsApp deine Nummer
  sperren. Siri und die Brille können das aber schon:
  - „Hey Siri, lies meine Nachrichten“ oder „Hey Siri, schick Lisa auf WhatsApp: Bin gleich da“,
  - „Hey Meta, lies meine Nachrichten“.
- **Musik, Wecker, Timer, Anrufe und Smart Home** erledigt Siri selbst, und zwar schneller.

Theo weiß das und schickt dich dann an die richtige Stelle.

## So erreichst du ihn

| Gerät | Was du sagst |
|---|---|
| iPhone, AirPods, CarPlay | „Hey Siri, Theo“ → „Ja?“ → deine Frage |
| Garmin-Uhr | Sprachassistent der Uhr → „Theo“ → deine Frage |
| Meta-Brille | „Hey Meta, schick Theo auf WhatsApp: Was steht morgen an?“ Die Brille liest die Antwort vor. |

**Warum die Garmin über Siri geht:** Garmin lässt Apps nicht ans Mikrofon. Der einzige Sprachweg
auf der Uhr führt über den Assistenten des Handys. Das kostet nur etwa eine Sekunde.

Langsam war beim alten Jarvis etwas anderes: das große Modell und die Wartezeit auf die
Werkzeuge. Theo ist deshalb anders gebaut:

- **Claude Haiku 5.5 statt Opus:** antwortet deutlich schneller und kostet einen Bruchteil.
- **Eigene, direkte Werkzeuge** für Wetter, Orte und ÖPNV statt langsamer Websuche. Mehrere
  Abfragen laufen gleichzeitig.
- **Server in Frankfurt**, also kurze Wege.
- **Nie ein Timeout:** Siri bekommt immer innerhalb von 20 Sekunden eine Antwort. Wenn es
  länger dauert, kommt der Rest als Push aufs Handy.

Normale Fragen sollten so nach wenigen Sekunden beantwortet sein. Gemessen habe ich das noch nicht, dafür fehlt hier ein echter Schlüssel.

## Kosten

**Der API-Schlüssel ist nicht in deinem Claude-Abo enthalten.** Die API wird getrennt über
console.anthropic.com abgerechnet, mit Guthaben, das du vorher auflädst. Mit Haiku ist das aber
fast nichts:

| Posten | Kosten |
|---|---|
| Claude Haiku 5.5 | ca. 0,05 bis 0,1 Cent pro Frage. Bei 30 Fragen am Tag sind das unter 1 € im Monat. |
| Websuche (nur wenn nötig) | ca. 1 Cent pro Suche. Mit `ASSISTENT_WEBSUCHE=0` abschalten. |
| Wetter, Orte, ÖPNV, Fahrzeit | kostenlos (Open-Meteo, OpenStreetMap, transport.rest) |
| Server bei Render | kostenlos (siehe unten) |
| WhatsApp, Push (ntfy), Google | kostenlos |

Wenn dir Theo mal zu einfach gestrickt ist, stell auf `ASSISTENT_MODELL=claude-sonnet-5-5`. Der ist
schlauer, kostet aber etwa 1 bis 2 Cent pro Frage.

---

## Einrichtung

Du richtest Theo einmal ein. Danach bekommt jede weitere Person (z. B. Jenny) nur noch einen
Link, über den sie alles am iPhone selbst erledigt.

Die Schritte im Überblick, ✱ = Pflicht:

| # | Schritt | Dauer |
|---|---|---|
| 1 ✱ | Claude-API-Schlüssel | 3 Min. |
| 2 ✱ | Server bei Render | 5 Min. |
| 3 ✱ | Deine Einrichtungsseite öffnen: Siri-Kurzbefehl, Push-App, Einkaufslisten | 5 Min. |
| 4 | Google verbinden (Kalender, Gmail, Kontakte, To-dos, gemeinsame Listen) | 10 Min. |
| 5 | Jenny einladen | 2 Min. (+5 Min. bei ihr) |
| 6 | Puls anbinden (Recovery, Training) | 2 Min. |
| 7 | Morgen-Briefing | 2 Min. |
| 8 | Yahoo Mail, WhatsApp für die Meta-Brille | je 10–20 Min. |

### 1. Claude-API-Schlüssel

1. Auf **console.anthropic.com** anmelden und unter *Billing* 5 € aufladen. Das reicht monatelang.
2. Unter *API Keys* → *Create Key* einen Schlüssel erstellen und kopieren. Er beginnt mit `sk-ant-`.

### 2. Server bei Render (kostenlos)

1. Auf **render.com** mit GitHub anmelden → *New* → *Blueprint* → das Repo `Wohnungssuche`
   auswählen. Render liest `render.yaml` und legt Theo an: Server in Frankfurt, kostenloser Tarif,
   automatisch erzeugter Hauptschlüssel `ASSISTENT_TOKEN`.
2. Render fragt nach diesen Werten:
   - `ANTHROPIC_API_KEY`: dein Schlüssel aus Schritt 1
   - `ASSISTENT_NUTZERNAME`: dein Vorname
   - `ASSISTENT_STADT`: z. B. `München`
   - `ASSISTENT_WEITERE_NUTZER`: `Jenny` (oder leer lassen und später eintragen)
3. Warten, bis oben **Live** steht. Dann die Adresse kopieren, z. B. `https://theo-xxxx.onrender.com`.
4. **Wachhalten:** Render legt kostenlose Server nach 15 Minuten ohne Anfrage schlafen.
   - Bei **cron-job.org** (kostenlos) einen Job anlegen, der alle 10 Minuten deine Adresse aufruft.
   - Das kostenlose Kontingent von 750 Stunden im Monat reicht für einen Server rund um die Uhr.

*Wer lieber zahlt und nie Gefrickel will: **Railway** (ca. 5 $/Monat) → Repo verbinden, Root
Directory `assistent`, Domain erzeugen, Variablen eintragen.*

### 3. Deine Einrichtungsseite

1. Bei Render unter *Environment* bei `ASSISTENT_TOKEN` auf das Auge tippen und den Wert kopieren.
2. Am iPhone in Safari diese Seite öffnen:
   `https://DEINE-ADRESSE/einrichten?key=DEIN_TOKEN`

Sie führt dich durch den Siri-Kurzbefehl, die Push-App ntfy und die Einkaufslisten (Seite „Zum
Home-Bildschirm“ hinzufügen). Unten auf der Seite kannst du Theo direkt ausprobieren.

**Die Übersicht für dich** mit allen Einrichtungs-Links und dem Status pro Person:
`https://DEINE-ADRESSE/verwaltung?key=DEIN_TOKEN`

#### Kurzbefehl zum Teilen (damit Jenny nichts selbst bauen muss)

Baue den Kurzbefehl einmal so, dass er beim Hinzufügen nach dem persönlichen Schlüssel fragt:

1. Kurzbefehle → **+** → Name **Theo**.
2. Diese Aktionen hinzufügen:
   1. **Text**: `HIER-SCHLUESSEL`
   2. **Nach Eingabe fragen**: `Ja?`
   3. **Inhalte von URL abrufen**:
      - URL `https://DEINE-ADRESSE/frage`
      - Methode **POST**
      - Header `Authorization` = `Bearer ` + Variable *Text*
      - Anfragetext **JSON**, Feld `text` = *Bereitgestellte Eingabe*
   4. **Ergebnis anzeigen** mit *Inhalte von URL*.
   5. Optional: **Wenn** *Inhalte von URL* **endet mit** `?` → **Kurzbefehl ausführen** *Theo*.
3. In den Details des Kurzbefehls eine **Importfrage** zum Textfeld aus Schritt 2.1 hinzufügen,
   z. B. „Dein persönlicher Theo-Schlüssel (steht auf deiner Einrichtungsseite)“. Wo genau das
   steht, hängt von der iOS-Version ab: das ⓘ antippen bzw. den Namen oben → *Details*.
4. Teilen → **iCloud-Link kopieren** und bei Render als `ASSISTENT_KURZBEFEHL_LINK` eintragen.
5. Den Kurzbefehl auf deinem iPhone löschen und über den Link neu hinzufügen, dabei deinen
   Schlüssel eingeben.

Danach zeigt jede Einrichtungsseite einen Knopf „Kurzbefehl hinzufügen“ samt Schlüssel zum
Kopieren. Wenn es keine Importfragen gibt, steht auf der Seite die Bauanleitung mit fertig
ausgefüllter Adresse.

### 4. Google verbinden

Einmalig für den Server:

1. Auf **console.cloud.google.com** ein neues Projekt „Theo“ anlegen.
2. Unter *APIs & Dienste → Bibliothek* diese vier APIs aktivieren: **Gmail API**,
   **Google Calendar API**, **Google Tasks API** und **People API**.
3. Unter *Google Auth Platform* bzw. *OAuth-Zustimmungsbildschirm*:
   - Typ *Extern*, Name „Theo“.
   - **Status „In Produktion“** setzen. Bei „Test“ läuft die Anmeldung nach 7 Tagen ab.
4. Unter *Clients* einen **OAuth-Client vom Typ „Webanwendung“** erstellen.
   - Als *Autorisierte Weiterleitungs-URI* `https://DEINE-ADRESSE/google/fertig` eintragen.
   - Client-ID und -Secret bei Render als `GOOGLE_CLIENT_ID` und `GOOGLE_CLIENT_SECRET` eintragen.

Dann pro Person:

1. Auf der Einrichtungsseite auf **„Mit Google verbinden“** tippen und sich anmelden. Bei „App
   nicht überprüft“ auf *Erweitert* → *Weiter* tippen.
2. Am Ende zeigt die Seite einen Wert, der bei Render eingetragen wird:
   - bei dir als `GOOGLE_REFRESH_TOKEN`,
   - bei Jenny als `JENNY_GOOGLE_REFRESH_TOKEN`. Sie schickt ihn dir mit dem Teilen-Knopf.

Die **gemeinsamen Einkaufslisten** liegen in deinem Google Tasks als „Einkauf DM“, „Einkauf Rewe“
usw. Jenny sieht und bearbeitet sie über Theo und die Listen-Seite und braucht dafür keinen Zugang
zu deinem Google-Konto. Kalender, Mails, Kontakte und Gedächtnis bleiben pro Person getrennt.

Warum nicht Google Notizen (Keep)? Keep hat für private Konten keine Schnittstelle. Der
inoffizielle Weg bräuchte einen Generalschlüssel für das ganze Google-Konto, und das ist zu
riskant. Die Listen-Seite ersetzt das im Alltag.

### 5. Jenny einladen

1. Bei Render `ASSISTENT_WEITERE_NUTZER=Jenny` eintragen, falls noch nicht geschehen.
2. Die **Übersicht** öffnen → bei Jenny auf **„Link schicken“** tippen → per WhatsApp an sie.
3. Jenny öffnet den Link in Safari und folgt den Schritten. Bei Fragen kann sie die Seite auch
   ihrem Claude zeigen.

Jennys Schlüssel wird automatisch aus deinem Hauptschlüssel abgeleitet, du musst nichts erfinden.
Optionale Einstellungen für sie:
- `JENNY_ZUHAUSE`,
- `JENNY_WHATSAPP_NUMMER` (für die Meta-Brille),
- `JENNY_IMAP_ADRESSE` und `JENNY_IMAP_PASSWORT` (Yahoo o. Ä.),
- `JENNY_PULS_URL` und `JENNY_PULS_PASSWORT`.

### 6. Puls anbinden

Bei Render eintragen:
- `PULS_URL=https://marcosthn01.github.io/puls`
- `PULS_PASSWORT` = dein `DATA_PASSPHRASE` aus Puls

Theo liest dieselbe verschlüsselte Datei wie dein Puls-Widget, an Puls ändert sich nichts. Dann gehen
Fragen wie:
- „Wie ist meine Recovery?“
- „Was soll ich heute trainieren?“
- „Wie hab ich geschlafen?“

Die Werte werden so aktuell, wie Puls zuletzt abgerufen hat. Morgens hilft es, Puls kurz zu öffnen.

### 7. Morgen-Briefing

Bei **cron-job.org** einen zweiten Job anlegen, z. B. werktags um 7:00 Uhr:
`https://DEINE-ADRESSE/auftrag?key=DEIN_TOKEN&text=briefing`

Das Briefing enthält Wetter, Termine, Recovery, wichtige Mails, To-dos und Einkaufslisten. Es kommt
als Push. Jenny bekommt ihr eigenes Briefing mit ihrem Schlüssel.

- `text=abend` liefert einen Ausblick auf morgen.
- Jeder andere Text geht auch, z. B. `text=Hab ich neue Mails von der Hausverwaltung?`.

### 8. Yahoo Mail und WhatsApp (Meta-Brille)

**Yahoo:**
1. Yahoo → *Kontosicherheit* → **App-Passwort erstellen**.
2. Bei Render `IMAP_ADRESSE` und `IMAP_PASSWORT` eintragen (für Jenny: `JENNY_IMAP_…`).

**WhatsApp:** Die Meta-Brille lässt keine eigenen Sprachbefehle zu, kann aber WhatsApp schicken und
vorlesen. Theo bekommt dafür eine kostenlose Testnummer von Meta.

1. Auf **developers.facebook.com** → *App erstellen* → Typ *Business* → Produkt **WhatsApp**.
2. Unter *API-Einrichtung*:
   - deine Nummer und die von Jenny als Empfänger hinzufügen und bestätigen (bis zu 5 Nummern),
   - die **Telefonnummer-ID** und die **Testnummer** notieren.
3. **Dauerhaften Token** erzeugen:
   - In den *Business-Einstellungen* unter *Systemnutzer* einen Nutzer anlegen und ihm die App
     zuweisen.
   - Einen Token mit `whatsapp_business_messaging` und `whatsapp_business_management` erzeugen.
4. Unter *App-Einstellungen → Allgemein* das **App-Geheimnis** notieren.
5. Bei Render eintragen:
   - `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_APP_SECRET`,
   - `WHATSAPP_VERIFY_TOKEN` (ein beliebiges Wort),
   - `WHATSAPP_THEO_NUMMER` (die Testnummer),
   - `WHATSAPP_MEINE_NUMMER` und `JENNY_WHATSAPP_NUMMER`.
6. Unter *WhatsApp → Konfiguration → Webhook*:
   - URL `https://DEINE-ADRESSE/whatsapp` und dein Verify-Token eintragen,
   - dann **messages** abonnieren.
7. Die Testnummer als Kontakt **„Theo“** speichern und einmal „Hallo“ schreiben.

Theo antwortet nur den eingetragenen Nummern.

---

## So bauen wir Theo weiter aus

Das Prinzip: Theo erst mal im Alltag benutzen und notieren, was nervt oder fehlt. Dann bauen wir
genau das als Nächstes ein. Ideen für die nächsten Schritte:

| Idee | Aufwand | Anmerkung |
|---|---|---|
| **Chrome-Erweiterung „Theo Einkauf“** | mittel | Auf rewe.de/dm.de im eigenen, eingeloggten Chrome: Sie holt die Liste von Theo und legt pro Artikel das passende Produkt in den Warenkorb, auf Knopfdruck und Artikel für Artikel. Stufe 1: alle Suchen in Tabs öffnen. Stufe 2: automatisch hinzufügen, das bauen wir gemeinsam an der echten Seite. Grauzone bei den Nutzungsbedingungen, da automatisiert. |
| **Lieferdienste mit Schnittstelle** (z. B. Picnic) | mittel | Falls es in deiner Gegend liefert. Für Picnic gibt es eine inoffizielle Schnittstelle, über die sich der Warenkorb wirklich befüllen lässt. |
| **Sprachnachrichten** an Theo (WhatsApp/Brille) | mittel | Braucht einen Spracherkennungsdienst (wenige Cent pro Stunde Audio). |
| **Gewohnheiten lernen** | klein | Z. B. „Freitags Wocheneinkauf“: Theo schlägt die Liste vor. |
| **Paket-Tracking, Bahn-Tickets, Rechnungen aus Mails** | mittel | Theo liest die Mails ja schon und könnte daraus Erinnerungen machen. |
| **Smart Home** (Home Assistant, Hue …) | mittel | Falls vorhanden. |
| **Eigene iPhone-App mit Widget** | groß | Wäre ohne Siri-Umweg, braucht aber Xcode und ein Apple-Entwicklerkonto (99 €/Jahr). |

---

## Für Entwickler

```bash
cd assistent
pip install -r requirements.txt pytest anyio
python -m pytest tests
ANTHROPIC_API_KEY=... ASSISTENT_TOKEN=test python -m assistent   # lokal auf Port 8000
```

| Endpunkt | Wofür |
|---|---|
| `GET/POST /frage?key=…` | `{"text": "...", "standort": ...}` rein, Sprechtext raus (Siri, Garmin, alles andere) |
| `GET/POST /whatsapp` | Webhook der WhatsApp Cloud API (Meta-Brille) |
| `GET/POST /auftrag?key=…&text=…` | Auftrag im Hintergrund ausführen, Ergebnis per Push (`text=briefing`, `text=abend` oder beliebig) |
| `GET /einrichten?key=…` | persönliche Einrichtungsseite |
| `GET /verwaltung?key=…` | Übersicht mit allen Einrichtungs-Links (nur Hauptnutzer) |
| `GET /listen?key=…`, `/api/listen` | gemeinsame Einkaufslisten |
| `GET /google/verbinden?key=…` | Google-Konto verbinden |
| `GET /` | Lebenszeichen (für den Wachhalte-Ping) |

Aufbau:
- `agent.py`: Gespräch mit Claude,
- `tools.py`: Werkzeuge und Bestätigungen,
- `google.py`: Kalender, Gmail, Tasks, Kontakte,
- `imap.py`: Yahoo,
- `unterwegs.py`: Wetter, Orte, ÖPNV, Fahrzeit,
- `einkauf.py`: Einkaufslisten und Bestell-Links,
- `puls.py`: Anbindung an die Puls-App,
- `seiten.py`: Einrichtungs-, Übersichts- und Listen-Seite,
- `gedaechtnis.py`: was Theo sich merkt,
- `kanaele.py`: WhatsApp und Push.
