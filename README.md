# Theo: dein eigener Sprachassistent mit Claude

Theo ist ein kleiner Server, der rund um die Uhr läuft. Du sprichst über Siri, die Garmin-Uhr oder
die Meta-Brille mit ihm. Der Name lässt sich mit `ASSISTENT_NAME` ändern.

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
| Wetter | „Brauch ich morgen einen Schirm?“, „Wie wird das Wochenende in Garmisch?“ |
| Orte & Öffnungszeiten | „Hat die Apotheke hier noch offen?“, „Wo ist der nächste Edeka?“ |
| Unterwegs | „Wann fährt die nächste S-Bahn ab Feldmoching?“, „Wie komm ich mit den Öffis zum Ostbahnhof?“, „Wie lange mit dem Rad nach Hause?“ |
| Web | News, Preise, Öffnungszeiten von Webseiten, alles Aktuelle |

Außerdem merkt er sich das laufende Gespräch: „Und am Freitag?“ funktioniert.

### Einkaufslisten und Bestellen

Die Listen heißen „Einkauf DM“, „Einkauf Rewe“ usw. und liegen in **Google Tasks**:
- Im Laden öffnest du die Google-Tasks-App (gratis im App Store) und hakst dort ab.
- Doppelte Einträge erkennt Theo, z. B. „Tomate“ und „Tomaten“.
- Ohne Google landen die Listen in einer Datei auf dem Server.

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

Pflicht sind nur die Schritte 1 bis 3, das dauert etwa 20 Minuten. Alles andere kannst du später
nachrüsten.

### 1. Claude-API-Schlüssel

1. Auf **console.anthropic.com** anmelden und unter *Billing* 5 € aufladen. Das reicht monatelang.
2. Unter *API Keys* einen Schlüssel erstellen.
3. Für die Websuche unter *Settings → Privacy* bzw. *Web search* einschalten, falls das dort
   angeboten wird.

### 2. Server: kostenlos bei Render

1. Auf **render.com** mit GitHub anmelden → *New* → *Blueprint* → dieses Repo auswählen. Render
   liest `render.yaml` und legt alles an: Server in Frankfurt, kostenloser Tarif, automatisch
   erzeugter `ASSISTENT_TOKEN`.
2. Nach `ANTHROPIC_API_KEY` und `ASSISTENT_STADT` (z. B. `München`) fragt Render dich direkt.
   Weitere Variablen trägst du später unter *Environment* ein. Alle stehen mit Erklärung in
   `.env.example`.
3. Den Token findest du unter *Environment* → `ASSISTENT_TOKEN` → Auge-Symbol.
4. Die Adresse steht oben, z. B. `https://theo-xxxx.onrender.com`. Zum Testen im Browser aufrufen:
   `https://DEINE-ADRESSE/frage?key=DEIN_TOKEN&text=Wie wird das Wetter morgen?`
5. **Wachhalten:** Render legt kostenlose Server nach 15 Minuten ohne Anfrage schlafen, und das
   Aufwachen dauert dann fast eine Minute. Deshalb:
   - bei **cron-job.org** (kostenlos) einen Job anlegen, der alle 10 Minuten
     `https://DEINE-ADRESSE/` aufruft,
   - das kostenlose Kontingent von 750 Stunden im Monat reicht für einen dauerhaft laufenden Server.

*Wer lieber zahlt und null Gefrickel will: **Railway** (ca. 5 $/Monat) → Repo verbinden, Root
Directory `assistent`, Domain erzeugen, Variablen eintragen. Fertig, schläft nie.*

### 3. Siri-Kurzbefehl (iPhone und Garmin)

In der App **Kurzbefehle** auf **+** tippen und den Kurzbefehl **„Theo“** nennen. Dann diese
Aktionen der Reihe nach hinzufügen:

1. **Nach Eingabe fragen**: Typ *Text*, Frage: `Ja?`
2. *(Optional, für „hier“ und „in der Nähe“)* **Aktuellen Standort abrufen**. Kostet etwa eine
   halbe Sekunde.
3. **Inhalte von URL abrufen**:
   - URL: `https://DEINE-ADRESSE/frage?key=DEIN_TOKEN`
   - *Methode*: **POST**
   - *Anfragetext*: **JSON** mit dem Feld `text` = *Bereitgestellte Eingabe*
   - und, falls du Schritt 2 hast, das Feld `standort` = *Aktueller Standort*
4. **Ergebnis anzeigen** mit *Inhalte von URL*. Siri liest es vor.
5. *(Optional, für echtes Hin und Her)* **Wenn** *Inhalte von URL* **endet mit** `?` →
   **Kurzbefehl ausführen**: *Theo*. Stellt Theo eine Rückfrage („Soll ich die Mail
   abschicken?“), hört Siri direkt wieder zu.

Dann noch zwei Einstellungen:
- Unter *Einstellungen → Siri* **„Siri bei gesperrtem Gerät“** einschalten.
- Für die Garmin die Uhr in Garmin Connect koppeln, inklusive Telefonie/Audio über Bluetooth. Das
  geht bei Uhren mit Mikrofon und Lautsprecher, z. B. fenix 8, Venu 3/4 oder vívoactive 6.

Tipp zum Testen: Ersetze in Schritt 1 *Nach Eingabe fragen* durch **Text diktieren**. Dann fällt das
„Ja?“ weg, und du redest direkt los.

### 4. Push-App ntfy (Erinnerungen und lange Antworten)

1. Die App **ntfy** installieren und auf *+* tippen.
2. Ein Thema mit einem zufälligen Namen abonnieren, z. B. `theo-k39fh2x8`. Der Name ist geheim,
   denn wer ihn kennt, kann mitlesen.
3. Denselben Namen als `NTFY_TOPIC` beim Server eintragen.

