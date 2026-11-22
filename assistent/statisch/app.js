/* Theo – App. Ohne Framework: Ansichten, Chat, Heute, Listen, Gedächtnis, Geplant, Einstellungen. */
'use strict';
(() => {
const C = window.THEO;
const NAME = C.name || 'Theo';
const $ = (s, r = document) => r.querySelector(s);
const lies = (k, d) => { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } };
const merk = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* privat */ } };

/* ---------- Symbole (SF-Symbols-ähnlich) ---------- */
const S = (p, extra = '') => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" ${extra}>${p}</svg>`;
const ICON = {
  chat: S('<path d="M4 5.5h16a1.5 1.5 0 0 1 1.5 1.5v9a1.5 1.5 0 0 1-1.5 1.5H10l-4.5 3.5V17.5H4A1.5 1.5 0 0 1 2.5 16V7A1.5 1.5 0 0 1 4 5.5z"/>'),
  chatVoll: S('<path fill="currentColor" stroke="none" d="M4 4.8h16A2.2 2.2 0 0 1 22.2 7v9a2.2 2.2 0 0 1-2.2 2.2h-9.6l-4.6 3.4a.6.6 0 0 1-1-.5v-2.9H4A2.2 2.2 0 0 1 1.8 16V7A2.2 2.2 0 0 1 4 4.8z"/>'),
  sonne: S('<circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2M12 19.5v2M4.6 4.6l1.4 1.4M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4 6 18M18 6l1.4-1.4"/>'),
  sonneVoll: S('<circle cx="12" cy="12" r="4.6" fill="currentColor"/><path d="M12 2.2v2.2M12 19.6v2.2M4.4 4.4l1.6 1.6M18 18l1.6 1.6M2.2 12h2.2M19.6 12h2.2M4.4 19.6 6 18M18 6l1.6-1.6"/>'),
  liste: S('<path d="M9 6.5h11M9 12h11M9 17.5h11"/><circle cx="4.5" cy="6.5" r="1.2" fill="currentColor"/><circle cx="4.5" cy="12" r="1.2" fill="currentColor"/><circle cx="4.5" cy="17.5" r="1.2" fill="currentColor"/>'),
  listeVoll: S('<path d="M9 6.5h11M9 12h11M9 17.5h11" stroke-width="2.4"/><circle cx="4.5" cy="6.5" r="1.7" fill="currentColor"/><circle cx="4.5" cy="12" r="1.7" fill="currentColor"/><circle cx="4.5" cy="17.5" r="1.7" fill="currentColor"/>'),
  funke: S('<path d="M12 3c.5 4.5 2.5 6.5 7 7-4.5.5-6.5 2.5-7 7-.5-4.5-2.5-6.5-7-7 4.5-.5 6.5-2.5 7-7z"/><path d="M19 15.5c.2 1.6.9 2.3 2.5 2.5-1.6.2-2.3.9-2.5 2.5-.2-1.6-.9-2.3-2.5-2.5 1.6-.2 2.3-.9 2.5-2.5z"/>'),
  funkeVoll: S('<path fill="currentColor" d="M12 3c.5 4.5 2.5 6.5 7 7-4.5.5-6.5 2.5-7 7-.5-4.5-2.5-6.5-7-7 4.5-.5 6.5-2.5 7-7z"/><path fill="currentColor" d="M19 15.5c.2 1.6.9 2.3 2.5 2.5-1.6.2-2.3.9-2.5 2.5-.2-1.6-.9-2.3-2.5-2.5 1.6-.2 2.3-.9 2.5-2.5z"/>'),
  uhr: S('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/>'),
  uhrVoll: S('<circle cx="12" cy="12" r="9.6" fill="currentColor" stroke="none"/><path d="M12 7v5l3.2 2" stroke="var(--leiste-ico,#fff)" stroke-width="2.2"/>'),
  plus: S('<path d="M12 5v14M5 12h14"/>', 'stroke-width="2.4"'),
  pfeilHoch: S('<path d="M12 19V5M5.5 11.5 12 5l6.5 6.5"/>', 'stroke-width="2.6"'),
  mikro: S('<rect x="9" y="2.8" width="6" height="11.5" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5v3.5"/>'),
  haken: S('<path d="m5 12.5 4.5 4.5L19 7.5"/>', 'stroke-width="3"'),
  x: S('<path d="M6 6l12 12M18 6 6 18"/>'),
  minus: S('<circle cx="12" cy="12" r="9.5" fill="currentColor" stroke="none"/><path d="M7.5 12h9" stroke="#fff" stroke-width="2.4"/>'),
  zahnrad: S('<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.6 1.6 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.6 1.6 0 0 0-1.8-.3 1.6 1.6 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.6 1.6 0 0 0-1-1.5 1.6 1.6 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.6 1.6 0 0 0 .3-1.8 1.6 1.6 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.6 1.6 0 0 0 1.5-1 1.6 1.6 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.6 1.6 0 0 0 1.8.3H9a1.6 1.6 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.6 1.6 0 0 0 1 1.5 1.6 1.6 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.6 1.6 0 0 0-.3 1.8V9a1.6 1.6 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.6 1.6 0 0 0-1.5 1z"/>'),
  ton: S('<path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z"/><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/>'),
  tonAus: S('<path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z"/><path d="M16 9.5l5 5M21 9.5l-5 5"/>'),
  lupe: S('<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/>'),
  neuLaden: S('<path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 5v6h-6"/>'),
  hoerer: S('<path fill="currentColor" stroke="none" d="M6.6 10.8a15.2 15.2 0 0 0 6.6 6.6l2.2-2.2c.3-.3.7-.4 1-.2 1.1.4 2.3.6 3.6.6.6 0 1 .4 1 1V20c0 .6-.4 1-1 1A17 17 0 0 1 3 4c0-.6.4-1 1-1h3.5c.6 0 1 .4 1 1 0 1.3.2 2.5.6 3.6.1.3 0 .7-.2 1z"/>'),
  play: S('<path fill="currentColor" stroke="none" d="M8 5.5v13a.8.8 0 0 0 1.2.7l10.4-6.5a.8.8 0 0 0 0-1.4L9.2 4.8A.8.8 0 0 0 8 5.5z"/>'),
};
function ico(name) { const s = document.createElement('span'); s.className = 'ico'; s.innerHTML = ICON[name] || ''; return s; }

/* Kleiner Element-Baukasten: h('div.klasse', {onclick}, kind, …) */
function h(sel, attrs, ...kinder) {
  const [tag, ...klassen] = sel.split('.');
  const e = document.createElement(tag || 'div');
  if (klassen.length) e.className = klassen.join(' ');
  if (attrs && (typeof attrs !== 'object' || attrs instanceof Node || Array.isArray(attrs))) { kinder.unshift(attrs); attrs = null; }
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k === 'html') e.innerHTML = v;
    else if (k === 'style') e.style.cssText = v;
    else if (k in e && k !== 'list') e[k] = v;
    else e.setAttribute(k, v);
  }
  for (const k of kinder.flat()) if (k != null && k !== false) e.append(k instanceof Node ? k : document.createTextNode(String(k)));
  return e;
}

/* ---------- Server ---------- */
async function api(pfad, opt = {}) {
  const r = await fetch(C.basis + pfad + (pfad.includes('?') ? '&' : '?') + 'key=' + encodeURIComponent(C.key), opt);
  const typ = r.headers.get('content-type') || '';
  const daten = typ.includes('json') ? await r.json() : await r.text();
  if (!r.ok) throw new Error((daten && daten.detail) || daten || ('Fehler ' + r.status));
  return daten;
}
const post = (pfad, d) => api(pfad, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(d) });
const loeschen = pfad => api(pfad, { method: 'DELETE' });

