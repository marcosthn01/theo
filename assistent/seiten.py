"""Kleine Handy-Webseiten: Einrichtung pro Person, Übersicht für dich, gemeinsame Einkaufslisten."""

from __future__ import annotations

import json
from html import escape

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
        schritt1 = f"""<p>Damit du „Hey Siri, {a}“ sagen kannst. In der App <b>Kurzbefehle</b> auf <b>+</b> tippen, Name „{a}“:</p>
<ol><li><b>Nach Eingabe fragen</b> – Frage: <i>Ja?</i></li>
<li><b>Inhalte von URL abrufen</b> – diese Adresse einfügen, Methode <b>POST</b>, Anfragetext <b>JSON</b> mit Feld <i>text</i> = <i>Bereitgestellte Eingabe</i>:</li></ol>
{_kopierfeld('url', f'{basis}/frage?key={token}')}
<ol start="3"><li><b>Ergebnis anzeigen</b> – mit <i>Inhalte von URL</i></li>
<li>Optional: <b>Wenn</b> Inhalte von URL <b>endet mit</b> „?“ → <b>Kurzbefehl ausführen</b>: {a}</li></ol>
<p class="leise">Das ist die einfache Version mit Siri-Stimme. Die volle Version mit natürlicher Stimme, Gespräch und
WhatsApp-Schreiben baut {escape(hauptnutzer or 'der Einrichter')} einmal und teilt sie – dann steht hier ein Knopf.</p>"""
    teile.append(f'<div class="karte"><h2><span class="nr">1</span>Siri-Kurzbefehl</h2>{schritt1}'
                 f'<p class="leise">Danach: Einstellungen → Siri → „Siri bei gesperrtem Gerät“ einschalten. '
                 f'Garmin-Uhr: Sprachassistent der Uhr starten und „{a}“ sagen.</p></div>')

    teile.append(f"""<div class="karte"><h2><span class="nr">2</span>Push-Nachrichten</h2>
<p>Für Erinnerungen, das Morgen-Briefing und Antworten, die länger dauern.</p>
<a class="knopf" href="{NTFY_APP}">App „ntfy“ laden</a>
<p>In ntfy auf <b>+</b> tippen und dieses Thema abonnieren{'' if ntfy_server.rstrip('/') == 'https://ntfy.sh' else f' (Server: {escape(ntfy_server)})'}:</p>
{_kopierfeld('thema', ntfy_topic)}<p class="leise">Das Thema ist geheim – wer es kennt, kann mitlesen.</p></div>""")

    if google_moeglich:
        if google_verbunden:
            g = '<p class="ok">✓ Google ist verbunden: Kalender, Gmail, Kontakte, To-dos und Gedächtnis.</p>'
        else:
            g = (f'<p>Damit {a} deinen Kalender, deine Gmail-Mails, Kontakte und To-dos kennt. Google warnt '
                 '„App nicht überprüft“ – das ist unsere eigene App: <i>Erweitert</i> → <i>Weiter</i>.</p>'
                 f'<a class="knopf" href="{basis}/google/verbinden?key={token}">Mit Google verbinden</a>')
        teile.append(f'<div class="karte"><h2><span class="nr">3</span>Google (optional)</h2>{g}</div>')

    teile.append(f"""<div class="karte"><h2><span class="nr">{4 if google_moeglich else 3}</span>{a}-App</h2>
<p>Dein Tag auf einen Blick, die gemeinsamen Einkaufslisten zum Abhaken, was {a} über dich gelernt hat und was er
für dich geplant hat – plus ein Feld, um {a} zu schreiben. Öffnen, dann Teilen → <b>„Zum Home-Bildschirm“</b>.</p>
<a class="knopf" href="{basis}/app?key={token}">{a}-App öffnen</a></div>""")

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
try{{const r=await fetch('{basis}/frage?key={token}',{{method:'POST',headers:{{'Content-Type':'application/json'}},
body:JSON.stringify({{text:document.getElementById('frage').value,kanal:'Einrichtungsseite'}})}});a.textContent=await r.text()}}
catch(e){{a.textContent='Fehler: '+e}}}}"""
    return _seite(f"{assistent} einrichten", "".join(teile), js)


def verwaltung(*, assistent: str, basis: str, personen: list[dict], hinweise: list[str],
               stimmen: list[dict] | None = None, token: str = "") -> str:
    a = escape(assistent)
    teile = [f"<h1>{a} – Übersicht</h1><p class='leise'>Nur für dich. Schick jeder Person ihren eigenen Einrichtungs-Link.</p>"]
    for i, p in enumerate(personen):
        link = f"{basis}/einrichten?key={p['token']}"
        status = " · ".join(
            f"<span class='{'ok' if an else 'warn'}'>{escape(n)} {'✓' if an else '–'}</span>" for n, an in p["status"]
        )
        teile.append(f"""<div class="karte"><h2>{escape(p['name'] or 'Du')}{' (du)' if p['haupt'] else ''}</h2><p>{status}</p>
{_kopierfeld(f'link{i}', link)}<button class="knopf" onclick='teilen({json.dumps(a + " einrichten")},
{json.dumps(f"Hier richtest du {assistent} auf deinem iPhone ein:")},{json.dumps(link)})'>Link schicken</button></div>""")
    if hinweise:
        teile.append('<div class="karte"><h2>Noch offen</h2><ol>' + "".join(f"<li>{h}</li>" for h in hinweise) + "</ol></div>")
    namen = {"google": "Google Chirp 3 HD (gratis)", "openai": "OpenAI (wie ChatGPT)", "elevenlabs": "ElevenLabs",
             "edge": "Edge (kostenlos)"}
    for st in stimmen or []:
        if not st["aktiv"]:
            continue
        zeilen = []
        for wert, beschreibung in st["auswahl"]:
            src = f"{basis}/stimme/probe?key={token}&anbieter={st['anbieter']}&stimme={wert}"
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