### 4b. Morgen-Briefing und andere feste Aufträge

Bei **cron-job.org**, wo schon der Wachhalte-Ping läuft, einen zweiten Job anlegen, z. B. werktags
um 7:00 Uhr mit dieser Adresse:
`https://DEINE-ADRESSE/auftrag?key=DEIN_TOKEN&text=briefing`

Dann kommt jeden Morgen ein Push mit Wetter, Terminen, wichtigen Mails, To-dos und Einkaufslisten.

- `text=abend` liefert einen Ausblick auf morgen.
- Hinter `text=` kann auch jeder beliebige Auftrag stehen, z. B.
  `text=Hab ich neue Mails von der Hausverwaltung? Wenn nein, schreib nur: nichts Neues`.

### 5. Google: Kalender, Gmail, Aufgaben, Kontakte, Gedächtnis, Einkaufslisten

1. Auf **console.cloud.google.com** ein neues Projekt anlegen, z. B. „Theo“.
2. Unter *APIs & Dienste → Bibliothek* diese vier APIs aktivieren: **Gmail API**,
   **Google Calendar API**, **Google Tasks API** und **People API**.
3. Unter *Google Auth Platform* bzw. *OAuth-Zustimmungsbildschirm*:
   - Typ *Extern*, App-Name „Theo“, deine Mailadresse eintragen.
   - **Wichtig:** Den Status auf **„In Produktion“** stellen. Bleibt er auf „Test“, läuft die
     Anmeldung nach 7 Tagen ab.
4. Unter *Clients* einen **OAuth-Client vom Typ „Desktop-App“** erstellen.
5. Auf dem Mac im Ordner `assistent` ausführen:
   ```bash
   python3 google_login.py
   ```
   Client-ID und Secret eingeben und dich im Browser anmelden. Bei „App nicht überprüft“ auf
   *Erweitert* und dann *Weiter* klicken, das ist deine eigene App.
6. `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` und `GOOGLE_REFRESH_TOKEN` beim Server eintragen.

Was Theo sich merkt, landet in Google Tasks in der Liste **„Theo – Gedächtnis“**. Dort kannst du es
jederzeit ansehen oder löschen. Ohne Google speichert er es in einer Datei, die bei Render nach
einem Neustart weg ist.

### 6. Yahoo Mail

1. Yahoo → *Kontosicherheit* → **App-Passwort erstellen**.
2. Beim Server eintragen:
   - `IMAP_ADRESSE` = deine Yahoo-Adresse,
   - `IMAP_PASSWORT` = das App-Passwort.

### 7. WhatsApp für die Meta-Brille

Die Meta-Brille lässt keine eigenen Sprachbefehle zu. Sie kann aber WhatsApp-Nachrichten schicken
und vorlesen. Deshalb bekommt Theo eine eigene, kostenlose Testnummer von Meta.

1. Auf **developers.facebook.com** → *App erstellen* → Typ *Business* → Produkt **WhatsApp**.
2. Unter *WhatsApp → API-Einrichtung*:
   - deine eigene Handynummer als Empfänger hinzufügen und bestätigen,
   - die **Telefonnummer-ID** notieren.
3. **Dauerhaften Token** erzeugen:
   - In den *Business-Einstellungen* unter *Systemnutzer* einen Nutzer anlegen.
   - Ihm die App zuweisen und einen Token mit `whatsapp_business_messaging` und
     `whatsapp_business_management` erzeugen.
4. Unter *App-Einstellungen → Allgemein* das **App-Geheimnis** notieren.
5. Beim Server eintragen:
   - `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID` und `WHATSAPP_APP_SECRET`,
   - `WHATSAPP_MEINE_NUMMER` (z. B. `+49170…`),
   - `WHATSAPP_VERIFY_TOKEN` (ein Wort, das du dir ausdenkst).
6. Unter *WhatsApp → Konfiguration → Webhook*:
   - URL `https://DEINE-ADRESSE/whatsapp` und dein Verify-Token eintragen,
   - dann **messages** abonnieren.
7. Die Testnummer als Kontakt **„Theo“** speichern und einmal „Hallo“ schreiben.
8. In der **Meta-AI-App** einstellen, dass eingehende Nachrichten angesagt bzw. vorgelesen werden.

Theo antwortet nur deiner Nummer, alle anderen werden ignoriert.

---

## So bauen wir Theo weiter aus

Das Prinzip: Theo erst mal im Alltag benutzen und notieren, was nervt oder fehlt. Dann bauen wir
genau das als Nächstes ein. Ideen für die nächsten Schritte:

| Idee | Aufwand | Anmerkung |
|---|---|---|
| **Bring!** statt Google Tasks für Einkaufslisten | klein | Falls du (oder jemand in deinem Haushalt) Bring! nutzt: geteilte Listen, schöne App. Läuft über eine inoffizielle, aber verbreitete Schnittstelle. |
| **Rewe-/DM-Warenkorb automatisch befüllen** | groß | Nur über ein Browser-Skript auf deinem Mac mit deinem Login, so wie der Wohnungs-Bot. Bricht, wenn die Shops etwas ändern, und verstößt gegen deren Regeln. |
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
| `GET /` | Lebenszeichen (für den Wachhalte-Ping) |

Aufbau:
- `agent.py`: Gespräch mit Claude,
- `tools.py`: Werkzeuge und Bestätigungen,
- `google.py`: Kalender, Gmail, Tasks, Kontakte,
- `imap.py`: Yahoo,
- `unterwegs.py`: Wetter, Orte, ÖPNV, Fahrzeit,
- `einkauf.py`: Einkaufslisten und Bestell-Links,
- `gedaechtnis.py`: was Theo sich merkt,
- `kanaele.py`: WhatsApp und Push.