/* ---------- Hilfen ---------- */
const jetzt = () => new Date();
const zweistellig = n => String(n).padStart(2, '0');
const uhrzeit = d => zweistellig(d.getHours()) + ':' + zweistellig(d.getMinutes());
const isoTag = d => d.getFullYear() + '-' + zweistellig(d.getMonth() + 1) + '-' + zweistellig(d.getDate());
function tagName(iso) {
  const heute = isoTag(jetzt()); const d = new Date(iso + 'T12:00');
  const morgen = new Date(); morgen.setDate(morgen.getDate() + 1);
  if (iso === heute) return 'Heute';
  if (iso === isoTag(morgen)) return 'Morgen';
  return d.toLocaleDateString('de-DE', { weekday: 'long', day: 'numeric', month: 'long' });
}
function gruss() {
  const s = jetzt().getHours();
  const t = s < 5 ? 'Gute Nacht' : s < 11 ? 'Guten Morgen' : s < 14 ? 'Hallo' : s < 18 ? 'Guten Tag' : 'Guten Abend';
  return t + (C.person ? ', ' + C.person : '');
}
const esc = t => String(t).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
function markdown(text) {
  const zeilen = esc(text).split('\n'); let html = '', liste = false;
  for (const z of zeilen) {
    const m = z.match(/^\s*(?:[-•*]|\d+\.)\s+(.*)/);
    if (m) { if (!liste) { html += '<ul>'; liste = true; } html += '<li>' + m[1] + '</li>'; continue; }
    if (liste) { html += '</ul>'; liste = false; }
    html += z + '\n';
  }
  if (liste) html += '</ul>';
  return html.replace(/\n+$/, '').replace(/\*\*(.+?)\*\*/g, '<b>$1</b>')
    .replace(/(https?:\/\/[^\s<]+[^\s<.,;:!?)])/g, '<a href="$1" target="_blank" rel="noopener">$1</a>');
}
const LADEN_EMOJI = [[/rewe|edeka|aldi|lidl|penny|netto|kaufland|real|norma|supermarkt/i, '🛒'], [/\bdm\b|rossmann|müller|drogerie/i, '🧴'],
  [/apotheke/i, '💊'], [/ikea|möbel/i, '🛋️'], [/baumarkt|obi|hornbach|bauhaus|toom/i, '🔨'], [/bäcker/i, '🥖'], [/metzger/i, '🥩'],
  [/getränke/i, '🧃'], [/tier|fressnapf/i, '🐾'], [/amazon|online/i, '📦']];
const ladenEmoji = n => (LADEN_EMOJI.find(([r]) => r.test(n)) || [0, '📝'])[1];
const ladenName = n => n.replace(/^Einkauf ?/, '') || 'Allgemein';
function wetterEmoji(code, tag = true) {
  if (code === 0) return tag ? '☀️' : '🌙';
  if (code === 1) return tag ? '🌤️' : '🌙';
  if (code === 2) return tag ? '⛅️' : '☁️';
  if (code === 3) return '☁️';
  if (code === 45 || code === 48) return '🌫️';
  if (code >= 51 && code <= 57) return '🌦️';
  if ((code >= 61 && code <= 67) || (code >= 80 && code <= 82)) return '🌧️';
  if ((code >= 71 && code <= 77) || code === 85 || code === 86) return '🌨️';
  if (code >= 95) return '⛈️';
  return '🌡️';
}
function wetterKlasse(code, tag) {
  const k = code >= 95 ? 'gewitter' : (code >= 71 && code <= 86 && !(code >= 80 && code <= 82)) ? 'schnee'
    : (code >= 51) ? 'regen' : code >= 2 ? 'wolken' : '';
  return [k, tag ? '' : 'nacht'].filter(Boolean).join(' ');
}

/* ---------- Toast & Blatt ---------- */
let toastZeit;
function toast(text, { rueckgaengig, dauer = 3800 } = {}) {
  let t = $('.toast'); if (!t) { t = h('div.toast'); document.body.append(t); }
  t.innerHTML = ''; t.append(h('span', text));
  if (rueckgaengig) t.append(h('button', { onclick: () => { rueckgaengig(); t.classList.remove('auf'); } }, 'Widerrufen'));
  requestAnimationFrame(() => t.classList.add('auf'));
  clearTimeout(toastZeit); toastZeit = setTimeout(() => t.classList.remove('auf'), dauer);
}
function blatt(titel, inhalt, { fertig, fertigText = 'Fertig' } = {}) {
  const hg = h('div.blatt-hg'); const b = h('div.blatt', { role: 'dialog', 'aria-label': titel });
  const zu = () => { hg.classList.remove('auf'); b.classList.remove('auf'); document.activeElement && document.activeElement.blur();
    setTimeout(() => { hg.remove(); b.remove(); }, 420); };
  hg.onclick = zu;
  b.append(h('div.griff'), h('div.blatt-kopf', h('h3', titel),
    h('button', { onclick: async () => { try { if (fertig && (await fertig()) === false) return; } catch (e) { toast('Ging nicht: ' + e.message); return; } zu(); } }, fertig ? fertigText : 'Fertig')), inhalt);
  document.body.append(hg, b);
  requestAnimationFrame(() => { hg.classList.add('auf'); b.classList.add('auf'); });
  // Nach unten wischen schließt
  let y0 = null; b.addEventListener('touchstart', e => { y0 = b.scrollTop <= 0 ? e.touches[0].clientY : null; }, { passive: true });
  b.addEventListener('touchmove', e => { if (y0 != null && e.touches[0].clientY - y0 > 0) b.style.transform = `translateY(${e.touches[0].clientY - y0}px)`; }, { passive: true });
  b.addEventListener('touchend', e => { if (y0 == null) return; const d = e.changedTouches[0].clientY - y0; b.style.transform = ''; if (d > 90) zu(); y0 = null; });
  return { zu, el: b };
}

/* ---------- Tastatur (iOS): Ansicht über der Tastatur halten ---------- */
const vv = window.visualViewport;
function tastatur() {
  if (!vv) return;
  const kb = Math.max(0, window.innerHeight - vv.height - vv.offsetTop);
  document.documentElement.style.setProperty('--kb', kb + 'px');
  document.body.classList.toggle('tastatur', kb > 120);
  if (window.scrollY) window.scrollTo(0, 0);
}
if (vv) { vv.addEventListener('resize', tastatur); vv.addEventListener('scroll', tastatur); }

/* ---------- Navigation ---------- */
const LADER = {};
let aktuell = null;
function zeigen(ziel, { neu = true } = {}) {
  if (!$('#v-' + ziel)) ziel = 'chat';
  document.querySelectorAll('.view').forEach(v => { v.hidden = v.id !== 'v-' + ziel; });
  document.querySelectorAll('.tabbar button').forEach(b => {
    const an = b.dataset.ziel === ziel; b.setAttribute('aria-selected', an);
    const i = b.querySelector('.ico'); if (i) i.innerHTML = ICON[b.dataset.ico + (an ? 'Voll' : '')] || ICON[b.dataset.ico];
  });
  if (aktuell === ziel && !neu) return;
  aktuell = ziel; merk('theo-reiter', ziel);
  if (LADER[ziel]) LADER[ziel]();
}
document.querySelectorAll('.tabbar button').forEach(b => b.addEventListener('click', () => {
  if (aktuell === b.dataset.ziel) { const v = $('#v-' + aktuell); const sc = aktuell === 'chat' ? $('#verlauf') : v; sc.scrollTo({ top: aktuell === 'chat' ? sc.scrollHeight : 0, behavior: 'smooth' }); return; }
  zeigen(b.dataset.ziel);
}));

/* Großer Titel → kleiner Titel in der Leiste; Ziehen zum Aktualisieren */
document.querySelectorAll('.view:not(#v-chat)').forEach(v => {
  const nav = v.querySelector('.nav'); const ptr = v.querySelector('.ptr'); let zieht = false;
  v.addEventListener('scroll', () => {
    nav && nav.classList.toggle('zu', v.scrollTop > 36);
    if (!ptr) return;
    if (v.scrollTop < -64 && !ptr.classList.contains('laedt')) { zieht = true; ptr.classList.add('zieht'); }
    else if (v.scrollTop > -20) { ptr.classList.remove('zieht'); }
  }, { passive: true });
  v.addEventListener('touchend', async () => {
    if (!zieht) return; zieht = false; ptr.classList.remove('zieht'); ptr.classList.add('laedt');
    try { await LADER[v.id.slice(2)](); } finally { ptr.classList.remove('laedt'); }
  });
});