APP_STIL = """
.app{padding:0 0 110px}
.app-kopf{display:flex;align-items:baseline;justify-content:space-between;margin:6px 0 10px}
.app-kopf h1{margin:0;font-size:28px;letter-spacing:-.01em}.datum{color:var(--leise);font-size:14px}
.frage{display:flex;gap:8px;position:sticky;top:env(safe-area-inset-top,0px);background:var(--bg);padding:8px 0;z-index:5}
.frage input{flex:1;min-width:0}.blase{background:var(--karte);border:1px solid var(--rand);border-radius:14px;padding:12px 14px;margin:6px 0 4px}
.blase .wer{font-size:12px;color:var(--leise);text-transform:uppercase;letter-spacing:.06em}
.reiter{position:fixed;left:0;right:0;bottom:0;background:var(--karte);border-top:1px solid var(--rand);display:flex;
justify-content:space-around;padding:8px max(8px,env(safe-area-inset-right,0px)) calc(8px + env(safe-area-inset-bottom,0px)) max(8px,env(safe-area-inset-left,0px));z-index:6}
.reiter button{background:none;border:0;color:var(--leise);font:600 12px -apple-system,sans-serif;display:flex;flex-direction:column;align-items:center;gap:2px;padding:4px 10px;cursor:pointer}
.reiter button .sym{font-size:20px;line-height:1}.reiter button[aria-selected=true]{color:var(--akzent)}
.ansicht[hidden]{display:none}.kacheln{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.kachel{background:var(--karte);border:1px solid var(--rand);border-radius:14px;padding:12px}
.kachel .gross{font-size:26px;font-weight:700;font-variant-numeric:tabular-nums}.kachel .klein{font-size:13px;color:var(--leise)}
.eintrag{display:flex;gap:10px;align-items:flex-start;padding:9px 0;border-bottom:1px solid var(--rand)}.eintrag:last-child{border-bottom:0}
.eintrag .zeit{min-width:3.4em;font-variant-numeric:tabular-nums;color:var(--leise);font-size:14px}.eintrag .text{flex:1;min-width:0}
.weg{background:none;border:0;color:var(--leise);font-size:18px;cursor:pointer;padding:0 4px}
.art{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--akzent);font-weight:700}
.neu{flex-wrap:wrap}.neu input[type=text]{flex:1 1 160px;min-width:0}.neu input[type=file]{flex:1 1 160px;min-width:0;font-size:14px}
"""


