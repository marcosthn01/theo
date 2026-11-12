"""Kleine Handy-Webseiten: Einrichtung pro Person, Übersicht für dich, gemeinsame Einkaufslisten."""

from __future__ import annotations

import hashlib
import json
from html import escape
from pathlib import Path
from urllib.parse import quote


def _k(token: str) -> str:
    """Schlüssel sicher in eine Adresse einbauen (Render-Schlüssel enthalten +, / und =)."""
    return quote(token, safe="")

NTFY_APP = "https://apps.apple.com/app/ntfy/id1625396347"

STIL = """
:root{--bg:#f6f5f2;--karte:#fff;--text:#1d1c1a;--leise:#6b675f;--akzent:#2f6b4f;--rand:#e4e1da;--ok:#2f6b4f;--warn:#a5631c}
@media (prefers-color-scheme:dark){:root{--bg:#141413;--karte:#1f1e1c;--text:#f1efe9;--leise:#a8a49b;--akzent:#7cc4a0;--rand:#34322e;--ok:#7cc4a0;--warn:#e0a55a}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:16px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
main{max-width:560px;margin:0 auto;padding:20px 16px 60px}h1{font-size:26px;margin:8px 0 4px}h2{font-size:18px;margin:0 0 6px}
p{margin:6px 0}.leise{color:var(--leise);font-size:14px}.karte{background:var(--karte);border:1px solid var(--rand);border-radius:14px;padding:16px;margin:14px 0}
.nr{display:inline-flex;width:26px;height:26px;border-radius:50%;background:var(--akzent);color:var(--bg);align-items:center;justify-content:center;font-weight:700;font-size:14px;margin-right:8px}
.knopf{display:inline-block;background:var(--akzent);color:var(--bg);border:0;border-radius:10px;padding:11px 16px;font-size:16px;font-weight:600;text-decoration:none;margin:6px 6px 0 0;cursor:pointer}
.knopf.zweit{background:transparent;color:var(--akzent);border:1px solid var(--akzent)}
code,.feld{display:block;background:var(--bg);border:1px solid var(--rand);border-radius:8px;padding:9px 10px;font:14px ui-monospace,Menlo,monospace;word-break:break-all;margin-top:6px}
.ok{color:var(--ok);font-weight:600}.warn{color:var(--warn);font-weight:600}ol{padding-left:20px;margin:6px 0}li{margin:3px 0}
input[type=text]{width:100%;padding:11px;border-radius:10px;border:1px solid var(--rand);background:var(--bg);color:var(--text);font-size:16px}
.zeile{display:flex;gap:8px;align-items:center;padding:9px 0;border-bottom:1px solid var(--rand)}.zeile:last-child{border-bottom:0}
.zeile input{width:22px;height:22px;accent-color:var(--akzent)}.zeile label{flex:1}.neu{display:flex;gap:8px;margin-top:10px}.neu .knopf{margin:0}
"""

KOPIER_JS = """
function kopieren(id,btn){const t=document.getElementById(id).textContent;navigator.clipboard.writeText(t).then(()=>{const a=btn.textContent;btn.textContent='Kopiert ✓';setTimeout(()=>btn.textContent=a,1500)})}
function teilen(titel,text,url){if(navigator.share){navigator.share({title:titel,text:text,url:url}).catch(()=>{})}else{navigator.clipboard.writeText(url);alert('Link kopiert')}}
"""


def _seite(titel: str, inhalt: str, js: str = "") -> str:
    return f"""<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<meta name="apple-mobile-web-app-capable" content="yes"><title>{escape(titel)}</title><style>{STIL}</style></head>
<body><main>{inhalt}</main><script>{KOPIER_JS}{js}</script></body></html>"""


def _kopierfeld(fid: str, wert: str) -> str:
    return f'<code id="{fid}">{escape(wert)}</code><button class="knopf zweit" onclick="kopieren(\'{fid}\',this)">Kopieren</button>'