/* ---------- Ton & Stimme ---------- */
let tonAn = lies('theo-ton', false);
const spieler = new Audio(); spieler.preload = 'auto';
let entsperrt = false;
function stilleWav() {
  const n = 800, b = new Uint8Array(44 + n), dv = new DataView(b.buffer);
  const s = (o, x) => [...x].forEach((c, i) => { b[o + i] = c.charCodeAt(0); });
  s(0, 'RIFF'); dv.setUint32(4, 36 + n, true); s(8, 'WAVE'); s(12, 'fmt '); dv.setUint32(16, 16, true); dv.setUint16(20, 1, true);
  dv.setUint16(22, 1, true); dv.setUint32(24, 8000, true); dv.setUint32(28, 8000, true); dv.setUint16(32, 1, true); dv.setUint16(34, 8, true);
  s(36, 'data'); dv.setUint32(40, n, true); b.fill(128, 44);
  let bin = ''; b.forEach(x => { bin += String.fromCharCode(x); }); return 'data:audio/wav;base64,' + btoa(bin);
}
function audioEntsperren() { // iOS spielt Ton nur nach einer Berührung – einmal stumm anstoßen
  if (entsperrt) return; entsperrt = true;
  spieler.src = stilleWav();
  spieler.play().then(() => spieler.pause()).catch(() => {});
}
function geraetestimme() {
  const v = (window.speechSynthesis ? speechSynthesis.getVoices() : []).filter(x => x.lang && x.lang.startsWith('de'));
  return v.find(x => /premium/i.test(x.name)) || v.find(x => /erweitert|enhanced|siri/i.test(x.name)) || v[0];
}
function vorlesen(text, audio) {
  try { spieler.pause(); window.speechSynthesis && speechSynthesis.cancel(); } catch (e) { /* egal */ }
  if (audio) { spieler.src = audio; spieler.play().catch(() => {}); return; }
  if (window.speechSynthesis) { const u = new SpeechSynthesisUtterance(text); u.lang = 'de-DE'; const s = geraetestimme(); if (s) u.voice = s; speechSynthesis.speak(u); }
}
function tonKnopf() { const b = $('#ton'); if (b) { b.innerHTML = ''; b.append(ico(tonAn ? 'ton' : 'tonAus')); b.setAttribute('aria-label', tonAn ? 'Vorlesen aus' : 'Vorlesen an'); } }
$('#ton').addEventListener('click', () => {
  audioEntsperren(); tonAn = !tonAn; merk('theo-ton', tonAn); tonKnopf();
  if (!tonAn) { spieler.pause(); window.speechSynthesis && speechSynthesis.cancel(); }
  toast(tonAn ? 'Antworten werden vorgelesen' : 'Vorlesen aus', { dauer: 1600 });
});
tonKnopf();

/* ============================== Chat ============================== */
let verlauf = lies('theo-verlauf', []);
let sendet = false;
const feld = $('#fragefeld'), sendeKnopf = $('#senden'), mikroKnopf = $('#mikro'), verlaufBox = $('#verlauf');

function vorschlaege() {
  const s = jetzt().getHours();
  const zeit = s < 11 ? ['☀️', 'Was steht heute an?'] : s < 17 ? ['📅', 'Was steht morgen an?'] : ['🌙', 'Wie sieht morgen aus?'];
  return [zeit, ['🛒', 'Tomaten auf die Rewe-Liste'], ['💪', 'Wie ist meine Recovery?'], ['⏰', 'Erinner mich in einer Stunde an die Wäsche'],
    ['✉️', 'Hab ich wichtige Mails?'], ['🤝', 'Lern mich kennen']];
}
function chatZeichnen(scroll = true) {
  verlaufBox.innerHTML = '';
  const liste = verlauf.slice(-80);
  if (!liste.length) {
    verlaufBox.append(h('div.willkommen', h('div.avatar.gross', NAME[0]), h('h2', 'Hey' + (C.person ? ' ' + C.person : '') + ' 👋'),
      h('p', 'Schreib mir einfach, was zu tun ist – so, wie du es einem Menschen sagen würdest.'),
      h('div.vorschlaege', vorschlaege().map(([em, t]) => h('button.vorschlag', { onclick: () => senden(t) }, h('span.em', em), h('span', t))))));
  }
  let letzteZeit = 0;
  liste.forEach((m, i) => {
    if (m.zeit && m.zeit - letzteZeit > 30 * 60 * 1000) {
      const d = new Date(m.zeit);
      const tag = isoTag(d) === isoTag(jetzt()) ? 'Heute' : d.toLocaleDateString('de-DE', { weekday: 'short', day: 'numeric', month: 'short' });
      verlaufBox.append(h('div.trenner-zeit', tag + ' ' + uhrzeit(d)));
    }
    if (m.zeit) letzteZeit = m.zeit;
    const naechste = liste[i + 1];
    verlaufBox.append(blase(m, !naechste || naechste.wer !== m.wer));
  });
  if (sendet) verlaufBox.append(h('div.msg.theo.ende.tippt', h('i'), h('i'), h('i')));
  if (scroll) requestAnimationFrame(() => { verlaufBox.scrollTop = liste.length ? verlaufBox.scrollHeight : 0; });
}
function blase(m, ende) {
  const b = h('div.msg.' + (m.wer === 'ich' ? 'ich' : 'theo') + (ende ? '.ende' : '') + (m.fehler ? '.fehler' : ''));
  if (m.wer === 'ich') b.textContent = m.text; else b.innerHTML = markdown(m.text);
  if (m.fehler && m.nochmal) { b.style.cursor = 'pointer'; b.onclick = () => { verlauf = verlauf.filter(x => x !== m); senden(m.nochmal, { wiederholung: true }); }; }
  if (m.wer !== 'ich' && !m.fehler && ende) {
    b.append(h('button.vorlesen', { 'aria-label': 'Vorlesen', onclick: e => { e.stopPropagation(); audioEntsperren(); vorlesen(m.text); } }, ico('play')));
  }
  if (m.nachricht_text) {
    const app = (m.nachricht_app || 'WhatsApp');
    b.append(h('div.aktion', h('div.von', 'Nachricht an ' + (m.nachricht_an || '…') + ' · ' + app), h('div', m.nachricht_text),
      h('a.knopf', { href: 'https://wa.me/?text=' + encodeURIComponent(m.nachricht_text), target: '_blank', rel: 'noopener' }, 'In ' + app + ' öffnen')));
  }
  return b;
}
function status(text, denkt) { const s = $('#chat-status'); s.textContent = text; s.classList.toggle('denkt', !!denkt); }
async function senden(text, { wiederholung = false } = {}) {
  text = (text || '').trim(); if (!text || sendet) return;
  audioEntsperren();
  verlauf.push({ wer: 'ich', text, zeit: Date.now() });
  sendet = true; status('schreibt …', true); chatZeichnen(); merk('theo-verlauf', verlauf.slice(-120));
  try {
    const r = await post('/frage?format=json&warten=90' + (tonAn ? '' : '&stimme=geraet'), { text, kanal: 'Theo-App (getippt)' });
    const m = { wer: 'theo', text: r.antwort || '…', zeit: Date.now() };
    for (const k of ['nachricht_an', 'nachricht_text', 'nachricht_app']) if (r[k]) m[k] = r[k];
    verlauf.push(m);
    if (tonAn) vorlesen(m.text, r.audio);
    veraltet();
  } catch (e) {
    verlauf.push({ wer: 'theo', fehler: true, nochmal: text, text: (navigator.onLine ? 'Hat nicht geklappt' : 'Kein Internet') + ' – tippen zum Wiederholen.', zeit: Date.now() });
  } finally {
    sendet = false; status('online'); verlauf = verlauf.slice(-120); merk('theo-verlauf', verlauf); chatZeichnen();
  }
}
function feldAnpassen() {
  feld.style.height = '40px';
  if (feld.scrollHeight > 0) feld.style.height = Math.max(40, Math.min(feld.scrollHeight + 1, 140)) + 'px';
  const leer = !feld.value.trim(), mikro = leer && !!SR && !!mikroKnopf;
  if (mikroKnopf) mikroKnopf.hidden = !mikro;
  sendeKnopf.hidden = mikro; sendeKnopf.disabled = leer;
}
feld.addEventListener('input', feldAnpassen);
feld.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); abschicken(); } });
feld.addEventListener('focus', () => setTimeout(() => { verlaufBox.scrollTop = verlaufBox.scrollHeight; }, 300));
function abschicken() { const t = feld.value; feld.value = ''; feldAnpassen(); senden(t); }
sendeKnopf.addEventListener('click', abschicken);

