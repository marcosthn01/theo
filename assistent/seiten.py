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

    teile.append(f"""<div class="karte"><h2><span class="nr">{4 if google_moeglich else 3}</span>Einkaufslisten</h2>
<p>Die gemeinsamen Listen zum Abhaken im Laden. Öffnen, dann Teilen → <b>„Zum Home-Bildschirm“</b>.</p>
<a class="knopf" href="{basis}/listen?key={token}">Einkaufslisten öffnen</a></div>""")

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
    namen = {"openai": "OpenAI (wie ChatGPT)", "elevenlabs": "ElevenLabs", "edge": "Edge (kostenlos)"}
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


def listen(*, assistent: str, basis: str, token: str) -> str:
    inhalt = f"""<h1>Einkaufslisten</h1><p class="leise">Gemeinsam mit allen, die {escape(assistent)} nutzen. Antippen = gekauft.</p>
<div id="listen"><p class="leise">Lädt …</p></div>
<div class="karte"><h2>Neue Liste</h2><div class="neu"><input type="text" id="neuladen" placeholder="Laden, z. B. Ikea">
<button class="knopf" onclick="neueListe()">Anlegen</button></div></div>"""
    js = f"""const B={json.dumps(basis)},K={json.dumps(token)};
async function api(pfad,daten){{const r=await fetch(B+pfad+'?key='+encodeURIComponent(K),daten?{{method:'POST',
headers:{{'Content-Type':'application/json'}},body:JSON.stringify(daten)}}:{{}});if(!r.ok)throw new Error(await r.text());return r.json()}}
function el(tag,attrs,text){{const e=document.createElement(tag);Object.assign(e,attrs||{{}});if(text!=null)e.textContent=text;return e}}
async function laden(){{const box=document.getElementById('listen');let d;try{{d=await api('/api/listen')}}catch(e){{box.textContent='Fehler: '+e.message;return}}
box.innerHTML='';const namen=Object.keys(d);if(!namen.length)box.append(el('p',{{className:'leise'}},'Noch keine Listen. Sag z. B. „Hey Siri, {escape(assistent)}“ → „Tomaten auf die Rewe-Liste“.'));
for(const n of namen){{const k=el('div',{{className:'karte'}});k.append(el('h2',null,n.replace(/^Einkauf ?/,'')||'Allgemein'));
if(!d[n].length)k.append(el('p',{{className:'leise'}},'Alles erledigt ✓'));
for(const e of d[n]){{const z=el('div',{{className:'zeile'}});const c=el('input',{{type:'checkbox',id:'c'+e.id}});
c.onchange=async()=>{{z.style.opacity=.4;try{{await api('/api/listen/abhaken',{{liste:n,id:e.id}});z.remove()}}catch(x){{z.style.opacity=1;c.checked=false;alert(x.message)}}}};
z.append(c,el('label',{{htmlFor:'c'+e.id}},e.titel));k.append(z)}}
const f=el('div',{{className:'neu'}});const i=el('input',{{type:'text',placeholder:'Artikel hinzufügen'}});
const b=el('button',{{className:'knopf'}},'+');b.onclick=async()=>{{if(!i.value.trim())return;await api('/api/listen',{{laden:n,artikel:[i.value]}});laden()}};
i.onkeydown=ev=>{{if(ev.key==='Enter')b.onclick()}};f.append(i,b);k.append(f);box.append(k)}}}}
async function neueListe(){{const v=document.getElementById('neuladen');if(!v.value.trim())return;
const a=prompt('Erster Artikel für '+v.value+':');if(!a)return;await api('/api/listen',{{laden:v.value,artikel:[a]}});v.value='';laden()}}
laden();document.addEventListener('visibilitychange',()=>{{if(!document.hidden)laden()}});"""
    return _seite("Einkaufslisten", inhalt, js)