def einrichten(*, assistent: str, person: str, token: str, basis: str, kurzbefehl_link: str, ntfy_topic: str,
               ntfy_server: str, google_moeglich: bool, google_verbunden: bool, whatsapp_nummer_theo: str,
               whatsapp_eingerichtet: bool, hauptnutzer: str, ist_haupt: bool) -> str:
    a, p = escape(assistent), escape(person or "du")
    teile = [f"<h1>{a} einrichten</h1><p class='leise'>Für {p}. Dauert etwa 5 Minuten, alles am iPhone. "
             f"Diese Seite ist persönlich: bitte nicht weiterschicken.</p>"]

    if kurzbefehl_link:
        schritt1 = f"""<p>Damit du „Hey Siri, {a}“ sagen kannst.</p>
<a class="knopf" href="{escape(kurzbefehl_link)}">Kurzbefehl hinzufügen</a>
<p>Beim Hinzufügen fragt das iPhone nach deinem Schlüssel. Füge diesen ein:</p>{_kopierfeld('schluessel', token)}"""
    else:
        schritt1 = f"""<p>Damit du „Hey Siri, {a}“ sagen kannst. App <b>Kurzbefehle</b> → <b>+</b> → Name „{a}“, dann der Reihe nach:</p>
<ol><li><b>Text</b> → deinen Schlüssel einfügen:</li></ol>{_kopierfeld('schluessel', token)}
<ol start="2"><li><b>Text diktieren</b> (Zuhören beenden: <i>nach Pause</i>)</li>
<li><b>Inhalte von URL abrufen</b> → URL (unten) · Methode <b>POST</b> · Header <i>Authorization</i> = <i>Bearer </i>+ Variable <i>Text</i> · Anfragetext <b>JSON</b>: <i>text</i> = <i>Diktierter Text</i></li></ol>
{_kopierfeld('url', f'{basis}/frage?format=json')}
<ol start="4"><li><b>Wörterbuchwert abrufen</b> → <i>nachricht_an</i></li>
<li><b>Wenn</b> Wörterbuchwert <b>hat beliebigen Wert</b>: <b>Kontakte finden</b> (Name enthält Wörterbuchwert, Limit 1) →
<b>Wörterbuchwert abrufen</b> <i>nachricht_text</i> aus <i>Inhalte von URL</i> → <b>Nachricht senden</b> (die von <b>WhatsApp</b>) an <i>Kontakte</i> · <b>Ende Wenn</b></li>
<li><b>Wörterbuchwert abrufen</b> <i>audio</i> aus <i>Inhalte von URL</i> → <b>Wenn</b> hat beliebigen Wert: <b>Inhalte von URL abrufen</b> (Wörterbuchwert) → <b>Ton abspielen</b> ·
<b>Sonst</b>: Wörterbuchwert <i>antwort</i> → <b>Text sprechen</b> · <b>Ende Wenn</b></li>
<li><b>Wörterbuchwert abrufen</b> <i>weiter</i> aus <i>Inhalte von URL</i> → <b>Wenn</b> hat beliebigen Wert → <b>Kurzbefehl ausführen</b> „{a}“ · <b>Ende Wenn</b></li></ol>
<p class="leise">Einfacher: {escape(hauptnutzer or 'der Einrichter')} teilt den fertigen Kurzbefehl per Link – dann steht hier ein Knopf.</p>"""
    befehl = (f'cd ~/Downloads && rm -f theo-roh.shortcut {assistent}.shortcut && curl -fsSL "{basis}/kurzbefehl.shortcut?key={_k(token)}" -o theo-roh.shortcut '
              f'&& shortcuts sign -m anyone -i theo-roh.shortcut -o {assistent}.shortcut && open {assistent}.shortcut')
    schritt1 += (f'<p><b>Fertig zum Hinzufügen (am Mac, 1 Minute):</b> Programm <i>Terminal</i> öffnen, diesen Befehl '
                 f'einfügen, Enter. Dann „Kurzbefehl hinzufügen“ – er erscheint per iCloud auch auf dem iPhone.</p>'
                 f'{_kopierfeld("befehl_mac", befehl)}')
    schritt1 += (f'<p><b>Am einfachsten – Theo spricht direkt:</b> Kurzbefehl aus 4 Blöcken: <i>Wiederholen</i> → '
                 f'<i>Text diktieren</i> → <i>Inhalte von URL abrufen</i> (POST, JSON: text = Diktierter Text) mit dieser Adresse '
                 f'→ <i>Ton abspielen</i>. Ganz am Ende: <i>Nichts</i>.</p>'
                 f'{_kopierfeld("url_sprache", f"{basis}/frage?format=mp3&key={_k(token)}")}')
    schritt1 += (f'<p><b>Einfacher (Schlüssel steckt schon drin):</b> Im Block <i>Inhalte von URL abrufen</i> diese Adresse '
                 f'einsetzen – dann ist der Header egal.</p>{_kopierfeld("url_mit_schluessel", f"{basis}/frage?format=json&key={_k(token)}")}')
    teile.append(f'<div class="karte"><h2><span class="nr">1</span>Siri-Kurzbefehl</h2>{schritt1}'
                 f'<p class="leise">Danach: Einstellungen → Siri → „Siri bei gesperrtem Gerät“ einschalten. '
                 f'Garmin-Uhr: Sprachassistent der Uhr starten und „{a}“ sagen.</p></div>')

    teile.append(f"""<div class="karte"><h2><span class="nr">2</span>{a}-App & Mitteilungen</h2>
<p>Dein Tag auf einen Blick, die gemeinsamen Einkaufslisten, was {a} über dich gelernt hat, was er geplant hat –
und seine Mitteilungen (Erinnerungen, Nachkäufe, Briefing).</p>
<ol><li>Öffnen und unten auf <b>Teilen → „Zum Home-Bildschirm“</b></li>
<li>{a} <b>vom Home-Bildschirm</b> öffnen → <b>„Mitteilungen erlauben“</b></li></ol>
<a class="knopf" href="{basis}/app?key={_k(token)}">{a}-App öffnen</a>
<p class="leise">Alternativ für Mitteilungen: App „ntfy“ und dieses geheime Thema abonnieren:</p>{_kopierfeld('thema', ntfy_topic)}</div>""")

    if google_moeglich:
        if google_verbunden:
            g = '<p class="ok">✓ Google ist verbunden: Kalender, Gmail, Kontakte, To-dos und Gedächtnis.</p>'
        else:
            g = (f'<p>Damit {a} deinen Kalender, deine Gmail-Mails, Kontakte und To-dos kennt. Google warnt '
                 '„App nicht überprüft“ – das ist unsere eigene App: <i>Erweitert</i> → <i>Weiter</i>.</p>'
                 f'<a class="knopf" href="{basis}/google/verbinden?key={_k(token)}">Mit Google verbinden</a>')
        teile.append(f'<div class="karte"><h2><span class="nr">3</span>Google (optional)</h2>{g}</div>')

    if whatsapp_nummer_theo:
        if whatsapp_eingerichtet:
            w = (f"<p>Speichere diese Nummer als Kontakt <b>„{a}“</b> und schreib einmal „Hallo“. Dann geht: "
                 f"„Hey Meta, schick {a} auf WhatsApp: …“</p>{_kopierfeld('wa', whatsapp_nummer_theo)}")
        else:
            w = f"<p>Sag {escape(hauptnutzer or 'dem Einrichter')} deine Handynummer, damit {a} dir auf WhatsApp antworten darf.</p>"
        teile.append(f'<div class="karte"><h2>Meta-Brille / WhatsApp (optional)</h2>{w}</div>')

    teile.append(f"""<div class="karte"><h2>Ausprobieren</h2><p>Sag „Hey Siri, {a}“ und dann z. B. „Was steht heute an?“ –
oder teste hier:</p><input type="text" id="frage" value="Hallo {a}, was kannst du alles?">
<button class="knopf" onclick="testen()">Fragen</button><p id="antwort"></p></div>""")
    js = f"""async function testen(){{const a=document.getElementById('antwort');a.textContent='…';
try{{const r=await fetch('{basis}/frage?key={_k(token)}',{{method:'POST',headers:{{'Content-Type':'application/json'}},
body:JSON.stringify({{text:document.getElementById('frage').value,kanal:'Einrichtungsseite'}})}});a.textContent=await r.text()}}
catch(e){{a.textContent='Fehler: '+e}}}}"""
    return _seite(f"{assistent} einrichten", "".join(teile), js)