/* Diktieren (wenn das iPhone es in der App erlaubt; sonst Mikro auf der Tastatur) */
const SR = window.SpeechRecognition || window.webkitSpeechRecognition || null;
let erkennung = null;
if (mikroKnopf) mikroKnopf.addEventListener('click', () => {
  if (!SR) return;
  if (erkennung) { erkennung.stop(); return; }
  audioEntsperren();
  try {
    erkennung = new SR(); erkennung.lang = 'de-DE'; erkennung.interimResults = true; erkennung.continuous = false;
    let fertig = '';
    erkennung.onresult = e => { let t = ''; for (const r of e.results) t += r[0].transcript; fertig = t; feld.value = t; feldAnpassen(); };
    erkennung.onerror = () => { toast('Diktieren geht hier nicht – nimm das Mikro auf der Tastatur.'); };
    erkennung.onend = () => { mikroKnopf.classList.remove('hoert'); erkennung = null; status('online'); if (fertig.trim()) { feld.value = ''; feldAnpassen(); senden(fertig); } };
    erkennung.start(); mikroKnopf.classList.add('hoert'); status('hört zu …', true);
  } catch (e) { erkennung = null; toast('Diktieren geht hier nicht – nimm das Mikro auf der Tastatur.'); }
});
LADER.chat = () => { chatZeichnen(); feldAnpassen(); };

/* ============================== Anruf: freihändiges Gespräch ============================== */
const anruf = { an: false, ohneSR: false, sr: null, stopp: null, wake: null, el: null, nichts: 0 };
const ABSCHIED = /^(danke|danke dir|dankeschön|tschüss|tschüs|ciao|bis später|bis dann|das war's|das wars|ende|auflegen|leg auf)\b/i;

function anrufStatus(phase, text) {
  if (!anruf.el) return;
  anruf.el.dataset.phase = phase;
  anruf.el.querySelector('.a-status').textContent = text;
}
function anrufZeile(cls, text) { if (anruf.el) anruf.el.querySelector(cls).textContent = text; }

async function anrufStart() {
  if (anruf.an) return;
  audioEntsperren(); anruf.an = true; anruf.nichts = 0;
  anruf.el = h('div.anruf', { 'data-phase': 'verbinde' },
    h('div.a-oben', h('div.a-name', NAME), h('div.a-status', 'Verbinde …')),
    h('div.a-mitte', h('div.a-ring', h('div.avatar.gross', { onclick: unterbrechen }, NAME[0]))),
    h('div.a-text', h('p.a-gesagt'), h('p.a-antwort')),
    h('div.a-unten', h('button.rund.auflegen', { 'aria-label': 'Auflegen', onclick: anrufEnde }, ico('hoerer'))));
  document.body.append(anruf.el);
  requestAnimationFrame(() => anruf.el.classList.add('auf'));
  try { anruf.wake = navigator.wakeLock ? await navigator.wakeLock.request('screen') : null; } catch (e) { anruf.wake = null; }
  ton(660, .12); setTimeout(() => ton(880, .14), 160);
  await new Promise(r => setTimeout(r, 450));
  while (anruf.an) {
    anrufStatus('hoert', 'Ich höre zu …');
    const text = (await zuhoeren()).trim();
    if (!anruf.an) break;
    if (!text) {
      anruf.nichts++;
      if (anruf.nichts >= 3) { await sagen('Okay, ich bin da, wenn du mich brauchst.'); anrufEnde(); break; }
      continue;
    }
    anruf.nichts = 0; anrufZeile('.a-gesagt', '„' + text + '“'); anrufZeile('.a-antwort', '');
    if (ABSCHIED.test(text) && text.length < 40) { await sagen('Alles klar, bis später!'); anrufEnde(); break; }
    verlauf.push({ wer: 'ich', text, zeit: Date.now() });
    anrufStatus('denkt', NAME + ' denkt nach …');
    let r;
    try { r = await post('/frage?format=json&warten=90', { text, kanal: 'Theo-App Gespräch (gesprochen)' }); }
    catch (e) { r = { antwort: 'Da hat was gehakt. Sag\'s bitte nochmal.' }; }
    if (!anruf.an) break;
    verlauf.push({ wer: 'theo', text: r.antwort, zeit: Date.now() }); merk('theo-verlauf', verlauf.slice(-120));
    anrufZeile('.a-antwort', r.antwort);
    await sagen(r.antwort, r.audio);
  }
}
function anrufEnde() {
  if (!anruf.an && !anruf.el) return;
  anruf.an = false;
  try { anruf.sr && anruf.sr.abort(); } catch (e) { /* egal */ }
  try { anruf.stopp && anruf.stopp(); } catch (e) { /* egal */ }
  try { spieler.pause(); window.speechSynthesis && speechSynthesis.cancel(); } catch (e) { /* egal */ }
  try { anruf.wake && anruf.wake.release(); } catch (e) { /* egal */ }
  ton(440, .15);
  const el = anruf.el; anruf.el = null;
  if (el) { el.classList.remove('auf'); setTimeout(() => el.remove(), 350); }
  chatZeichnen();
}
function unterbrechen() { // Antippen, während er spricht: sofort wieder zuhören
  if (anruf.el && anruf.el.dataset.phase === 'spricht') { spieler.pause(); window.speechSynthesis && speechSynthesis.cancel(); if (anruf.fertig) anruf.fertig(); }
}
let tonCtx = null;
function ton(freq, dauer) {
  try {
    tonCtx = tonCtx || new (window.AudioContext || window.webkitAudioContext)();
    const o = tonCtx.createOscillator(), g = tonCtx.createGain();
    o.frequency.value = freq; g.gain.setValueAtTime(.12, tonCtx.currentTime); g.gain.exponentialRampToValueAtTime(.0001, tonCtx.currentTime + dauer);
    o.connect(g); g.connect(tonCtx.destination); o.start(); o.stop(tonCtx.currentTime + dauer);
  } catch (e) { /* ohne Ton */ }
}
function sagen(text, audio) {
  anrufStatus('spricht', NAME + ' spricht …');
  return new Promise(fertig => {
    let erledigt = false;
    const ende = () => { if (!erledigt) { erledigt = true; anruf.fertig = null; fertig(); } };
    anruf.fertig = ende;
    const geraet = () => {
      if (!window.speechSynthesis) return ende();
      speechSynthesis.cancel(); const u = new SpeechSynthesisUtterance(text); u.lang = 'de-DE';
      const s = geraetestimme(); if (s) u.voice = s; u.onend = ende; u.onerror = ende; speechSynthesis.speak(u);
      setTimeout(ende, 4000 + text.length * 90);
    };
    if (audio) { spieler.onended = ende; spieler.onerror = geraet; spieler.src = audio; spieler.play().catch(geraet); }
    else geraet();
  });
}
function zuhoeren() {
  if (SR && !anruf.ohneSR) {
    return new Promise(fertig => {
      let text = '', ausweichen = false;
      try {
        const sr = anruf.sr = new SR(); sr.lang = 'de-DE'; sr.interimResults = true; sr.continuous = false;
        sr.onresult = e => { text = [...e.results].map(r => r[0].transcript).join(' '); anrufZeile('.a-gesagt', text); };
        sr.onerror = e => { if (['not-allowed', 'service-not-allowed', 'audio-capture'].includes(e.error)) { anruf.ohneSR = true; ausweichen = true; } };
        sr.onend = () => { anruf.sr = null; ausweichen ? fertig(aufnehmen()) : fertig(text); };
        sr.start();
      } catch (e) { anruf.ohneSR = true; fertig(aufnehmen()); }
    });
  }
  return aufnehmen();
}
/* Eigene Aufnahme mit Pausen-Erkennung → Text über den Server (Google Speech-to-Text) */
async function aufnehmen() {
  let stream;
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } }); }
  catch (e) { toast('Mikrofon nicht erlaubt – in den iPhone-Einstellungen freigeben.'); anrufEnde(); return ''; }
  const ctx = new (window.AudioContext || window.webkitAudioContext)();
  const quelle = ctx.createMediaStreamSource(stream), proz = ctx.createScriptProcessor(4096, 1, 1);
  const stuecke = []; let boden = null, gesprochen = false, stille = 0, start = performance.now();
  const pcm = await new Promise(fertig => {
    const stopp = () => { try { proz.disconnect(); quelle.disconnect(); } catch (e) { /* egal */ } stream.getTracks().forEach(x => x.stop()); ctx.close(); fertig(stuecke); };
    anruf.stopp = () => { stuecke.length = 0; stopp(); };
    proz.onaudioprocess = e => {
      const d = e.inputBuffer.getChannelData(0); let summe = 0; for (const x of d) summe += x * x;
      const rms = Math.sqrt(summe / d.length), ms = d.length / ctx.sampleRate * 1000, vergangen = performance.now() - start;
      if (boden == null || (!gesprochen && vergangen < 400)) boden = boden == null ? rms : Math.min(boden, rms);
      const schwelle = Math.max(0.012, boden * 3);
      if (rms > schwelle) { gesprochen = true; stille = 0; } else if (gesprochen) stille += ms;
      if (gesprochen) stuecke.push(new Float32Array(d));
      if ((gesprochen && stille > 1100) || vergangen > 25000 || (!gesprochen && vergangen > 8000)) stopp();
    };
    quelle.connect(proz); proz.connect(ctx.destination);
  });
  anruf.stopp = null;
  if (!pcm.length || !anruf.an) return '';
  anrufStatus('denkt', 'Verstehe …');
  // auf 16 kHz herunterrechnen, als 16-Bit-PCM
  const roh = new Float32Array(pcm.reduce((n, x) => n + x.length, 0)); let o = 0; for (const x of pcm) { roh.set(x, o); o += x.length; }
  const faktor = ctx.sampleRate / 16000, n = Math.floor(roh.length / faktor), int = new Int16Array(n);
  for (let i = 0; i < n; i++) { const v = Math.max(-1, Math.min(1, roh[Math.floor(i * faktor)])); int[i] = v < 0 ? v * 0x8000 : v * 0x7fff; }
  let bin = ''; const bytes = new Uint8Array(int.buffer); for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  try { return (await post('/api/hoeren', { audio: btoa(bin), rate: 16000 })).text || ''; }
  catch (e) { toast(e.message, { dauer: 6000 }); anrufEnde(); return ''; }
}
$('#anrufen').addEventListener('click', anrufStart);

