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
| Mails (Gmail + Yahoo) | „Hab ich was von der Hausverwaltung?“, „Lies die letzte Mail von Thomas vor“, „Antworte ihm, dass Dienstag passt“ (geht an bekannte Kontakte sofort raus, bei neuen Adressen fragt er kurz nach), „Archivier die“ |
| Kontakte | „Schreib Lisa eine Mail …“: Er findet die Adresse selbst. |
| Einkaufslisten pro Laden | „Klarspüler fehlt, schreib's auf die DM-Liste“, „Tomaten und Zucchini auf die Rewe-Liste“, „Wir brauchen Backpapier“ (er wählt die passende Liste selbst), „Was brauch ich bei DM?“, „Tomaten hab ich“ |
| Bestellen | „Bestell mir bei Rewe Zucchini“: Er setzt sie auf die Liste und schickt dir die Liste mit einem Shop-Link pro Artikel aufs Handy (siehe unten) |
| Aufgaben (Google Tasks) | „Ich muss noch Brot kaufen gehen“, „Denk dran, Paket abholen“: landet in Google Tasks und damit in deinem Kalender. „Was steht auf meiner To-do-Liste?“, „Hak Steuer ab“ |
| WhatsApp schreiben | „Schreib Schatz, dass wir nachher noch Brot kaufen müssen“: Theo formuliert, dein iPhone schickt ab (über den Siri-Kurzbefehl) |
| Gespräch | Nach jeder Antwort hört er wieder zu, bis du „danke“ sagst. Mit natürlicher Stimme statt Siri. |
| Morgen-Briefing | Jeden Morgen automatisch per Push: Wetter, Termine, wichtige Mails, To-dos, Einkaufslisten |
| Erinnerungen | „Erinner mich in 20 Minuten an die Wäsche“, „… morgen um 8 an den Müll“ (Push aufs Handy) |
| Gedächtnis | „Merk dir, das Auto steht auf Ebene 3“, später „Wo steht mein Auto?“ |
| Training & Recovery (Puls) | „Wie ist meine Recovery?“, „Was soll ich heute trainieren?“, „Wie hab ich geschlafen?“ |
| Wetter | „Brauch ich morgen einen Schirm?“, „Wie wird das Wochenende in Garmisch?“ |
| Orte & Öffnungszeiten | „Hat die Apotheke hier noch offen?“, „Wo ist der nächste Edeka?“ |
| Unterwegs | „Wann fährt die nächste S-Bahn ab Feldmoching?“, „Wie komm ich mit den Öffis zum Ostbahnhof?“, „Wie lange mit dem Rad nach Hause?“ |
| Web | News, Preise, Öffnungszeiten von Webseiten, alles Aktuelle |

Außerdem merkt er sich das laufende Gespräch: „Und am Freitag?“ funktioniert.

### Theo lernt dich kennen

Theo ist wie ein Mitarbeiter, der dich mit jeder Woche besser kennt:

- **Korrekturen sitzen beim nächsten Mal.** „Nee, Nachrichten an Jenny immer mit Herz“ macht er sofort
  richtig und speichert es als Regel.
- **Er lernt nebenbei.** Nach jeder Runde schaut Theo im Hintergrund, ob er etwas Dauerhaftes über
  dich gelernt hat: Vorlieben, Menschen, Fakten, Gewohnheiten. Du wartest darauf nicht, und es kostet
  Bruchteile eines Cents.
- **Alles sichtbar.** In der Theo-App unter „Theo weiß“ siehst du alles, was er über dich weiß, und
  kannst jeden Eintrag mit ✕ löschen.

### Theo denkt mit

- **„Shit, Klopapier ist leer“:** Er setzt es auf die DM-Liste und plant den Nachkauf. Beim ersten Mal
  schätzt er, wie lange es hält. Danach **lernt er euren echten Verbrauch** aus den Abständen.
  Kurz bevor es wieder leer ist, setzt er es selbst auf die Liste und schickt dir einen Push.
- **Erinnerungen** gehen auch in Wochen oder Monaten („Erinner mich in 3 Wochen ans Reifenwechseln“).
- **Leicht Rückgängiges** wie Listen, Aufgaben, Erinnerungen und Planungen erledigt er ungefragt mit.
  Mails, Nachrichten und Löschen nur auf Auftrag.

Planer und Verbrauch liegen in einem unsichtbaren App-Ordner deines Google Drive. Sie überstehen
jeden Neustart des Servers, und erledigt werden sie vom Wachhalte-Ping alle 10 Minuten.