def verwaltung(*, assistent: str, basis: str, personen: list[dict], hinweise: list[str],
               stimmen: list[dict] | None = None, token: str = "", stimme_verbrauch: dict | None = None) -> str:
    a = escape(assistent)
    teile = [f"<h1>{a} – Übersicht</h1><p class='leise'>Nur für dich. Schick jeder Person ihren eigenen Einrichtungs-Link.</p>"]
    for i, p in enumerate(personen):
        link = f"{basis}/einrichten?key={_k(p['token'])}"
        status = " · ".join(
            f"<span class='{'ok' if an else 'warn'}'>{escape(n)} {'✓' if an else '–'}</span>" for n, an in p["status"]
        )
        teile.append(f"""<div class="karte"><h2>{escape(p['name'] or 'Du')}{' (du)' if p['haupt'] else ''}</h2><p>{status}</p>
{_kopierfeld(f'link{i}', link)}<button class="knopf" onclick='teilen({json.dumps(a + " einrichten")},
{json.dumps(f"Hier richtest du {assistent} auf deinem iPhone ein:")},{json.dumps(link)})'>Link schicken</button></div>""")
    if hinweise:
        teile.append('<div class="karte"><h2>Noch offen</h2><ol>' + "".join(f"<li>{h}</li>" for h in hinweise) + "</ol></div>")
    if stimme_verbrauch:
        z, g = stimme_verbrauch["zeichen"], stimme_verbrauch["grenze"]
        prozent = round(100 * z / g, 1) if g else 0
        teile.append(f"""<div class="karte"><h2>Stimme diesen Monat</h2>
<p><b>{z:,} von {g:,} Zeichen</b> ({prozent} %) des Gratis-Kontingents genutzt – etwa {z // 120:,} Antworten.</p>
<p class="leise">An der Grenze spricht {escape(assistent)} automatisch mit der Ersatzstimme weiter. Es kostet also nie etwas
und hört nie auf zu sprechen. Am Monatsersten geht der Zähler wieder auf null.</p></div>""".replace(",", "."))
    namen = {"google": "Google Chirp 3 HD (gratis)", "openai": "OpenAI (wie ChatGPT)", "elevenlabs": "ElevenLabs",
             "edge": "Edge (kostenlos)"}
    for st in stimmen or []:
        if not st["aktiv"]:
            continue
        zeilen = []
        for wert, beschreibung in st["auswahl"]:
            src = f"{basis}/stimme/probe?key={_k(token)}&anbieter={st['anbieter']}&stimme={wert}"
            gewaehlt = " <span class='ok'>✓ eingestellt</span>" if wert == st["gewaehlt"] else ""
            zeilen.append(f"<div class='zeile'><label><b>{escape(beschreibung)}</b>{gewaehlt}<br>"
                          f"<span class='leise'>{escape(st['variable'])}={escape(wert)}</span></label>"
                          f"<button class='knopf zweit' onclick=\"hoeren(this,'{escape(src)}')\">▶︎</button></div>")
        kopf = namen[st["anbieter"]] + (" – <span class='ok'>wird benutzt</span>" if st["haupt"] else "")
        teile.append(f"<div class='karte'><h2>Stimme: {kopf}</h2><p class='leise'>Antippen zum Probehören. "
                     f"Gefällt dir eine, die Zeile bei Render als Variable eintragen.</p>{''.join(zeilen)}</div>")
    js = """let spieler;function hoeren(btn,src){if(spieler)spieler.pause();btn.textContent='…';spieler=new Audio(src);
spieler.onplaying=()=>btn.textContent='❚❚';spieler.onended=()=>btn.textContent='▶︎';
spieler.onerror=()=>{btn.textContent='✗'};spieler.play().catch(()=>{btn.textContent='✗'})}"""
    return _seite(f"{assistent} – Übersicht", "".join(teile), js)