/* ============================== Heute ============================== */
let heuteDaten = lies('theo-heute', null);
const dirty = new Set();
function veraltet() { ['heute', 'listen', 'gedaechtnis', 'geplant'].forEach(x => dirty.add(x)); }

function abschnitt(titel, rechts) { return h('div.abschnitt', h('h2', titel), rechts || null); }
function wetterKarte(w) {
  const k = h('div.wetter.' + (wetterKlasse(w.code, w.tag) || 'klar').replace(/ /g, '.'));
  k.append(h('div.oben', h('div', h('div.ort', w.ort), h('div.grad', w.temp + '°'), h('div.beschr', w.text ? w.text[0].toUpperCase() + w.text.slice(1) : ''),
    h('div.hl', (w.max != null ? 'H: ' + w.max + '°  T: ' + w.min + '°' : '') + (w.regen >= 30 ? '  ·  ☔️ ' + w.regen + ' %' : ''))),
  h('div.symbol', wetterEmoji(w.code, w.tag))));
  if (w.stunden && w.stunden.length) {
    k.append(h('div.stunden', w.stunden.map(s => h('div.stunde', h('b', s.zeit), h('span.em', wetterEmoji(s.code, s.tag)),
      h('span.r', s.regen >= 20 ? s.regen + '%' : ''), h('b', s.temp + '°')))));
  }
  return k;
}
function recoveryKarte(p) {
  const farbe = { green: 'var(--gruen)', yellow: 'var(--gelb)', red: 'var(--rot)' }[p.zone] || 'var(--akzent)';
  const umfang = 2 * Math.PI * 41, wert = Math.max(0, Math.min(100, p.recovery || 0));
  const ring = h('div.ring', { html: `<svg viewBox="0 0 96 96"><circle class="spur" cx="48" cy="48" r="41"/><circle class="wert" cx="48" cy="48" r="41" stroke="${farbe}" stroke-dasharray="${umfang}" stroke-dashoffset="${umfang}"/></svg>` },
    h('div.zahl', h('div', wert + '%', h('small', 'Recovery'))));
  requestAnimationFrame(() => requestAnimationFrame(() => { const c = ring.querySelector('.wert'); if (c) c.style.strokeDashoffset = umfang * (1 - wert / 100); }));
  const fakt = (l, v) => v == null || v === '' ? null : h('div.fakt', h('span', l), h('b', v));
  const std = m => m == null ? null : Math.floor(m / 60) + ':' + zweistellig(m % 60) + ' h';
  const karte = h('div.karte', h('div.recovery', ring, h('div.fakten',
    fakt('Schlaf', p.schlaf != null ? p.schlaf + ' %' + (p.schlaf_min ? ' · ' + std(p.schlaf_min) : '') : null),
    fakt('HRV', p.hrv != null ? p.hrv + ' ms' : null), fakt('Ruhepuls', p.ruhepuls), fakt('Schritte', p.schritte != null ? Number(p.schritte).toLocaleString('de-DE') : null),
    fakt('Strain', p.strain))));
  if (p.training) karte.append(h('div.hinweis-zeile', h('span', '🏋️'), h('span', h('b', 'Heute: '), p.training)));
  if (p.infekt) karte.append(h('div.hinweis-zeile', h('span', '🤒'), h('span', p.infekt)));
  if (p.schlafenszeit) karte.append(h('div.hinweis-zeile', h('span', '🛏️'), h('span', 'Ins Bett um ' + p.schlafenszeit)));
  return karte;
}
function terminZeile(t) {
  const n = jetzt(), hm = uhrzeit(n), heute = t.datum === isoTag(n);
  const vorbei = heute && !t.ganztag && t.bis && t.bis <= hm, laeuft = heute && !t.ganztag && t.von <= hm && (!t.bis || t.bis > hm);
  return h('div.zeile.termin' + (vorbei ? '.vorbei' : '') + (laeuft ? '.jetzt' : ''),
    h('div.zeit', t.ganztag ? h('span', { style: 'font-size:12px;color:var(--text2)' }, 'ganztägig') : [h('div', t.von), t.bis ? h('div.bis', t.bis) : null]),
    h('div.farbe'), h('div.haupt', h('div.titel', t.titel), (t.ort || t.kalender) ? h('div.sub', [t.ort, t.kalender].filter(Boolean).join(' · ')) : null));
}
function aufgabeZeile(a) {
  const c = h('button.check', { 'aria-label': 'Erledigt' }, ico('haken'));
  const z = h('div.zeile', { style: '--einzug:54px' }, c, h('div.haupt', h('div.titel', a.titel),
    a.ueberfaellig ? h('div.sub', { style: 'color:var(--rot)' }, 'Überfällig seit ' + new Date(a.faellig + 'T12:00').toLocaleDateString('de-DE', { day: 'numeric', month: 'short' })) : (a.notiz ? h('div.sub', a.notiz) : null)));
  c.onclick = async () => {
    c.classList.add('an'); z.classList.add('erledigt');
    try { await post('/api/aufgaben/erledigt', { id: a.id }); setTimeout(() => z.classList.add('weg'), 350); setTimeout(() => z.remove(), 700); }
    catch (e) { c.classList.remove('an'); z.classList.remove('erledigt'); toast('Ging nicht: ' + e.message); }
  };
  return z;
}
function neueAufgabeZeile() {
  const i = h('input', { placeholder: 'Neue Aufgabe', enterKeyHint: 'done', autocomplete: 'off' });
  const z = h('div.zeile.neu-zeile', { style: '--einzug:54px' }, h('span.plus', ico('plus')), i);
  i.addEventListener('keydown', async e => {
    if (e.key !== 'Enter' || !i.value.trim()) return;
    const titel = i.value.trim(); i.value = '';
    try { const a = await post('/api/aufgaben', { titel }); z.before(aufgabeZeile({ id: a.id, titel: a.titel || titel })); }
    catch (x) { toast('Ging nicht: ' + x.message); }
  });
  return z;
}
function heuteZeichnen(d) {
  const box = $('#heute'); box.innerHTML = '';
  if (!d) { box.append(h('div.skelett', { style: 'height:200px;margin-bottom:12px' }), h('div.skelett', { style: 'height:120px;margin-bottom:12px' }), h('div.skelett', { style: 'height:160px' })); return; }
  if (d.wetter) box.append(wetterKarte(d.wetter));
  if (d.puls && d.puls.recovery != null) box.append(recoveryKarte(d.puls));

  // Was Theo heute selbst erledigt hat
  if (d.logbuch && d.logbuch.length) {
    box.append(abschnitt(NAME + ' hat erledigt'));
    const lg = h('div.gruppe');
    d.logbuch.slice().reverse().forEach(e => lg.append(h('div.zeile', { style: 'align-items:flex-start' },
      h('div.zeit', { style: 'width:46px;flex:none;color:var(--text2);font-size:15px;font-variant-numeric:tabular-nums' }, e.zeit.slice(11, 16)),
      h('div.haupt', h('div.titel', { style: 'white-space:pre-line;font-size:16px' }, e.text)))));
    box.append(lg);
  }

  // Termine heute
  box.append(abschnitt('Termine', h('button', { onclick: () => { zeigen('chat'); feld.value = 'Trag mir '; feldAnpassen(); feld.focus(); } }, 'Neu')));
  const tg = h('div.gruppe');
  if (d.termine == null) tg.append(h('div.leer', 'Kalender ist nicht verbunden.'));
  else if (!d.termine.length) tg.append(h('div.leer', h('span.gross', '🌿'), 'Heute keine Termine.'));
  else d.termine.forEach(t => tg.append(terminZeile(t)));
  box.append(tg);
  if (d.woche && d.woche.length) {
    const wg = h('div.gruppe'); let tag = '';
    d.woche.forEach(t => { if (t.datum !== tag) { tag = t.datum; wg.append(h('div.tag-kopf', tagName(tag))); } wg.append(terminZeile(t)); });
    box.append(h('div', { style: 'margin-top:4px' }), wg);
  }

  // Aufgaben
  if (d.aufgaben != null) {
    box.append(abschnitt('Aufgaben'));
    const ag = h('div.gruppe'); d.aufgaben.forEach(a => ag.append(aufgabeZeile(a))); ag.append(neueAufgabeZeile()); box.append(ag);
  }

  // Einkaufen
  const offen = Object.entries(d.listen || {}).filter(([, a]) => a.length);
  if (offen.length) {
    box.append(abschnitt('Einkaufen', h('button', { onclick: () => zeigen('listen') }, 'Alle')));
    box.append(h('div.chips', offen.map(([n, a]) => h('button.chip', { onclick: () => zeigen('listen') }, ladenEmoji(n) + ' ' + ladenName(n), h('b', a.length)))));
  }

  // Als Nächstes
  if (d.geplant && d.geplant.length) {
    box.append(abschnitt('Als Nächstes', h('button', { onclick: () => zeigen('geplant') }, 'Alle')));
    const pg = h('div.gruppe.plan');
    d.geplant.forEach(p => { const w = new Date(p.wann);
      pg.append(h('div.zeile', h('div.zeit', uhrzeit(w)), h('div.haupt', h('div.titel', p.text), h('div.sub', tagName(isoTag(w)) + ' · ' + ({ nachkauf: 'Nachkauf', auftrag: 'Auftrag', anruf: 'Anruf' }[p.typ] || 'Erinnerung'))))); });
    box.append(pg);
  }
  if (!d.google) box.append(h('div.karte', { style: 'margin-top:20px' }, h('b', 'Google verbinden'), h('p', { style: 'color:var(--text2);font-size:15px;margin:4px 0 12px' }, 'Für Kalender, Mails und Aufgaben.'),
    h('a.knopf.zweit', { href: C.einrichten }, 'Zur Einrichtung')));
}
LADER.heute = async () => {
  $('#heute-gruss').textContent = gruss();
  $('#heute-datum').textContent = jetzt().toLocaleDateString('de-DE', { weekday: 'long', day: 'numeric', month: 'long' });
  heuteZeichnen(heuteDaten);
  try { heuteDaten = await api('/api/heute'); merk('theo-heute', heuteDaten); dirty.delete('heute'); heuteZeichnen(heuteDaten); }
  catch (e) { if (!heuteDaten) $('#heute').replaceChildren(h('div.leer', 'Konnte nicht laden: ' + e.message)); }
};