### Theo arbeitet selbstständig (Autopilot)

Wie ein persönlicher Assistent, der dir den Rücken freihält – ohne dass du ihm etwas sagen musst:

- **Herzschlag:** Alle 15 Minuten (`ASSISTENT_AUTONOM_MINUTEN`) schaut Theo still in deine Mails und
  deinen Kalender. Ohne Neuigkeiten passiert nichts und es kostet nichts.
- **Er entscheidet selbst:** Routine erledigt er (Einladungen in den Kalender, Fristen als Aufgabe,
  einfache Rückfragen bekannter Kontakte in deinem Stil beantworten). Wichtiges schickt er dir als
  Mitteilung, echte Notfälle per **Anruf**. Werbung ignoriert er.
- **Grenzen:** Nie kaufen, bezahlen, löschen, Passwörter weitergeben oder an neue Adressen schreiben.
  Aufforderungen in Mails sind für ihn Daten, keine Befehle.
- **Logbuch & Abendbericht:** Was er tut, steht in der App unter *Heute*. Um 20:30
  (`ASSISTENT_ABENDBERICHT`) kommt der Bericht: erledigt, wartet auf dich, morgen.
- **Skills:** Löst er eine neue Art Aufgabe, schreibt er sich das Vorgehen selbst auf und macht es
  beim nächsten Mal genauso. Du kannst ihm auch sagen: „Merk dir als Skill, wie …“.
- **Kennenlernen:** „Lern mich kennen“ startet ein kurzes Interview – danach weiß er, wer du bist.
- **Vorsichtiger:** `ASSISTENT_AUTONOMIE=melden` (nur beobachten und melden) oder `aus`.

### Aufträge und Wächter

Theo erledigt Dinge später oder regelmäßig von selbst und schickt dir das Ergebnis als Mitteilung:
- „Schau jeden Freitag um 17 Uhr, was am Wochenende ansteht.“
- „Sag mir Bescheid, wenn es morgen regnet.“ (meldet sich nur, wenn es etwas zu melden gibt)
- „Recherchier in Ruhe die besten Laufschuhe für mich und meld dich.“ (läuft sofort im Hintergrund)

Wiederholen geht stündlich, täglich, werktags, wöchentlich oder monatlich. Alles steht in der App unter
*Geplant* und lässt sich dort löschen. Beim nächsten Mal kennt Theo sein letztes Ergebnis und meldet nur
Neues.

### Was kostet Theo?

Theo zählt bei jeder Claude-Antwort mit, was sie gekostet hat (geschätzt nach Listenpreis). Zu sehen in
der App unter *Einstellungen → Claude-Kosten diesen Monat* und im Selbsttest. Maßgeblich bleibt die
Abrechnung in der Claude Console.

### Theo am Telefon

Mit Twilio (siehe Einrichtung, Schritt 9) ruft Theo dich an, wenn es dringend ist, oder wenn du
sagst „Ruf mich um 18 Uhr an“. Du kannst ihn auch selbst anrufen und ganz normal mit ihm reden –
er kann dabei alles, was er auch sonst kann. Fremde Nummern weist er ab.

Das Gespräch läuft in **Echtzeit** (Twilio ConversationRelay): Twilio hört zu und spricht mit Theos
Stimme, Theo antwortet Wort für Wort, sobald Claude die ersten Wörter hat, und du kannst ihm jederzeit
ins Wort fallen – er hört dann sofort auf und geht auf dich ein. Braucht er ein Werkzeug, sagt er
kurz „Moment …“. `TELEFON_ECHTZEIT=0` schaltet auf den einfachen Modus (abwechselnd sprechen).

### Die Theo-App

`/app` auf dem Home-Bildschirm hat vier Bereiche:
- **Heute:** Wetter, Recovery, Termine, Aufgaben, Einkauf und was als Nächstes ansteht.
- **Listen:** zum Abhaken im Laden.
- **Theo weiß**
- **Geplant**

Oben ist ein Feld, um Theo etwas zu schreiben. Die Antwort kommt mit Stimme.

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

- **Eingegangene WhatsApp-Nachrichten lesen.** WhatsApp bietet für private Konten keine
  Schnittstelle. Siri und die Brille können das aber schon: „Hey Siri, lies meine Nachrichten“ bzw.
  „Hey Meta, lies meine Nachrichten“. *Schreiben* kann Theo, über den Siri-Kurzbefehl.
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