def google_fertig(*, assistent: str, person: str, variable: str, wert: str, ist_haupt: bool, hauptnutzer: str) -> str:
    wem = "bei Render unter Environment" if ist_haupt else f"– schick ihn {escape(hauptnutzer or 'dem Einrichter')}, der trägt ihn bei Render ein"
    inhalt = f"""<h1>Fast geschafft ✓</h1><p>Google hat {escape(assistent)} den Zugriff erlaubt. Ein letzter Schritt:
diesen Wert {wem} als <b>{escape(variable)}</b> eintragen.</p><div class="karte"><h2>{escape(variable)}</h2>
{_kopierfeld('wert', wert)}<button class="knopf" onclick='teilen({json.dumps(variable)},{json.dumps(f"{variable}={wert}")},"")'>Teilen</button>
<p class="leise">Wie ein Passwort behandeln. Nach dem Eintragen startet der Server neu und {escape(assistent)} kennt
{'deinen' if person else 'den'} Kalender, Mails, Kontakte und To-dos.</p></div>"""
    return _seite("Google verbunden", inhalt)


def start(*, assistent: str) -> str:
    """Startseite: Schlüssel einfügen statt Links zusammenbauen."""
    a = escape(assistent)
    inhalt = f"""<h1>{a} läuft ✓</h1><p class="leise">Füg deinen Schlüssel ein – dann geht's direkt zu deiner Einrichtung.
Den Schlüssel findest du bei Render → Dienst „theo“ → Environment → ASSISTENT_TOKEN (Auge antippen).</p>
<div class="karte"><form id="f"><label for="k"><b>Dein Schlüssel</b></label>
<input type="text" id="k" autocomplete="off" autocapitalize="off" autocorrect="off" spellcheck="false" placeholder="hier einfügen"
style="width:100%;padding:12px;border-radius:10px;border:1px solid var(--rand);background:var(--bg);color:var(--text);font-size:16px;margin-top:8px">
<button class="knopf" type="submit" style="margin-top:12px">Weiter</button>
<p class="leise" id="hinweis"></p></form></div>"""
    js = """document.getElementById('f').onsubmit=e=>{e.preventDefault();const k=document.getElementById('k').value.trim();
if(!k){document.getElementById('hinweis').textContent='Bitte zuerst den Schlüssel einfügen.';return}
if(k.startsWith('sk-ant')){document.getElementById('hinweis').textContent='Das ist der Claude-Schlüssel. Hier gehört dein Theo-Schlüssel hin: Render → theo → Environment → ASSISTENT_TOKEN.';return}
location.href='/einrichten?key='+encodeURIComponent(k)};"""
    return _seite(assistent, inhalt, js)