/* ============================== Listen ============================== */
let listenDaten = lies('theo-listen', null);
function listenZeichnen(d) {
  const box = $('#listen'); box.innerHTML = '';
  if (!d) { box.append(h('div.skelett', { style: 'height:180px' })); return; }
  const namen = Object.keys(d).sort((a, b) => d[b].length - d[a].length);
  if (!namen.length) { box.append(h('div.karte', h('div.leer', h('span.gross', '🛒'), 'Noch keine Listen.', h('br'), 'Sag z. B. „Tomaten auf die Rewe-Liste“ oder tipp oben auf +.'))); return; }
  for (const n of namen) {
    const g = h('div.gruppe.listen-gruppe');
    const anzahl = h('span.anzahl', d[n].length || '');
    g.append(h('div.laden-kopf', h('span.em', ladenEmoji(n)), h('h3', ladenName(n)), anzahl));
    if (!d[n].length) g.append(h('div.zeile', { style: 'color:var(--text2);font-size:15px' }, 'Alles erledigt ✓'));
    for (const e of d[n]) g.append(artikelZeile(n, e, anzahl));
    const i = h('input', { placeholder: 'Artikel hinzufügen', enterKeyHint: 'done', autocomplete: 'off', autocapitalize: 'sentences' });
    const neu = h('div.zeile.neu-zeile', h('span.plus', ico('plus')), i);
    i.addEventListener('keydown', async ev => {
      if (ev.key !== 'Enter' || !i.value.trim()) return;
      const artikel = i.value.split(/,| und /).map(x => x.trim()).filter(Boolean); i.value = '';
      try { await post('/api/listen', { laden: n, artikel }); await LADER.listen(true); setTimeout(() => { const x = [...document.querySelectorAll('#listen .gruppe')].find(gr => gr.querySelector('h3').textContent === ladenName(n)); x && x.querySelector('input').focus(); }, 50); }
      catch (x) { toast('Ging nicht: ' + x.message); }
    });
    g.append(neu); box.append(g);
  }
}
function artikelZeile(liste, e, anzahl) {
  const c = h('button.check', { 'aria-label': 'Abhaken' }, ico('haken'));
  const z = h('div.zeile', c, h('div.haupt', h('div.titel', e.titel)));
  const haken = async () => {
    if (c.classList.contains('an')) return;
    c.classList.add('an'); z.classList.add('erledigt');
    try {
      await post('/api/listen/abhaken', { liste, id: e.id });
      setTimeout(() => z.classList.add('weg'), 400); setTimeout(() => { z.remove(); anzahl.textContent = Math.max(0, (+anzahl.textContent || 1) - 1) || ''; }, 760);
      toast(e.titel + ' abgehakt', { rueckgaengig: async () => { await post('/api/listen', { laden: liste, artikel: [e.titel] }); LADER.listen(true); } });
    } catch (x) { c.classList.remove('an'); z.classList.remove('erledigt'); toast('Ging nicht: ' + x.message); }
  };
  c.onclick = haken; z.querySelector('.haupt').onclick = haken;
  return z;
}
LADER.listen = async (still) => {
  if (!still) listenZeichnen(listenDaten);
  try { listenDaten = await api('/api/listen'); merk('theo-listen', listenDaten); dirty.delete('listen'); listenZeichnen(listenDaten); }
  catch (e) { if (!listenDaten) $('#listen').replaceChildren(h('div.leer', 'Konnte nicht laden: ' + e.message)); }
};
$('#neue-liste').addEventListener('click', () => {
  const laden = h('input.feld', { placeholder: 'Laden, z. B. Ikea', autocapitalize: 'words' });
  const artikel = h('input.feld', { placeholder: 'Artikel (mehrere mit Komma)' });
  const b = blatt('Neue Liste', h('div', laden, artikel), { fertigText: 'Anlegen', fertig: async () => {
    if (!laden.value.trim() || !artikel.value.trim()) { toast('Laden und mindestens einen Artikel eintragen'); return false; }
    await post('/api/listen', { laden: laden.value.trim(), artikel: artikel.value.split(',').map(x => x.trim()).filter(Boolean) });
    LADER.listen(true);
  } });
  setTimeout(() => laden.focus(), 350); return b;
});