def app(*, assistent: str, basis: str, token: str, person: str, start: str = "heute") -> str:
    a = escape(assistent)
    inhalt = f"""<div class="app">
<div class="app-kopf"><h1>{a}</h1><span class="datum" id="datum"></span></div>
<form class="frage" id="frageform"><input type="text" id="fragefeld" placeholder="Sag {a}, was zu tun ist …" autocomplete="off" enterkeyhint="send">
<button class="knopf" style="margin:0" type="submit">↑</button></form><div id="gespraech"></div>

<section class="ansicht" id="v-heute"><div id="pushkarte"></div><div id="heute"><p class="leise">Lädt …</p></div></section>

<section class="ansicht" id="v-listen" hidden><div id="listen"></div>
<div class="karte"><h2>Neue Liste</h2><div class="neu"><input type="text" id="neuladen" placeholder="Laden, z. B. Ikea">
<input type="text" id="neuartikel" placeholder="Erster Artikel"><button class="knopf" id="neuliste" type="button">+</button></div></div></section>

<section class="ansicht" id="v-weiss" hidden><p class="leise">Das hat {a} über {escape(person or 'dich')} gelernt. Stimmt was nicht? Antippen ✕ – oder sag's {a} einfach.</p>
<div id="weiss"></div><div id="verbrauch"></div>
<div class="karte"><h2>Schreibstil lernen</h2><p class="leise">Damit {a} WhatsApps genau so schreibt wie du:
in WhatsApp den Chat öffnen → Name oben antippen → <b>Chat exportieren</b> → <b>Ohne Medien</b> → <b>In Dateien sichern</b>.
Dann hier hochladen. Der Chat wird einmal ausgewertet und nicht gespeichert – {a} merkt sich nur den Stil.</p>
<div class="neu"><input type="text" id="stilkontakt" placeholder="Kontakt, z. B. Schatz"></div>
<div class="neu"><input type="text" id="stilich" placeholder="Dein Name im Chat (falls nötig)"></div>
<div class="neu"><input type="file" id="stildatei" accept=".zip,.txt"><button class="knopf" id="stilknopf" type="button">Lernen</button></div>
<p id="stilerg" class="leise"></p></div></section>

<section class="ansicht" id="v-geplant" hidden><p class="leise">Erinnerungen und Nachkäufe, die {a} für dich im Blick hat.</p><div id="geplant"></div></section>
</div>
<nav class="reiter" role="tablist">
<button role="tab" data-ziel="heute"><span class="sym">☀︎</span>Heute</button>
<button role="tab" data-ziel="listen"><span class="sym">☰</span>Listen</button>
<button role="tab" data-ziel="weiss"><span class="sym">✦</span>{a} weiß</button>
<button role="tab" data-ziel="geplant"><span class="sym">◷</span>Geplant</button></nav>"""
    js = f"""const B={json.dumps(basis)},K={json.dumps(token)},START={json.dumps(start)};
async function api(pfad,opt){{const r=await fetch(B+pfad+(pfad.includes('?')?'&':'?')+'key='+encodeURIComponent(K),opt||{{}});
if(!r.ok)throw new Error((await r.text())||r.status);return r.headers.get('content-type','').includes('json')?r.json():r.text()}}
const post=(pfad,d)=>api(pfad,{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(d)}});
function el(tag,cls,text){{const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e}}
function karte(titel){{const k=el('div','karte');if(titel)k.append(el('h2',null,titel));return k}}
function zeigen(ziel){{document.querySelectorAll('.ansicht').forEach(v=>v.hidden=v.id!=='v-'+ziel);
document.querySelectorAll('.reiter button').forEach(b=>b.setAttribute('aria-selected',b.dataset.ziel===ziel));
try{{localStorage.setItem('theo-reiter',ziel)}}catch(e){{}}({{heute:heute,listen:listen,weiss:weiss,geplant:geplant}})[ziel]()}}
document.querySelectorAll('.reiter button').forEach(b=>b.onclick=()=>zeigen(b.dataset.ziel));
document.getElementById('datum').textContent=new Date().toLocaleDateString('de-DE',{{weekday:'long',day:'numeric',month:'long'}});

let spieler;document.getElementById('frageform').onsubmit=async ev=>{{ev.preventDefault();const f=document.getElementById('fragefeld');
const t=f.value.trim();if(!t)return;f.value='';const g=document.getElementById('gespraech');
const b=el('div','blase');b.append(el('div','wer','Du'),el('div',null,t));g.append(b);
const a=el('div','blase');a.append(el('div','wer',{json.dumps(assistent)}),el('div',null,'…'));g.append(a);
try{{const r=await post('/frage?format=json',{{text:t,kanal:'Theo-App'}});a.lastChild.textContent=r.antwort;
if(r.audio){{if(spieler)spieler.pause();spieler=new Audio(r.audio);spieler.play().catch(()=>{{}})}}
if(r.nachricht_an)a.append(el('div','leise','Nachrichten an '+r.nachricht_an+' gehen nur über den Siri-Kurzbefehl raus.'));
const aktiv=document.querySelector('.reiter [aria-selected=true]');if(aktiv)zeigen(aktiv.dataset.ziel)}}
catch(e){{a.lastChild.textContent='Fehler: '+e.message}}}};

async function heute(){{const box=document.getElementById('heute');let d;try{{d=await api('/api/heute')}}catch(e){{box.textContent='Fehler: '+e.message;return}}
box.innerHTML='';const kach=el('div','kacheln');
if(d.wetter){{const k=el('div','kachel');k.append(el('div','klein','Wetter'),el('div','gross',d.wetter.temperatur),el('div','klein',d.wetter.text));kach.append(k)}}
if(d.puls&&d.puls.recovery){{const k=el('div','kachel');k.append(el('div','klein','Recovery'),el('div','gross',d.puls.recovery.split(' ')[0]+' %'),el('div','klein',d.puls.training_heute||''));kach.append(k)}}
if(kach.children.length)box.append(kach);
const t=karte('Termine heute');if(!d.termine||!d.termine.length)t.append(el('p','leise',d.termine?'Keine Termine – freier Tag.':'Kalender nicht verbunden.'));
for(const x of d.termine||[]){{const z=el('div','eintrag');z.append(el('span','zeit',x.uhrzeit),el('span','text',x.titel+(x.ort?' · '+x.ort:'')));t.append(z)}}box.append(t);
if(d.aufgaben&&d.aufgaben.length){{const k=karte('Aufgaben');for(const x of d.aufgaben){{const z=el('div','eintrag');z.append(el('span','text',x.titel));k.append(z)}}box.append(k)}}
const offen=Object.entries(d.listen||{{}}).filter(([n,a])=>a.length);if(offen.length){{const k=karte('Einkaufen');
for(const[n,a]of offen){{const z=el('div','eintrag');z.append(el('span','zeit',(n.replace(/^Einkauf ?/,'')||'Allg.')),el('span','text',a.join(', ')));k.append(z)}}box.append(k)}}
if(d.geplant&&d.geplant.length){{const k=karte('Als Nächstes');for(const x of d.geplant){{const z=el('div','eintrag');z.append(el('span','zeit',x.wann),el('span','text',x.text));k.append(z)}}box.append(k)}}}}

async function listen(){{const box=document.getElementById('listen');let d;try{{d=await api('/api/listen')}}catch(e){{box.textContent='Fehler: '+e.message;return}}
box.innerHTML='';const namen=Object.keys(d);if(!namen.length)box.append(el('p','leise','Noch keine Listen. Sag z. B. „Tomaten auf die Rewe-Liste“.'));
for(const n of namen){{const k=karte(n.replace(/^Einkauf ?/,'')||'Allgemein');if(!d[n].length)k.append(el('p','leise','Alles erledigt ✓'));
for(const e of d[n]){{const z=el('div','zeile');const c=el('input');c.type='checkbox';c.id='c'+e.id;
c.onchange=async()=>{{z.style.opacity=.4;try{{await post('/api/listen/abhaken',{{liste:n,id:e.id}});z.remove()}}catch(x){{z.style.opacity=1;c.checked=false}}}};
const l=el('label',null,e.titel);l.htmlFor='c'+e.id;z.append(c,l);k.append(z)}}
const f=el('div','neu');const i=el('input');i.type='text';i.placeholder='Artikel hinzufügen';const b=el('button','knopf','+');
b.onclick=async()=>{{if(!i.value.trim())return;await post('/api/listen',{{laden:n,artikel:[i.value]}});listen()}};
i.onkeydown=ev=>{{if(ev.key==='Enter')b.onclick()}};f.append(i,b);k.append(f);box.append(k)}}}}
document.getElementById('neuliste').onclick=async()=>{{const l=document.getElementById('neuladen'),a=document.getElementById('neuartikel');
if(!l.value.trim()||!a.value.trim())return;await post('/api/listen',{{laden:l.value,artikel:[a.value]}});l.value='';a.value='';listen()}};

async function weiss(){{const box=document.getElementById('weiss'),vb=document.getElementById('verbrauch');let d;
try{{d=await api('/api/gedaechtnis')}}catch(e){{box.textContent='Fehler: '+e.message;return}}box.innerHTML='';vb.innerHTML='';
const titel={{regel:'So willst du\\'s haben',person:'Menschen',fakt:'Über dich',gewohnheit:'Gewohnheiten'}};
if(!d.eintraege.length)box.append(el('p','leise','Noch nichts – {a} lernt mit jedem Gespräch dazu.'));
for(const art of Object.keys(titel)){{const liste=d.eintraege.filter(e=>e.art===art);if(!liste.length)continue;const k=karte(titel[art]);
for(const e of liste){{const z=el('div','eintrag');const w=el('button','weg','✕');w.setAttribute('aria-label','Vergessen');
w.onclick=async()=>{{await api('/api/gedaechtnis/'+encodeURIComponent(e.id),{{method:'DELETE'}});z.remove()}};z.append(el('span','text',e.text),w);k.append(z)}}box.append(k)}}
if(d.verbrauch&&d.verbrauch.length){{const k=karte('Verbrauch, gelernt');for(const v of d.verbrauch){{const z=el('div','eintrag');
z.append(el('span','text',v.artikel+' hält ca. '+v.haelt_etwa_tage+' Tage'),el('span','zeit',new Date(v.naechstes_mal_leer).toLocaleDateString('de-DE',{{day:'numeric',month:'short'}})));k.append(z)}}vb.append(k)}}}}

async function geplant(){{const box=document.getElementById('geplant');let d;try{{d=await api('/api/geplant')}}catch(e){{box.textContent='Fehler: '+e.message;return}}
box.innerHTML='';if(!d.length){{box.append(el('p','leise','Nichts geplant.'));return}}const k=karte();
for(const p of d){{const z=el('div','eintrag');const w=el('button','weg','✕');w.setAttribute('aria-label','Löschen');
w.onclick=async()=>{{await api('/api/geplant/'+encodeURIComponent(p.id),{{method:'DELETE'}});z.remove()}};
const t=el('span','text');t.append(el('div','art',p.typ==='nachkauf'?'Nachkauf':'Erinnerung'),el('div',null,p.text));
z.append(el('span','zeit',new Date(p.wann).toLocaleString('de-DE',{{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}})),t,w);k.append(z)}}box.append(k)}}

function schluesselBytes(b){{const p='='.repeat((4-b.length%4)%4);const r=atob((b+p).replace(/-/g,'+').replace(/_/g,'/'));return Uint8Array.from([...r].map(c=>c.charCodeAt(0)))}}
const standalone=window.matchMedia('(display-mode: standalone)').matches||navigator.standalone;
async function push(){{const box=document.getElementById('pushkarte');box.innerHTML='';
if(!('serviceWorker' in navigator)){{return}}let reg;try{{reg=await navigator.serviceWorker.register('/sw.js');await navigator.serviceWorker.ready}}catch(e){{return}}
if(!('PushManager' in window)){{if(!standalone){{const k=karte('Mitteilungen von {a}');k.append(el('p','leise','Damit {a} dir Mitteilungen schicken kann: unten auf Teilen → „Zum Home-Bildschirm“, dann {a} von dort öffnen.'));box.append(k)}}return}}
const abo=await reg.pushManager.getSubscription();
if(abo){{post('/api/push/abo',abo.toJSON()).catch(()=>{{}});return}}
const k=karte('Mitteilungen von {a}');k.append(el('p','leise','Erinnerungen, Nachkäufe, Briefing und Antworten, die länger dauern – direkt als Mitteilung, ohne Extra-App.'));
const b=el('button','knopf','Mitteilungen erlauben');b.onclick=async()=>{{try{{const erlaubt=await Notification.requestPermission();
if(erlaubt!=='granted'){{b.textContent='Nicht erlaubt – in den iPhone-Einstellungen änderbar';return}}
const sk=await api('/api/push/schluessel');const neu=await reg.pushManager.subscribe({{userVisibleOnly:true,applicationServerKey:schluesselBytes(sk.schluessel)}});
await post('/api/push/abo',neu.toJSON());await post('/api/push/test',{{}});box.innerHTML=''}}catch(e){{b.textContent='Fehler: '+e.message}}}};
k.append(b);box.append(k)}}
push();
document.getElementById('stilknopf').onclick=async()=>{{const f=document.getElementById('stildatei').files[0],k=document.getElementById('stilkontakt').value.trim();
const erg=document.getElementById('stilerg');if(!f||!k){{erg.textContent='Bitte Kontakt eintragen und Datei wählen.';return}}erg.textContent='Lerne deinen Stil …';
try{{const r=await fetch(B+'/api/stil?key='+encodeURIComponent(K)+'&kontakt='+encodeURIComponent(k)+'&ich='+encodeURIComponent(document.getElementById('stilich').value.trim()),{{method:'POST',body:f}});
if(!r.ok)throw new Error(await r.text());const d=await r.json();erg.textContent='Gelernt aus '+d.anzahl+' Nachrichten: '+d.stil;weiss()}}
catch(e){{erg.textContent='Fehler: '+e.message}}}};
let start=START;try{{start=localStorage.getItem('theo-reiter')||START}}catch(e){{}}if(START==='listen')start='listen';zeigen(start);
document.addEventListener('visibilitychange',()=>{{if(!document.hidden){{const a=document.querySelector('.reiter [aria-selected=true]');if(a)zeigen(a.dataset.ziel)}}}});"""
    kopf = (f'<link rel="manifest" href="/manifest.webmanifest?key={escape(token)}">'
            '<link rel="apple-touch-icon" href="/apple-touch-icon.png"><meta name="theme-color" content="#2f6b4f">'
            f'<meta name="apple-mobile-web-app-title" content="{a}"><meta name="apple-mobile-web-app-status-bar-style" content="default">')
    return _seite(assistent, inhalt, js).replace("</style>", APP_STIL + "</style>", 1).replace("<title>", kopf + "<title>", 1)


def listen(*, assistent: str, basis: str, token: str, person: str = "") -> str:
    return app(assistent=assistent, basis=basis, token=token, person=person, start="listen")