def fehler(text: str) -> str:
    return _seite("Fehler", f"<h1>Hoppla</h1><div class='karte'><p>{escape(text)}</p></div>")


SERVICE_WORKER = """
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('push', e => {
  let d = {};
  try { d = e.data.json(); } catch (_) { d = { titel: 'Theo', text: e.data ? e.data.text() : '' }; }
  e.waitUntil(self.registration.showNotification(d.titel || 'Theo', {
    body: d.text || '', icon: '/icon-192.png', badge: '/icon-192.png', data: { url: d.url || '' }
  }));
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const url = e.notification.data && e.notification.data.url;
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(fenster => {
    for (const f of fenster) { if ('focus' in f) return f.focus(); }
    if (url) return self.clients.openWindow(url);
  }));
});
"""


_STATISCH = Path(__file__).parent / "statisch"


def _version(datei: str) -> str:
    """Kurzer Fingerabdruck, damit das iPhone nach einem Update sofort die neue Datei lädt."""
    try:
        return hashlib.sha1((_STATISCH / datei).read_bytes()).hexdigest()[:10]
    except OSError:
        return "0"


def app(*, assistent: str, basis: str, token: str, person: str, start: str = "chat") -> str:
    """Die Theo-App: eine Seite, fünf Reiter. Aussehen und Logik stehen in statisch/app.css und app.js."""
    a = escape(assistent)
    konfig = json.dumps({"basis": basis, "key": token, "name": assistent, "person": person, "start": start,
                         "einrichten": f"{basis}/einrichten?key={_k(token)}"}).replace("</", "<\\/")
    nav = lambda klein, rechts="": (f'<div class="ptr"><span class="ico">{_ICO_LADEN}</span></div>'
                                    f'<div class="nav"><div class="links"></div><div class="klein">{klein}</div>'
                                    f'<div class="rechts">{rechts}</div></div>')
    plus = lambda id_, label: f'<button class="knopf-nav fuell" id="{id_}" aria-label="{label}">{_ICO_PLUS}</button>'
    zahnrad = f'<button class="knopf-nav einstellungen" aria-label="Einstellungen">{_ICO_ZAHNRAD}</button>'
    return f"""<!doctype html><html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no,viewport-fit=cover">
<meta name="robots" content="noindex"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="{a}"><meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta name="theme-color" content="#f2f2f7" media="(prefers-color-scheme: light)"><meta name="theme-color" content="#000000" media="(prefers-color-scheme: dark)">
<meta name="format-detection" content="telephone=no">
<link rel="manifest" href="/manifest.webmanifest?key={_k(token)}"><link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="stylesheet" href="/app.css?v={_version('app.css')}"><title>{a}</title></head><body>

<section class="view" id="v-chat" hidden>
  <header class="chat-kopf"><div class="avatar">{escape(assistent[:1])}</div>
    <div class="wer"><div class="name">{a}</div><div class="status" id="chat-status">online</div></div>
    <button class="knopf-nav" id="anrufen" aria-label="{a} anrufen">{_ICO_HOERER}</button>
    <button class="knopf-nav" id="ton" aria-label="Vorlesen"></button>{zahnrad}</header>
  <div class="verlauf" id="verlauf" aria-live="polite"></div>
  <div class="composer"><textarea id="fragefeld" rows="1" placeholder="Schreib {a} …" enterkeyhint="send" autocomplete="off" autocapitalize="sentences"></textarea>
    <button class="rund mikro" id="mikro" aria-label="Diktieren" hidden>{_ICO_MIKRO}</button>
    <button class="rund senden" id="senden" aria-label="Senden" disabled>{_ICO_HOCH}</button></div>
</section>

<section class="view" id="v-heute" hidden><div class="inhalt">{nav("Heute", zahnrad)}
  <h1 class="titel-gross" id="heute-gruss">Heute</h1><p class="untertitel" id="heute-datum"></p>
  <div id="pushkarte"></div><div id="heute"></div></div></section>

<section class="view" id="v-listen" hidden><div class="inhalt">{nav("Listen", plus("neue-liste", "Neue Liste"))}
  <h1 class="titel-gross">Listen</h1><p class="untertitel">Gemeinsam mit allen, die {a} benutzen. Abhaken, ergänzen – oder einfach sagen.</p>
  <div id="listen"></div></div></section>

<section class="view" id="v-gedaechtnis" hidden><div class="inhalt">{nav("Gedächtnis", plus("neu-merken", "Etwas merken"))}
  <h1 class="titel-gross">Gedächtnis</h1><p class="untertitel">Was {a} über {escape(person or "dich")} weiß – von selbst gelernt oder von dir gesagt. Stimmt was nicht? Antippen und vergessen.</p>
  <div class="suche"><span class="ico">{_ICO_LUPE}</span><input class="feld" id="ged-suche" type="search" placeholder="Suchen" autocomplete="off"></div>
  <div id="gedaechtnis"></div></div></section>

<section class="view" id="v-geplant" hidden><div class="inhalt">{nav("Geplant", plus("neu-erinnerung", "Neue Erinnerung"))}
  <h1 class="titel-gross">Geplant</h1><p class="untertitel">Erinnerungen und Nachkäufe, an die {a} für dich denkt.</p>
  <div id="geplant"></div></div></section>

<nav class="tabbar" role="tablist">
  <button role="tab" data-ziel="chat" data-ico="chat"><span class="ico"></span>{a}</button>
  <button role="tab" data-ziel="heute" data-ico="sonne"><span class="ico"></span>Heute</button>
  <button role="tab" data-ziel="listen" data-ico="liste"><span class="ico"></span>Listen</button>
  <button role="tab" data-ziel="gedaechtnis" data-ico="funke"><span class="ico"></span>Gedächtnis</button>
  <button role="tab" data-ziel="geplant" data-ico="uhr"><span class="ico"></span>Geplant</button>
</nav>
<script>window.THEO={konfig};</script><script src="/app.js?v={_version('app.js')}"></script></body></html>"""