/* ============================== Gedächtnis ============================== */
const ARTEN = {
  regel: ['So willst du’s haben', '⚙️', '#5e5ce6'], person: ['Menschen', '👥', '#ff9f0a'],
  fakt: ['Über dich', '👤', '#0a84ff'], gewohnheit: ['Gewohnheiten', '🔁', '#30b0c7'],
};
let gedDaten = null, gedSuche = '';
function gedZeichnen() {
  const box = $('#gedaechtnis'); box.innerHTML = '';
  const d = gedDaten; if (!d) { box.append(h('div.skelett', { style: 'height:220px' })); return; }
  const q = gedSuche.toLowerCase();
  const passt = t => !q || t.toLowerCase().includes(q);
  let irgendwas = false;
  for (const [art, [titel, em, farbe]] of Object.entries(ARTEN)) {
    const liste = d.eintraege.filter(e => e.art === art && passt(e.text)); if (!liste.length) continue; irgendwas = true;
    box.append(abschnitt(titel));
    const g = h('div.gruppe.mem');
    for (const e of liste) {
      const x = h('button.loeschen', { 'aria-label': 'Vergessen' }, ico('x'));
      const z = h('div.zeile', h('span.art-ico', { style: 'background:' + farbe + '26' }, em), h('div.haupt', h('div.titel', e.text)), x);
      x.onclick = async () => {
        if (!x.classList.contains('sicher')) { x.classList.add('sicher'); x.textContent = 'Vergessen'; setTimeout(() => { if (x.isConnected) { x.classList.remove('sicher'); x.replaceChildren(ico('x')); } }, 3000); return; }
        try { await loeschen('/api/gedaechtnis/' + encodeURIComponent(e.id)); z.classList.add('weg'); setTimeout(() => z.remove(), 350);
          d.eintraege = d.eintraege.filter(y => y !== e);
          toast('Vergessen', { rueckgaengig: async () => { await post('/api/gedaechtnis', { text: e.text, art: e.art }); LADER.gedaechtnis(); } });
        } catch (y) { toast('Ging nicht: ' + y.message); }
      };
      g.append(z);
    }
    box.append(g);
  }
  const verbrauch = (d.verbrauch || []).filter(v => passt(v.artikel));
  if (verbrauch.length) {
    irgendwas = true; box.append(abschnitt('Verbrauch'));
    const g = h('div.gruppe.verbrauch');
    for (const v of verbrauch) {
      let sub = 'Rhythmus wird noch gelernt', anteil = null;
      if (v.haelt_etwa_tage && v.naechstes_mal_leer) {
        const rest = Math.round((new Date(v.naechstes_mal_leer) - jetzt()) / 864e5);
        sub = 'Hält ca. ' + v.haelt_etwa_tage + ' Tage · ' + (rest > 0 ? 'leer in ca. ' + rest + ' Tagen' : 'müsste bald leer sein');
        anteil = Math.max(0, Math.min(1, rest / v.haelt_etwa_tage));
      } else if (v.zuletzt_leer) sub = 'Zuletzt leer am ' + new Date(v.zuletzt_leer).toLocaleDateString('de-DE', { day: 'numeric', month: 'short' });
      const bal = anteil == null ? null : h('div.balken', h('i', { style: `width:${Math.round(anteil * 100)}%;background:${anteil < .2 ? 'var(--orange)' : 'var(--akzent)'}` }));
      g.append(h('div.zeile', h('span.art-ico', { style: 'background:var(--akzent-weich)' }, '📦'), h('div.haupt', h('div.titel', v.artikel), h('div.sub', sub), bal)));
    }
    box.append(g);
  }
  if (!irgendwas) box.append(h('div.karte', h('div.leer', h('span.gross', '🧠'), q ? 'Nichts gefunden.' : NAME + ' lernt mit jedem Gespräch dazu – hier erscheint, was er sich merkt.')));
}
LADER.gedaechtnis = async () => {
  gedZeichnen();
  try { gedDaten = await api('/api/gedaechtnis'); dirty.delete('gedaechtnis'); gedZeichnen(); }
  catch (e) { $('#gedaechtnis').replaceChildren(h('div.leer', 'Konnte nicht laden: ' + e.message)); }
};
$('#ged-suche').addEventListener('input', e => { gedSuche = e.target.value; gedZeichnen(); });
$('#neu-merken').addEventListener('click', () => {
  let art = 'fakt';
  const seg = h('div.segment', Object.entries(ARTEN).map(([k, [t]]) => h('button' + (k === art ? '.an' : ''), { onclick: ev => { art = k; seg.querySelectorAll('button').forEach(b => b.classList.toggle('an', b === ev.currentTarget)); } }, t.split(' ')[0] === 'So' ? 'Regel' : t)));
  const text = h('textarea.feld', { placeholder: 'z. B. Ich trinke Hafermilch', rows: 3, style: 'height:96px;padding:12px 14px;resize:none' });
  blatt('Merken', h('div', seg, text), { fertigText: 'Sichern', fertig: async () => {
    if (!text.value.trim()) return false;
    await post('/api/gedaechtnis', { text: text.value.trim(), art }); toast('Gemerkt ✓'); LADER.gedaechtnis();
  } });
  setTimeout(() => text.focus(), 350);
});

/* ============================== Geplant ============================== */
LADER.geplant = async () => {
  const box = $('#geplant');
  if (!box.children.length) box.append(h('div.skelett', { style: 'height:160px' }));
  let d; try { d = await api('/api/geplant'); dirty.delete('geplant'); } catch (e) { box.replaceChildren(h('div.leer', 'Konnte nicht laden: ' + e.message)); return; }
  box.innerHTML = '';
  if (!d.length) { box.append(h('div.karte', h('div.leer', h('span.gross', '⏰'), 'Nichts geplant.', h('br'), 'Sag z. B. „Erinner mich morgen um 9 an den Zahnarzt“.'))); return; }
  let tag = '', g = null;
  for (const p of d) {
    const w = new Date(p.wann), t = isoTag(w);
    if (t !== tag) { tag = t; box.append(abschnitt(tagName(t))); g = h('div.gruppe.plan'); box.append(g); }
    const typ = p.typ === 'nachkauf' ? ['🛒', 'Nachkauf'] : p.typ === 'auftrag' ? ['🤖', 'Auftrag' + (p.wiederholen && p.wiederholen !== 'einmalig' ? ' · ' + p.wiederholen : '')]
      : p.typ === 'anruf' ? ['📞', 'Anruf'] : ['🔔', 'Erinnerung'];
    const x = h('button.loeschen', { 'aria-label': 'Löschen' }, ico('x'));
    const z = h('div.zeile', h('div.zeit', uhrzeit(w)), h('div.haupt', h('div.titel', p.text), h('div.sub', typ[0] + ' ' + typ[1])), x);
    x.onclick = async () => {
      if (!x.classList.contains('sicher')) { x.classList.add('sicher'); x.textContent = 'Löschen'; setTimeout(() => { if (x.isConnected) { x.classList.remove('sicher'); x.replaceChildren(ico('x')); } }, 3000); return; }
      try { await loeschen('/api/geplant/' + encodeURIComponent(p.id)); z.classList.add('weg'); setTimeout(() => z.remove(), 350); toast('Gelöscht'); }
      catch (y) { toast('Ging nicht: ' + y.message); }
    };
    g.append(z);
  }
};
$('#neu-erinnerung').addEventListener('click', () => { zeigen('chat'); feld.value = 'Erinner mich '; feldAnpassen(); feld.focus(); });

