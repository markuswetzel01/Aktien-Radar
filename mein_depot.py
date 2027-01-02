# -*- coding: utf-8 -*-
"""Mein Depot mit Krisen-Ampel.

Echte Bestände liegen im Browser (localStorage). Auf Wunsch je Gerät Abgleich über ein PRIVATES Repository;
vor jedem Schreiben wird geprüft, dass es wirklich privat ist. Nie im öffentlichen Radar-Repository.
Gemessen wird der Rückgang vom Höchststand der Anlagen, bereinigt um Käufe und Verkäufe (Index wie bei einem Fonds).
"""
import json
import os


PRIVAT = os.environ.get("GITHUB_REPOSITORY_OWNER", "markuswetzel01") + "/Mein-Depot"


def html(stand, stand_iso):
    return TEIL.replace("__STANDISO__", json.dumps(stand_iso)).replace("__STAND__", json.dumps(stand)).replace("__PRIVAT__", json.dumps(PRIVAT))


TEIL = r"""
<style>
#mk{font-size:14px}
#mk .ampel{border:1px solid #ccc;border-left:10px solid var(--f);border-radius:8px;padding:12px 16px;margin:10px 0;background:#fff}
#mk .ampel h3{margin:0 0 4px;font-size:20px}
#mk .ampel p{margin:5px 0}
#mk .satz{font-weight:bold}
#mk .skala{position:relative;height:16px;border-radius:8px;margin:30px 0 26px;background:linear-gradient(90deg,#2e9d57 0 20%,#e0b400 20% 40%,#e07b00 40% 60%,#c8372d 60% 80%,#8b1a1a 80%)}
#mk .skala i{position:absolute;top:-9px;width:4px;height:34px;background:#111;border-radius:2px;transform:translateX(-2px)}
#mk .skala span{position:absolute;top:20px;font-size:12px;color:#444;transform:translateX(-50%)}
#mk .kacheln{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin:10px 0}
#mk .kachel{border:1px solid #ddd;border-radius:6px;padding:6px 10px}
#mk .kachel b{display:block;font-size:19px}
#mk .leiste{display:flex;flex-wrap:wrap;gap:8px 12px;align-items:end;margin:8px 0}
#mk .leiste label{display:flex;flex-direction:column;font-size:12.5px;color:#444;gap:2px}
#mk input[type=text]{font-size:15px;padding:5px;width:120px}
#mk input.breit{width:270px;max-width:80vw}
#mk button{font-size:14px;padding:6px 12px;border:1px solid #a9cfd0;background:#e3f0f0;border-radius:4px;cursor:pointer}
#mk button.klein{padding:2px 7px;font-size:12.5px}
#mk .hinweis{color:#666;font-size:12.5px}
#mk .sim{background:#f0f4ff;border:1px dashed #7a93d0;border-radius:6px;padding:8px 12px}
#mk .sim input{width:100%;max-width:520px;vertical-align:middle}
#mk .tab{overflow:auto;border:1px solid #ddd}
#mk table{border-collapse:collapse;width:100%;font-size:13px}
#mk th,#mk td{padding:5px 7px;border-bottom:1px solid #eee;text-align:right;white-space:nowrap}
#mk th{background:#f3f3f3}#mk .l{text-align:left}
#mk .minus{color:#b3261e}#mk .plus{color:#1a7f45}
#mk .sync{border:1px solid #d5dee5;border-radius:14px;padding:12px 18px;margin:16px 0;background:#fff}
#mk .sync p{margin:6px 0 0}
#mk .sync .ok{color:#0e7550}#mk .sync .fehler{color:#b3322c}
#mk textarea{width:100%;height:80px;box-sizing:border-box}
</style>
<div id="mk">
<h2>Mein Depot</h2>
<div id="mk-ampel"></div>
<div class="sim"><label for="mk-sim"><b>Probealarm:</b> Was sagt meine Regel bei <b id="mk-simwert"></b>?</label><br>
<input type="range" id="mk-sim" min="0" max="50" step="1"> <button class="klein" id="mk-simaus">Zurück zum echten Stand</button></div>
<div class="kacheln" id="mk-kacheln"></div>
<div class="leiste"><label>Cash gesamt inkl. Reserve €<input type="text" id="mk-cash" inputmode="decimal"></label>
<label>davon Krisenreserve €<input type="text" id="mk-reserve" inputmode="decimal"></label>
<button id="mk-zehn">Reserve auf 10 % setzen</button>
<label style="flex-direction:row;align-items:center"><input type="checkbox" id="mk-diskret"> Beträge verbergen</label></div>
<h3>Bestände</h3>
<div class="tab"><table><thead><tr><th class="l">Name</th><th>Stück</th><th>Kaufkurs €</th><th>Kurs €</th><th>Wert €</th><th>seit Kauf</th><th>Anteil</th><th></th></tr></thead><tbody id="mk-pos"></tbody></table></div>
<div class="leiste"><label>Aktie oder ETF<input class="breit" type="text" id="mk-suche" list="mk-liste" placeholder="Name, Kürzel, ISIN oder WKN"></label><datalist id="mk-liste"></datalist>
<label>Stück<input type="text" id="mk-stueck" inputmode="decimal"></label><label>Kaufkurs €<input type="text" id="mk-kauf" inputmode="decimal"></label>
<button id="mk-dazu">Hinzufügen</button></div>
<p class="hinweis" id="mk-info"></p>
<div class="sync"><label><input type="checkbox" id="mk-sync"> <b>Auf meinen Geräten automatisch abgleichen</b></label>
<p class="hinweis" id="mk-syncinfo"></p><div id="mk-wahl"></div></div>
<details><summary><b>Sicherungstext erzeugen oder einlesen</b></summary>
<p class="hinweis">Der Text enthält deine echten Bestände. Bitte nicht öffentlich ablegen.</p><textarea id="mk-text" aria-label="Sicherungstext"></textarea>
<button id="mk-raus">Text erzeugen</button> <button id="mk-rein">Text übernehmen</button> <button id="mk-weg">Alles auf diesem Gerät löschen</button></details>
</div>
<script>
(function () {
var STAND = __STAND__, ISO = __STANDISO__, KEY = 'mein_depot_v1', PAUSE = 72 * 3600 * 1000, SIM = null, GEHT = true;
var STUFEN = [
  { ab: 0, f: '#2e9d57', t: 'Alles nach Plan', r: ['Kaufen darfst du jederzeit nach Plan.'] },
  { ab: 10, f: '#e0b400', t: 'Nur beobachten', r: ['Deine Regel: nicht verkaufen, nichts umbauen. Rückgänge von 10 % gehören dazu.'] },
  { ab: 20, f: '#e07b00', t: '72 Stunden Pause', r: ['Deine Regel: 72 Stunden nichts entscheiden, danach Crash-Kompass.', 'Die Sparrate darfst du erst nach Pause und Kompass aussetzen.'] },
  { ab: 30, f: '#c8372d', t: 'Erste Hälfte der Reserve', r: ['Deine Regel: die erste Hälfte der Reserve nachkaufen{A}.', 'Verkaufen weiterhin nur nach 72 Stunden und Crash-Kompass.'], n: 'n30' },
  { ab: 40, f: '#8b1a1a', t: 'Zweite Hälfte der Reserve', r: ['Deine Regel: die zweite Hälfte der Reserve nachkaufen{A}.', 'Verkaufen weiterhin nur nach 72 Stunden und Crash-Kompass.'], n: 'n40' }];
function el(i) { return document.getElementById('mk-' + i); }
function K() { return window.RADAR_KURSE || {}; }
function esc(s) { var d = document.createElement('span'); d.textContent = s == null ? '' : s; return d.innerHTML.replace(/"/g, '&quot;'); }
function pr(v, n) { return v == null || !isFinite(v) ? '–' : v.toLocaleString('de-DE', { minimumFractionDigits: n || 0, maximumFractionDigits: n || 0 }); }
function eur(v) { return Z.diskret ? '•••' : pr(v) + ' €'; }
function zahl(s) {   // 1.234,56 und 1234.56; ein Punkt vor genau 3 Ziffern gilt als Tausenderpunkt
  s = String(s || '').replace(/[\s€]/g, ''); if (!s) return null;
  if (s.indexOf(',') >= 0) s = s.replace(/\./g, '').replace(',', '.'); else if (/^\d{1,3}(\.\d{3})+$/.test(s)) s = s.replace(/\./g, '');
  return /^\d*\.?\d+$/.test(s) || /^\d+\.$/.test(s) ? parseFloat(s) : null;
}
function leer() { return { v: 1, pos: [], cash: 0, reserve: 0, idx: 100, hoch: 100, hochIso: ISO, start: null, iso: ISO, pause: null, n30: false, n40: false, diskret: false }; }
function gueltig(z) {
  return z && z.v === 1 && Array.isArray(z.pos) && [z.idx, z.hoch, z.cash, z.reserve].every(isFinite) && z.hoch > 0 &&
    z.pos.every(function (p) { return p.t && p.anz > 0 && p.kauf > 0 && p.k > 0; });
}
function laden() { try { var z = JSON.parse(localStorage.getItem(KEY)); if (gueltig(z)) return z; } catch (e) {} return leer(); }
function sichern(art) {   // art: undefined = Eingabe, 'kurs' = nur neue Kurse, 'lokal' = nicht abgleichen
  try { localStorage.setItem(KEY, JSON.stringify(Z)); GEHT = true; } catch (e) { GEHT = false; }
  if (art !== 'lokal' && Y.an) { if (Y.offen !== 'eingabe') Y.offen = art || 'eingabe'; Y.nr++; ysichern(); planen(); }
}
var Z = laden();

// ---------- Abgleich über das private Repository ----------
var PRIVAT = __PRIVAT__, YKEY = 'mein_depot_sync', API = 'https://api.github.com/repos/' + PRIVAT, DATEI = '/contents/mein_depot.json', TIMER = null, LAEUFT = false, WAHL = null, META = {};
var Y = { an: false, sha: null, offen: null, nr: 0 };
try { var y0 = JSON.parse(localStorage.getItem(YKEY)); if (y0 && typeof y0 === 'object') Y = { an: !!y0.an, sha: y0.sha || null, offen: y0.offen || null, nr: 0 }; } catch (e) {}
function ysichern() { try { localStorage.setItem(YKEY, JSON.stringify({ an: Y.an, sha: Y.sha, offen: Y.offen })); } catch (e) {} }
function token() { try { return localStorage.getItem('radar_gh_token') || ''; } catch (e) { return ''; } }
function meldung(t, k) { META = { t: t, k: k || '' }; malen(); }
function malen() {
  el('sync').checked = Y.an; el('syncinfo').className = 'hinweis ' + (Y.an ? META.k || '' : '');
  el('syncinfo').textContent = Y.an ? META.t || 'Wird abgeglichen …' : 'Aus: Deine Bestände bleiben nur auf diesem Gerät. Ein: Sie werden zusätzlich in deinem privaten GitHub-Repository „' + PRIVAT.split('/')[1] + '“ gespeichert. Auf Geräten, die andere mitnutzen, besser aus lassen.';
  el('wahl').innerHTML = !WAHL ? '' : '<p><b>Hier und auf GitHub liegen verschiedene Stände. Welcher gilt?</b></p><p><button data-w="fern">Stand von GitHub (' + kurz(WAHL.z) + ')</button> <button data-w="hier">Stand auf diesem Gerät (' + kurz(Z) + ')</button></p>';
  el('wahl').querySelectorAll('button').forEach(function (b) { b.onclick = function () {
    var w = WAHL; WAHL = null; Y.sha = w.sha;
    if (b.dataset.w === 'fern') uebernehmen(w); else { Y.offen = 'eingabe'; ysichern(); abgleich(); } malen(); }; });
}
function kurz(z) { return z.pos.length + (z.pos.length === 1 ? ' Bestand' : ' Bestände') + (z.geaendert ? ', geändert ' + new Date(z.geaendert).toLocaleString('de-DE', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : ''); }
function ruf(pfad, opt) {
  opt = opt || {}; opt.cache = 'no-store'; opt.headers = { Accept: 'application/vnd.github+json', Authorization: 'Bearer ' + token() };
  return fetch(API + pfad, opt).then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return { s: r.status, ok: r.ok, j: j }; }); });
}
function b64(t) { var b = new TextEncoder().encode(t), s = ''; b.forEach(function (x) { s += String.fromCharCode(x); }); return btoa(s); }
function unb64(t) { return new TextDecoder().decode(Uint8Array.from(atob(t.replace(/\s/g, '')), function (c) { return c.charCodeAt(0); })); }
function kern(z) { return JSON.stringify([z.pos.map(function (p) { return [p.t, p.anz, p.kauf]; }), z.cash, z.reserve, z.pause, z.n30, z.n40]); }
function uebernehmen(f) {   // Stand von GitHub übernehmen; "Beträge verbergen" bleibt Sache des Geräts
  var d = Z.diskret, vor; Z = f.z; Z.diskret = d; Y.sha = f.sha; Y.offen = null; ysichern();
  vor = Z.iso; if (Z.pos.length) kurseHolen(); sichern(Z.iso !== vor ? 'kurs' : 'lokal'); zeigen(); fertig();
}
function fertig() { meldung('✓ Abgeglichen um ' + new Date().toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' }) + ' Uhr, privat auf GitHub gespeichert.', 'ok'); }
function planen() { clearTimeout(TIMER); TIMER = setTimeout(abgleich, 800); }
function Stopp(t) { this.t = t; }
function abgleich() {
  if (!Y.an || WAHL) return;
  if (LAEUFT) { planen(); return; }
  if (!token()) { meldung('Auf diesem Gerät fehlt der GitHub-Schlüssel. Trage ihn unter Musterdepots ganz unten ein.', 'fehler'); return; }
  LAEUFT = true;
  ruf('').then(function (x) {   // Schutz: niemals in ein öffentliches Repository schreiben
    if (x.s === 401) throw new Stopp('GitHub lehnt den Schlüssel ab. Er ist abgelaufen oder gelöscht.');
    if (!x.ok) throw new Stopp('Das private Repository „' + PRIVAT.split('/')[1] + '“ gibt es noch nicht, oder dein Schlüssel hat keinen Zugriff darauf.');
    if (x.j.private !== true) throw new Stopp('Gestoppt: Das Repository „' + PRIVAT.split('/')[1] + '“ ist öffentlich. Es wurde nichts gespeichert. Stelle es auf GitHub auf „Private“.');
    return ruf(DATEI + '?t=' + Date.now());
  }).then(function (x) {
    if (x.s === 404) return null;
    if (!x.ok) throw new Stopp('GitHub antwortet nicht wie erwartet (' + x.s + '). Deine Eingaben bleiben auf diesem Gerät.');
    var z = null; try { z = JSON.parse(unb64(x.j.content)); } catch (e) {}
    if (!gueltig(z)) throw new Stopp('Die Datei auf GitHub ist nicht lesbar. Es wurde nichts überschrieben.');
    return { z: z, sha: x.j.sha };
  }).then(function (f) {
    if (!f) { Y.sha = null; if (!Z.pos.length && !Z.cash) { Y.offen = null; ysichern(); meldung('Bereit. Sobald du etwas einträgst, wird es abgeglichen.', 'ok'); return; } return schreiben(); }
    if (f.sha === Y.sha) { if (Y.offen) return schreiben(); fertig(); return; }
    if (Y.offen !== 'eingabe' || kern(f.z) === kern(Z) || (!Z.pos.length && !Z.cash)) { uebernehmen(f); return; }
    WAHL = f; meldung('Bitte einmal entscheiden:', 'fehler');
  }).catch(function (e) { meldung(e instanceof Stopp ? e.t : 'GitHub ist gerade nicht erreichbar. Deine Eingaben bleiben auf diesem Gerät und werden später abgeglichen.', 'fehler'); })
    .then(function () { LAEUFT = false; });
}
function schreiben() {
  var nr = Y.nr, k = { message: 'Mein Depot aktualisiert', content: '' }, z = JSON.parse(JSON.stringify(Z)); z.diskret = false; z.geaendert = Date.now();
  k.content = b64(JSON.stringify(z)); if (Y.sha) k.sha = Y.sha;
  return ruf(DATEI, { method: 'PUT', body: JSON.stringify(k) }).then(function (x) {
    if (x.s === 409 || x.s === 422) { planen(); return; }   // anderes Gerät war schneller: neu lesen und vergleichen
    if (x.s === 401 || x.s === 403 || x.s === 404) throw new Stopp('Dein Schlüssel darf dort nicht schreiben. Prüfe „Contents: Read and write“ für „' + PRIVAT.split('/')[1] + '“.');
    if (!x.ok) throw new Stopp('Speichern fehlgeschlagen (' + x.s + '). Deine Eingaben bleiben auf diesem Gerät.');
    Y.sha = x.j.content.sha; if (Y.nr === nr) Y.offen = null; else planen(); ysichern(); fertig();
  });
}
function summe(f) { return Z.pos.reduce(function (s, p) { return s + f(p); }, 0); }
function wert() { return summe(function (p) { return p.anz * p.k; }); }
function hochPruefen() { if (Z.idx >= Z.hoch) { Z.hoch = Z.idx; Z.hochIso = Z.iso; Z.n30 = Z.n40 = false; } }
function kurseHolen() {   // neuer Datenstand: Index mit der Wertänderung der unveränderten Bestände fortschreiben
  if (Z.iso > ISO) return;   // ältere Seite aus dem Browser-Cache: Stand nicht zurückdrehen
  var alt = wert();
  Z.pos.forEach(function (p) { var k = K()[p.t]; p.alt = !k; if (k) p.k = k.k; });
  Z.iso = ISO;
  if (alt > 0) Z.idx *= wert() / alt;
  hochPruefen();
}
function einrichten() {   // am Einrichtungstag zählt der Kaufkurs als Startpunkt
  if (Z.start !== ISO) return;
  var kosten = summe(function (p) { return p.anz * p.kauf; });
  Z.idx = kosten > 0 ? wert() / kosten * 100 : 100; Z.hoch = Math.max(100, Z.idx); Z.hochIso = ISO;
}
function stufe(dd) { var s = 0; STUFEN.forEach(function (x, i) { if (dd >= x.ab - 1e-9) s = i; }); return s; }
function zeit(ms) { return new Date(ms).toLocaleString('de-DE', { weekday: 'long', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }); }
function ampel() {
  var echt = Math.max(0, (1 - Z.idx / Z.hoch) * 100), sim = SIM != null, dd = sim ? SIM : echt, s = STUFEN[stufe(dd)], h = '', w = wert();
  el('sim').value = Math.round(dd); el('simwert').textContent = '−' + pr(dd, sim ? 0 : 1) + ' %'; el('simaus').style.visibility = sim ? '' : 'hidden';
  if (!Z.pos.length && !sim) { el('ampel').innerHTML = '<div class="ampel" style="--f:#999"><h3>Noch keine Bestände</h3><p>Trage unten deine Aktien und ETFs ein. Mit dem Probealarm kannst du die Regeln schon ausprobieren.</p></div>'; return; }
  h += '<div class="ampel" style="--f:' + s.f + '">' + (sim ? '<p class="hinweis"><b>Probealarm, nicht der echte Stand</b></p>' : '') + '<h3>' + s.t + '</h3>';
  h += '<p>Deine Anlagen stehen <b>' + pr(dd, 1) + ' %</b> unter dem Höchststand' + (sim ? '' : ' vom ' + Z.hochIso.split('-').reverse().join('.')) +
    (w && !Z.diskret ? '. Das sind ' + eur(sim ? w * dd / 100 / (1 - echt / 100) : w * (Z.hoch / Z.idx - 1)) + ' bei deinen heutigen Beständen' : '') + '.</p>';
  s.r.forEach(function (r) { h += '<p>' + r.replace('{A}', Z.reserve ? ', das sind ' + eur(Z.reserve / 2) : '') + '</p>'; });
  if (s.n === 'n40' && !Z.n30 && !sim) h += '<p><b>Die erste Hälfte ist noch nicht als erledigt markiert.</b></p>';
  if (dd >= 10) h += '<p class="satz">„Ich kaufe gerade billiger.“</p>';
  if (!sim) {
    if (dd >= 30) h += '<p><label><input type="checkbox" data-n="n30"' + (Z.n30 ? ' checked' : '') + '> 1. Hälfte nachgekauft</label>' +
      (dd >= 40 ? ' &nbsp; <label><input type="checkbox" data-n="n40"' + (Z.n40 ? ' checked' : '') + '> 2. Hälfte nachgekauft</label>' : '') + '</p>';
    if (!Z.pause) h += '<p><button data-p="start">' + (dd >= 20 ? '72-Stunden-Pause starten' : 'Ich will verkaufen') + '</button></p>';
    else if (Date.now() < Z.pause + PAUSE) {
      h += '<p style="background:#fff6d6;padding:8px;border-radius:6px"><b>Pause läuft bis ' + zeit(Z.pause + PAUSE) + ' Uhr</b> (noch ' + Math.ceil((Z.pause + PAUSE - Date.now()) / 3600000) + ' Stunden). Bis dahin wird nichts verkauft. <button class="klein" data-p="ende">Ich verkaufe nicht, Pause beenden</button></p>';
    } else h += '<p style="background:#fff6d6;padding:8px;border-radius:6px"><b>Die 72 Stunden sind um.</b> Nächster Schritt ist der Crash-Kompass, erst danach entscheidest du. <a target="_blank" rel="noopener" href="https://claude.ai/new?q=' +
      encodeURIComponent('/crash-kompass Mein Depot steht ' + pr(dd, 1) + ' % unter dem Höchststand. Die 72 Stunden Pause sind vorbei. Bitte geh den Crash-Kompass mit mir durch.') + '">Crash-Kompass in Claude öffnen</a> <button class="klein" data-p="ende">Erledigt</button></p>';
  }
  h += '<div class="skala" role="img" aria-label="Rückgang ' + pr(dd, 1) + ' Prozent auf einer Skala von 0 bis 50 Prozent"><i style="left:' + Math.min(100, dd * 2) + '%"></i>' +
    [10, 20, 30, 40].map(function (x) { return '<span style="left:' + x * 2 + '%">−' + x + ' %</span>'; }).join('') + '</div></div>';
  el('ampel').innerHTML = h;
  el('ampel').querySelectorAll('[data-p]').forEach(function (b) { b.onclick = function () { Z.pause = b.dataset.p === 'start' ? Date.now() : null; sichern(); zeigen(); }; });
  el('ampel').querySelectorAll('[data-n]').forEach(function (b) { b.onchange = function () { Z[b.dataset.n] = b.checked; sichern(); zeigen(); }; });
}
function zeigen() {
  ampel(); malen();
  var w = wert(), kosten = summe(function (p) { return p.anz * p.kauf; }), g = w - kosten, ges = w + Z.cash;
  function ka(t, v, u) { return '<div class="kachel">' + t + '<b>' + v + '</b><span class="hinweis">' + (u || '') + '</span></div>'; }
  var anteil = ges ? Z.reserve / ges * 100 : 0;
  el('kacheln').innerHTML = ka('Gesamt', eur(ges), 'Anlagen und Cash') + ka('Angelegt', eur(w), ges ? pr(w / ges * 100) + ' % vom Ganzen' : '') +
    ka('Seit Kauf', kosten ? '<span class="' + (g < 0 ? 'minus">' : 'plus">+') + pr(g / kosten * 100, 1) + ' %</span>' : '–', kosten ? eur(g) : '') +
    ka('Reserve', eur(Z.reserve), Z.reserve > Z.cash ? '<span class="minus">höher als dein Cash</span>' : pr(anteil, 1) + ' % vom Ganzen, Ziel 10 %');
  if (document.activeElement !== el('cash')) el('cash').value = Z.diskret ? '' : (Z.cash ? pr(Z.cash) : '');
  if (document.activeElement !== el('reserve')) el('reserve').value = Z.diskret ? '' : (Z.reserve ? pr(Z.reserve) : '');
  el('cash').disabled = el('reserve').disabled = !!Z.diskret; el('diskret').checked = !!Z.diskret;
  el('pos').innerHTML = Z.pos.map(function (p, i) {
    var q = (p.k / p.kauf - 1) * 100;
    return '<tr><td class="l">' + esc(p.n) + ' <span class="hinweis">' + esc(p.t) + (p.alt ? ' · kein aktueller Kurs' : '') + '</span></td><td>' + (Z.diskret ? '•••' : pr(p.anz, p.anz % 1 ? 3 : 0)) + '</td><td>' + pr(p.kauf, 2) + '</td><td>' + pr(p.k, 2) + '</td><td>' +
      (Z.diskret ? '•••' : pr(p.anz * p.k)) + '</td><td class="' + (q < 0 ? 'minus">' : 'plus">+') + pr(q, 1) + ' %</td><td>' + (w ? pr(p.anz * p.k / w * 100, 1) + ' %' : '–') +
      '</td><td><button class="klein" data-i="' + i + '">Ändern</button></td></tr>';
  }).join('') || '<tr><td colspan="8" class="l hinweis">Noch nichts eingetragen.</td></tr>';
  el('pos').querySelectorAll('button').forEach(function (b) { b.onclick = function () { aendern(+b.dataset.i); }; });
  if (window.startNeu) startNeu();
  if (window.finPositionenNeu) finPositionenNeu();
  el('info').innerHTML = (GEHT ? (Y.an ? 'Deine Bestände liegen in diesem Browser und in deinem privaten Repository.' : 'Deine Bestände liegen nur in diesem Browser, nicht auf GitHub.') : '<b class="minus">Dieser Browser speichert nichts. Bitte unten einen Sicherungstext erzeugen.</b>') +
    ' Kurse vom ' + esc(STAND) + ', sie ändern sich erst mit dem nächsten Radar-Lauf (montags), nicht im Tagesverlauf. Reserve und Cash zählen beim Rückgang nicht mit. Keine Anlageberatung.';
}
function aendern(i) {
  var p = Z.pos[i], e = prompt(p.n + '\nNeue Stückzahl (0 = ganz entfernen):', String(p.anz).replace('.', ','));
  if (e === null) return; var a = zahl(e);
  if (a === null) { alert('Bitte eine Zahl eingeben.'); return; }
  if (a < p.anz && Z.start !== ISO) {
    var frei = Z.pause && Date.now() >= Z.pause + PAUSE;
    if (!confirm((frei ? 'Hast du den Crash-Kompass gemacht?' : 'Deine Regel: Verkaufen nur nach 72 Stunden und Crash-Kompass. Die 72 Stunden sind noch nicht um.') + '\n\nHier wird nur dein Eintrag geändert, nichts verkauft. Trotzdem eintragen?')) return;
  }
  if (a === 0) Z.pos.splice(i, 1);
  else {
    if (a > p.anz) {
      var k = zahl(prompt('Kaufkurs der ' + pr(a - p.anz, (a - p.anz) % 1 ? 3 : 0) + ' neuen Stücke in €:', pr(p.k, 2)));
      if (!k) { alert('Ohne Kaufkurs wurde nichts geändert.'); return; }
      p.kauf = (p.kauf * p.anz + k * (a - p.anz)) / a;
    }
    p.anz = a;
  }
  if (!Z.pos.length) { Z.idx = Z.hoch = 100; Z.hochIso = ISO; Z.start = null; Z.n30 = Z.n40 = false; }
  einrichten(); sichern(); zeigen();
}
el('suche').onchange = function () { var f = radarFinden(el('suche').value, K()); if (f.length === 1) el('suche').value = K()[f[0]].n + ' (' + f[0] + ')'; };
el('dazu').onclick = function () {
  var f = radarFinden(el('suche').value, K()), t = f.length === 1 ? f[0] : null, a = zahl(el('stueck').value), k = zahl(el('kauf').value);
  if (!t) { alert(radarNichtGefunden(el('suche').value, f, K())); return; }
  if (!a || !k) { alert('Bitte Stückzahl und Kaufkurs eintragen.'); return; }
  if (!Z.pos.length) { Z.start = ISO; Z.iso = ISO; Z.idx = Z.hoch = 100; Z.hochIso = ISO; }
  var p = Z.pos.filter(function (x) { return x.t === t; })[0];
  if (p) { p.kauf = (p.kauf * p.anz + k * a) / (p.anz + a); p.anz += a; }
  else Z.pos.push({ t: t, n: K()[t].n, anz: a, kauf: k, k: K()[t].k });
  ['suche', 'stueck', 'kauf'].forEach(function (i) { el(i).value = ''; });
  einrichten(); sichern(); zeigen();
};
['cash', 'reserve'].forEach(function (f) { el(f).onchange = function () { var v = zahl(el(f).value); if (v === null && el(f).value.trim()) { alert('Bitte eine Zahl eingeben.'); el(f).value = ''; } else Z[f] = v || 0; el(f).blur(); sichern(); zeigen(); }; });
el('zehn').onclick = function () { Z.reserve = Math.round((wert() + Z.cash) / 10); sichern(); zeigen(); };
el('diskret').onchange = function () { Z.diskret = el('diskret').checked; sichern('lokal'); zeigen(); };
el('sync').onchange = function () {
  Y = { an: el('sync').checked, sha: null, offen: el('sync').checked && (Z.pos.length || Z.cash) ? 'eingabe' : null, nr: 0 }; WAHL = null; META = {}; ysichern(); malen(); abgleich();
};
document.addEventListener('visibilitychange', function () { if (!document.hidden) abgleich(); });
el('sim').oninput = function () { SIM = +el('sim').value; ampel(); };
el('simaus').onclick = function () { SIM = null; ampel(); };
el('raus').onclick = function () { el('text').value = JSON.stringify(Z); el('text').select(); };
el('rein').onclick = function () {
  try { var n = JSON.parse(el('text').value); if (!gueltig(n)) throw 0; } catch (e) { alert('Der Text ist unvollständig oder kein Sicherungstext. Nichts geändert.'); return; }
  if (Z.pos.length && !confirm('Die Bestände auf diesem Gerät werden ersetzt. Fortfahren?')) return;
  Z = n; kurseHolen(); sichern(); el('text').value = ''; zeigen();
};
el('weg').onclick = function () { if (confirm(Y.an ? 'Alle Bestände auf diesem Gerät löschen und den Abgleich hier ausschalten? Der Stand auf GitHub bleibt erhalten.' : 'Alle Bestände auf diesem Gerät löschen? Das lässt sich nur mit einem Sicherungstext rückgängig machen.')) { Y = { an: false, sha: null, offen: null, nr: 0 }; WAHL = null; clearTimeout(TIMER); ysichern(); Z = leer(); SIM = null; try { localStorage.removeItem(KEY); } catch (e) {} zeigen(); } };
function los() {
  el('liste').innerHTML = Object.keys(K()).map(function (t) { return '<option value="' + esc(K()[t].n + ' (' + t + ')') + '">'; }).join('');
  var vor = Z.iso; if (Z.pos.length) { kurseHolen(); sichern(Z.iso !== vor ? 'kurs' : 'lokal'); } zeigen(); abgleich();
}
window.meinDepotZeigen = zeigen;
window.meinDepotPositionen = function () {   // für den Verkaufsrechner, bleibt im Browser
  return Z.pos.map(function (p) { return { t: p.t, n: p.n, anz: p.anz, kauf: p.kauf, k: p.k, fonds: !!K()[p.t] && K()[p.t].t === 'ETF' }; });
};
window.meinDepotStatus = function () {   // für die Startseite, bewusst ohne Beträge
  if (!Z.pos.length) return null;
  var dd = Math.max(0, (1 - Z.idx / Z.hoch) * 100), s = STUFEN[stufe(dd)];
  return { dd: dd, f: s.f, t: s.t, r: s.r[0].replace('{A}', ''), pause: !Z.pause ? '' : Date.now() < Z.pause + PAUSE ? '72-Stunden-Pause läuft bis ' + zeit(Z.pause + PAUSE) + ' Uhr.' : 'Die 72 Stunden sind um. Nächster Schritt: Crash-Kompass.' };
};
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', los); else los();
})();
</script>
"""