def _svg(pfad: str, breite: str = "1.9") -> str:
    return (f'<svg viewBox="0 0 24 24" width="1em" height="1em" fill="none" stroke="currentColor" stroke-width="{breite}" '
            f'stroke-linecap="round" stroke-linejoin="round">{pfad}</svg>')


_ICO_HOERER = ('<svg viewBox="0 0 24 24" width="1em" height="1em"><path fill="currentColor" d="M6.6 10.8a15.2 15.2 0 0 0 6.6 '
               '6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 '
               '.4 1 1 0 1.3.2 2.5.6 3.6.1.3 0 .7-.2 1z"/></svg>')
_ICO_PLUS = _svg('<path d="M12 5v14M5 12h14"/>', "2.4")
_ICO_HOCH = _svg('<path d="M12 19V5M5.5 11.5 12 5l6.5 6.5"/>', "2.6")
_ICO_MIKRO = _svg('<rect x="9" y="2.8" width="6" height="11.5" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5v3.5"/>')
_ICO_LUPE = _svg('<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/>')
_ICO_LADEN = _svg('<path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 5v6h-6"/>')
_ICO_ZAHNRAD = _svg('<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.6 1.6 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.6 1.6 0 0 0-1.8-.3 1.6 1.6 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.6 1.6 0 0 0-1-1.5 1.6 1.6 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.6 1.6 0 0 0 .3-1.8 1.6 1.6 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.6 1.6 0 0 0 1.5-1 1.6 1.6 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.6 1.6 0 0 0 1.8.3H9a1.6 1.6 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.6 1.6 0 0 0 1 1.5 1.6 1.6 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.6 1.6 0 0 0-.3 1.8V9a1.6 1.6 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.6 1.6 0 0 0-1.5 1z"/>', "1.7")


def listen(*, assistent: str, basis: str, token: str, person: str = "") -> str:
    return app(assistent=assistent, basis=basis, token=token, person=person, start="listen")