/* ============================== Mitteilungen ============================== */
function schluesselBytes(b) { const p = '='.repeat((4 - b.length % 4) % 4); const r = atob((b + p).replace(/-/g, '+').replace(/_/g, '/')); return Uint8Array.from([...r].map(c => c.charCodeAt(0))); }
const standalone = window.matchMedia('(display-mode: standalone)').matches || navigator.standalone;
let pushStatus = 'unbekannt', swReg = null;
async function pushPruefen() {
  const box = $('#pushkarte'); box.innerHTML = '';
  if (!('serviceWorker' in navigator)) { pushStatus = 'nicht möglich'; return; }
  try { swReg = await navigator.serviceWorker.register('/sw.js'); await navigator.serviceWorker.ready; } catch (e) { pushStatus = 'nicht möglich'; return; }
  if (!('PushManager' in window)) {
    pushStatus = standalone ? 'nicht möglich' : 'Home-Bildschirm nötig';
    if (!standalone) box.append(h('div.karte.push-karte', h('span.em', '📲'), h('div.haupt', h('b', NAME + ' auf den Home-Bildschirm'), 'Teilen → „Zum Home-Bildschirm“ – dann kann ' + NAME + ' dir Mitteilungen schicken.')));
    return;
  }
  let abo = await swReg.pushManager.getSubscription();
  if (abo) {
    try {
      const sk = await api('/api/push/schluessel'); const alt = abo.options && abo.options.applicationServerKey;
      const gleich = !alt || [...new Uint8Array(alt)].join() === [...schluesselBytes(sk.schluessel)].join();
      if (gleich) { pushStatus = 'an'; post('/api/push/abo', abo.toJSON()).catch(() => {}); return; }
      await abo.unsubscribe();
    } catch (e) { return; }
  }
  pushStatus = Notification.permission === 'denied' ? 'blockiert' : 'aus';
  box.append(h('div.karte', h('div.push-karte', h('span.em', '🔔'), h('div.haupt', h('b', 'Mitteilungen von ' + NAME), 'Erinnerungen, Briefing, Nachkäufe und lange Antworten.')),
    h('button.knopf', { style: 'margin-top:12px', onclick: pushAn }, 'Mitteilungen erlauben')));
}
async function pushAn() {
  try {
    const erlaubt = await Notification.requestPermission();
    if (erlaubt !== 'granted') { toast('Nicht erlaubt – in den iPhone-Einstellungen änderbar'); pushStatus = 'blockiert'; return; }
    const sk = await api('/api/push/schluessel');
    const neu = await swReg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: schluesselBytes(sk.schluessel) });
    await post('/api/push/abo', neu.toJSON()); await post('/api/push/test', {});
    pushStatus = 'an'; $('#pushkarte').innerHTML = ''; toast('Mitteilungen sind an ✓');
  } catch (e) { toast('Fehler: ' + e.message); }
}

/* ============================== Einstellungen ============================== */
function schalter(an, beiAenderung) {
  const i = h('input', { type: 'checkbox', checked: an, onchange: () => beiAenderung(i.checked) });
  return h('label.schalter', i, h('span'));
}
function einstellungen() {
  const kostenFeld = h('span.rechts', '…');
  api('/api/kosten').then(k => { kostenFeld.textContent = 'ca. ' + (k.usd || 0).toLocaleString('de-DE', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' $'; })
    .catch(() => { kostenFeld.textContent = '–'; });
  const zeile = (em, titel, rechts, onclick) => h('div.zeile' + (onclick ? '.klickbar' : ''), { onclick, style: '--einzug:58px' },
    h('span.art-ico', { style: 'background:var(--fuell);color:var(--text)' }, em), h('div.haupt', h('div.titel', titel)), rechts);
  const inhalt = h('div',
    h('div.gruppe.mem', zeile('🔊', 'Antworten vorlesen', schalter(tonAn, v => { audioEntsperren(); tonAn = v; merk('theo-ton', v); tonKnopf(); })),
      zeile('🔔', 'Mitteilungen', h('span.rechts', pushStatus === 'an' ? 'An' : pushStatus === 'aus' ? h('button', { style: 'color:var(--akzent)', onclick: () => { b.zu(); zeigen('heute'); } }, 'Einschalten') : pushStatus)),
      zeile('💶', 'Claude-Kosten diesen Monat', kostenFeld)),
    h('div.gruppe.mem',
      zeile('🔎', 'Jetzt Mails & Termine prüfen', h('span.rechts', '›'), async () => {
        b.zu(); toast(NAME + ' schaut nach …', { dauer: 20000 });
        try { const r = await post('/api/autopilot/jetzt', {}); toast(r.eintrag.split('\n')[0], { dauer: 6000 }); heuteDaten = null; if (aktuell === 'heute') LADER.heute(); }
        catch (e) { toast('Ging nicht: ' + e.message); }
      }),
      zeile('🌙', 'Abendbericht jetzt schicken', h('span.rechts', '›'), async () => {
        b.zu(); toast(NAME + ' schreibt den Bericht …', { dauer: 20000 });
        try { await post('/api/abendbericht', {}); toast('Bericht ist unterwegs ✓'); } catch (e) { toast('Ging nicht: ' + e.message); }
      })),
    h('div.gruppe.mem', zeile('🛠️', 'Einrichtung & Siri', h('span.rechts', '›'), () => { location.href = C.einrichten; }),
      zeile('🩺', 'Selbsttest', h('span.rechts', '›'), () => { location.href = C.basis + '/pruefen?key=' + encodeURIComponent(C.key); })),
    h('div.gruppe.mem', zeile('🗑️', 'Chatverlauf löschen', null, () => {
      verlauf = []; merk('theo-verlauf', []); chatZeichnen(); b.zu(); toast('Chatverlauf gelöscht');
    })),
    h('p', { style: 'text-align:center;color:var(--text2);font-size:13px;margin:16px 0 0' }, NAME + ' · ' + (C.person || '')));
  const b = blatt('Einstellungen', inhalt);
}
document.querySelectorAll('.einstellungen').forEach(b => b.addEventListener('click', einstellungen));

/* ============================== Start ============================== */
document.addEventListener('visibilitychange', () => {
  if (document.hidden) return;
  if (aktuell && aktuell !== 'chat') LADER[aktuell]();
  $('#heute-gruss').textContent = gruss();
});
// Beim Wechsel zu einer Ansicht, die durch den Chat veraltet ist, frisch laden – sonst aus dem Zwischenspeicher.
const start = C.start === 'listen' ? 'listen' : lies('theo-reiter', C.start || 'chat');
feldAnpassen();
zeigen(start);
pushPruefen();
// Daten im Hintergrund vorwärmen, damit jeder Reiter sofort da ist
setTimeout(() => { if (aktuell !== 'heute') api('/api/heute').then(d => { heuteDaten = d; merk('theo-heute', d); }).catch(() => {});
  if (aktuell !== 'listen') api('/api/listen').then(d => { listenDaten = d; merk('theo-listen', d); }).catch(() => {}); }, 800);
})();