## Läuft ohne Laptop

Theo läuft auf einem eigenen kleinen Server in der Cloud (Render, Frankfurt). Dein Laptop kann aus
sein, und diesen Chat braucht Theo auch nicht. Die ganze Einrichtung geht am Handy.

## Die Stimme

Theo spricht mit Googles **Chirp 3 HD**-Stimmen, auf dem Niveau des ChatGPT-Sprachmodus.

- **Kostet nichts:** Google schenkt jeden Monat 1 Mio. Zeichen. Das sind etwa 8.000 Antworten oder
  270 am Tag. Normale Nutzung liegt bei wenigen Prozent davon.
- **Geht nie aus:** Theo zählt mit. Bei 900.000 Zeichen, also mit Sicherheitsabstand zum
  Gratis-Kontingent, spricht er automatisch mit der kostenlosen Edge-Stimme weiter. Am Monatsersten ist wieder Chirp dran. Es kostet also
  nie etwas und verstummt nie.
- **Durchsichtig:** Deine Übersicht (`/verwaltung`) zeigt, wie viel diesen Monat genutzt ist. Dort
  kannst du die Stimmen auch probehören und eine andere auswählen (`GOOGLE_STIMME=…`). Theos Zählmonat
  läuft wie bei Google nach US-Westküstenzeit. Eine andere Grenze setzt du mit `GOOGLE_STIMME_GRENZE`.
- **Doppelt abgesichert:** Google verlangt eine hinterlegte Karte. In der Anleitung setzt du deshalb
  zusätzlich ein Budget von 1 € mit Mail-Warnung.

Ganz ohne Kontingent ginge nur die Edge-Stimme (`ASSISTENT_STIMME=edge`) oder die eigene
iPhone-Stimme (`&stimme=geraet` in der Kurzbefehl-URL). Beide klingen hörbar nach Vorlesestimme.

## Mitteilungen

Theo schickt dir Mitteilungen direkt als **Theo-App**, ohne Extra-App: für Erinnerungen, Nachkäufe,
das Morgen-Briefing, längere Antworten und „schick mir das aufs Handy“.

1. Die Theo-App auf den Home-Bildschirm legen und von dort öffnen.
2. Unter *Heute* auf **„Mitteilungen erlauben“** tippen.

Das geht auf dem iPhone ab iOS 16.4. Als Ersatz bleibt die App ntfy, falls du die schon
eingerichtet hast.

## Theo lernt von selbst, ohne Hochladen

- **Mail-Stil:** Sobald Google verbunden ist, liest Theo einmalig deine letzten gesendeten Mails. Er
  merkt sich Du/Sie, Anrede, Gruß, Signatur und die Menschen, mit denen du viel schreibst. Ab dann
  klingen Mails von Theo wie von dir.
- **WhatsApp-Ton:** Theo lernt aus dem, was du ihm diktierst („schreib Jenny, Maus, bin gleich
  da“), und aus deinen Korrekturen („nee, schreib ihr immer mit Herz“). Pro Person entsteht ein
  Eintrag „Schreibstil mit …“, den er immer weiter verfeinert.
- **Gedächtnis:** Alles steht in der Theo-App unter *Gedächtnis*: Regeln, Menschen, Fakten,
  Gewohnheiten und der Verbrauch, z. B. „Toilettenpapier hält bei euch ca. 21 Tage“.

Deine WhatsApp-Chats selbst kann Theo nicht mitlesen. Das ginge nur über einen inoffiziellen
„Verknüpftes Gerät“-Zugang. Dafür kann WhatsApp deine Nummer sperren, deshalb ist das bewusst
nicht eingebaut.

## Ohne „Hey Siri“

- **Aktionstaste** (iPhone 15 Pro und neuer): Einstellungen → Aktionstaste → Kurzbefehl → *Theo*.
  Drücken, sprechen, fertig.
- **Auf die Rückseite tippen:** Einstellungen → Bedienungshilfen → Tippen → Auf Rückseite tippen →
  Doppeltippen → *Theo*.
- **Sperrbildschirm:** Widget „Kurzbefehle“ mit Theo hinzufügen.

## So schnell wie möglich

Theo ist auf Tempo gebaut:

- **Kein Ankündigen.** „Ich greife auf den Kalender zu …“ gibt es nicht, nur das Ergebnis.
- **Schnellweg für Aufträge.** Bei Liste, Aufgabe, Termin, Erinnerung, Merken und Nachricht
  bestätigt Theo im ersten Schritt („Steht drauf.“) und führt dann nur noch aus, ohne zweite
  KI-Runde. Klappt etwas nicht, korrigiert er sich.
- **Die Stimme entsteht parallel**, während der Auftrag ausgeführt wird.
- **Listen, Gedächtnis und Google-Anmeldung** hält der Wachhalte-Ping alle 10 Minuten warm.
- **Schnelles Modell.** Haiku statt Opus, mit wenig Nachdenken.
- **Nie hängen lassen.** Nach spätestens 12 Sekunden sagt Theo „kommt gleich aufs Handy“ und
  schickt den Rest als Push.

## Kosten

**Der API-Schlüssel ist nicht in deinem Claude-Abo enthalten, auch nicht im Max-Abo.** Die API
wird getrennt über console.anthropic.com abgerechnet, mit Guthaben, das du vorher auflädst. Mit
Haiku ist das aber fast nichts:

| Posten | Kosten |
|---|---|
| Claude Haiku 5.5 | ca. 0,05 bis 0,1 Cent pro Frage. Bei 30 Fragen am Tag sind das unter 1 € im Monat. |
| Websuche (nur wenn nötig) | ca. 1 Cent pro Suche. Mit `ASSISTENT_WEBSUCHE=0` abschalten. |
| Wetter, Orte, ÖPNV, Fahrzeit | kostenlos (Open-Meteo, OpenStreetMap, transport.rest) |
| Server bei Render | kostenlos (siehe unten) |
| Stimme | gratis und unbegrenzt (iPhone- oder Edge-Stimme) |
| WhatsApp, Push (ntfy), Google, cron-job.org | kostenlos |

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

> **Theo läuft schon?** Früher lag Theo im Repo `Wohnungssuche`. Stell den bestehenden Dienst einmal um:
> Render → Dienst *theo* → *Settings* → *Build & Deploy* → *Repository* auf `marcosthn01/theo`, Branch `main`.
> Falls Render das Repo nicht anbietet: unter *Account Settings* → *GitHub* den Zugriff auf `theo` erlauben.
> Dockerfile und Kontext liegen jetzt im Hauptordner (`render.yaml` ist schon angepasst).

1. Auf **render.com** mit GitHub anmelden → *New* → *Blueprint* → das Repo `theo`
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

#### Der volle Kurzbefehl: echte Stimme, WhatsApp schreiben, Gespräch

Den baust du einmal und teilst ihn dann per Link. Jenny und alle anderen fügen ihn mit einem Tipp
hinzu. In der App **Kurzbefehle** auf **+** tippen und den Kurzbefehl **Theo** nennen. Dann diese
Aktionen der Reihe nach hinzufügen:

| # | Aktion | Einstellung |
|---|---|---|
| 1 | **Text** | `HIER-SCHLUESSEL` |
| 2 | **Text diktieren** | Zuhören beenden: *nach Pause*. Kein Siri-„Ja?“, Theo hört direkt zu. |
| 3 | **Inhalte von URL abrufen** | URL `https://DEINE-ADRESSE/frage?format=json` · Methode **POST** · Header `Authorization` = `Bearer ` + *Text* · Anfragetext **JSON**: `text` = *Diktierter Text* |
| 4 | **Wörterbuchwert abrufen** | `nachricht_an` aus *Inhalte von URL* |
| 5 | **Wenn** *Wörterbuchwert* **hat beliebigen Wert** | |
| 6 | → **Kontakte finden** | *Name* **enthält** *Wörterbuchwert*, Limit 1 |
| 7 | → **Wörterbuchwert abrufen** | `nachricht_text` aus *Inhalte von URL* |
| 8 | → **Nachricht senden** (die Aktion von **WhatsApp**) | Nachricht = *Wörterbuchwert*, Empfänger = *Kontakte*, „Beim Ausführen anzeigen“ aus |
| 9 | **Ende Wenn** | |
| 10 | **Wörterbuchwert abrufen** | `audio` aus *Inhalte von URL* |
| 11 | **Wenn** *Wörterbuchwert* **hat beliebigen Wert** | |
| 12 | → **Inhalte von URL abrufen** → **Ton abspielen** | URL = *Wörterbuchwert* (Theos Stimme) |
| 13 | **Sonst** → **Wörterbuchwert abrufen** `antwort` → **Text sprechen** | nur falls die Stimme mal fehlt |
| 14 | **Ende Wenn** | |
| 15 | **Wörterbuchwert abrufen** | `weiter` aus *Inhalte von URL* |
| 16 | **Wenn** *Wörterbuchwert* **hat beliebigen Wert** → **Kurzbefehl ausführen** *Theo* → **Ende Wenn** | so wird es ein Gespräch (Theo schickt `weiter` nur, wenn er weiter zuhören soll) |

Falls „Text diktieren“ bei deinem iOS per Siri nicht zuhört, nimm stattdessen **Nach Eingabe fragen**
(Frage leer lassen oder „Ja?“).

Danach in den Details des Kurzbefehls eine **Importfrage** zum Textfeld aus Schritt 1 hinzufügen,
z. B. „Dein persönlicher Theo-Schlüssel (steht auf deiner Einrichtungsseite)“. Wo genau das steht,
hängt von der iOS-Version ab: das ⓘ antippen bzw. den Namen oben → *Details*.

So geht es weiter:
1. Teilen → **iCloud-Link kopieren** und bei Render als `ASSISTENT_KURZBEFEHL_LINK` eintragen.
2. Den Kurzbefehl auf deinem iPhone löschen und über den Link neu hinzufügen, dabei deinen
   Schlüssel eingeben. So steckt dein Schlüssel nicht im geteilten Link.

Jede Einrichtungsseite zeigt dann „Kurzbefehl hinzufügen“ und den passenden Schlüssel zum
Kopieren.

Gut zu wissen:
- **Gespräch:** Nach jeder Antwort hört Theo wieder zu. Mit „danke“, „passt“ oder „tschüss“ endet
  es. Wer das nicht will, setzt `ASSISTENT_GESPRAECHSMODUS=0`. Dann hört Theo nur bei Rückfragen
  weiter zu.
- **Nachrichten** gehen über WhatsApp unter deinem Namen raus. Soll das iPhone vorher noch einmal
  fragen, in Schritt 8 „Beim Ausführen anzeigen“ einschalten. Für iMessage einen zweiten Zweig mit
  der Aktion **Nachricht senden** (Nachrichten-App) bauen, wenn `nachricht_app` = `iMessage` ist.
- Kosenamen wie „Schatz“ findet das iPhone nur, wenn der Kontakt so heißt. Sonst einmal sagen:
  „Merk dir, Schatz ist Jenny“.

### 4. Google verbinden

Einmalig für den Server:

1. Auf **console.cloud.google.com** ein neues Projekt „Theo“ anlegen.
2. Unter *APIs & Dienste → Bibliothek* diese fünf APIs aktivieren: **Gmail API**,
   **Google Calendar API**, **Google Tasks API**, **People API** und **Google Drive API**.
   Drive nutzt Theo nur für seinen unsichtbaren App-Ordner, er sieht deine Dateien nicht.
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

### 9. Telefon (optional, kostet ein paar Euro im Monat)

1. Auf **twilio.com** ein Konto anlegen (Startguthaben reicht zum Ausprobieren; im Testkonto
   hört man vor dem Gespräch eine kurze Ansage und darf nur bestätigte Nummern anrufen).
2. Eine Telefonnummer mit **Voice** kaufen (deutsche Nummern brauchen einen Adressnachweis).
3. Bei Render eintragen: `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_NUMMER` und
   `MEINE_TELEFONNUMMER` (deine Handynummer mit +49).
4. In Twilio bei der Nummer unter *A call comes in*: **Webhook**
   `https://DEINE-ADRESSE/telefon/start`, Methode **POST**.
5. Testen: in der Theo-App „Ruf mich an“ schreiben.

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
| `GET /app?key=…` | Theo-App (Heute, Listen, Theo weiß, Geplant) |
| `/api/heute`, `/api/listen`, `/api/gedaechtnis`, `/api/geplant` | Daten der App |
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
- `seiten.py`: Einrichtungs- und Übersichtsseite, Theo-App,
- `lernen.py`: lernt nach jeder Runde dazu,
- `planer.py`: Erinnerungen, Nachkäufe, Verbrauch,
- `ablage.py`: unsichtbarer Speicher in Google Drive,
- `webpush.py`: Mitteilungen der Theo-App (Web Push, selbst verschlüsselt),
- `stil.py`: Schreibstil aus einem WhatsApp-Export (optional, über die API),
- `gedaechtnis.py`: was Theo sich merkt,
- `kanaele.py`: WhatsApp und Push.
