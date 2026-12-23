# -*- coding: utf-8 -*-
"""
Rechner für das Aktien-Radar: Positionen (Anzahl x Kurs, eigene Renditeannahme),
Cash und Sparrate in der Ansparphase, danach Entnahme mit Abgeltungsteuer,
Teilfreistellung, Sparerpauschbetrag und Inflation. Drei Szenarien (Annahme ±2 Pp.).
Läuft komplett im Browser; Eingaben werden pro Gerät gespeichert.
"""
import json


def rechner_html(kurse):
    """kurse: {Ticker: {"n": Name, "k": Kurs in EUR, "t": "Aktie"|"ETF"}}"""
    return RECHNER_TEIL.replace("__KURSE__", json.dumps(kurse, ensure_ascii=False, separators=(",", ":")))


RECHNER_TEIL = r"""
<style>
#rech{font-size:14px}
#rech fieldset{border:1px solid #ccc;border-radius:6px;margin:8px 0;padding:6px 10px}
#rech legend{font-weight:bold}
#rech .gitter{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:6px 18px}
#rech .gitter label{display:flex;justify-content:space-between;align-items:center;gap:6px}
#rech input[type=text],#rech input:not([type]){width:90px;font-size:13px;padding:2px;text-align:right}
#rech table{border-collapse:collapse;width:100%;font-size:13px}
#rech th{background:#f3f3f3;padding:4px;border-bottom:2px solid #bbb;text-align:right;white-space:nowrap}
#rech td{padding:3px 4px;border-bottom:1px solid #eee;text-align:right;white-space:nowrap}
#rech th.l,#rech td.l{text-align:left}
#rech td input{width:70px}
#rech .weg{border:0;background:none;color:#933;font-size:16px;cursor:pointer}
#rech .erg td,#rech .erg th{font-size:14px}
#rech .hinweis{color:#666;font-size:12px}
#rech .gut{color:#1a7f37}#rech .schlecht{color:#c0392b}
#rech textarea{width:100%;height:60px;font-size:12px}
</style>
<div id="rech">
<h2 id="rechner">Rechner</h2>
<p class="hinweis">Positionen übernimmst du im Aktien- oder ETF-Screener mit „+“ → Rechner oder über die Suche unten.
Die Renditen sind deine Annahmen, keine Prognose. Keine Anlageberatung.
Deine Eingaben werden nur in diesem Browser gespeichert, nicht auf der Seite.</p>

<fieldset><legend>Positionen</legend>
<table><thead><tr><th class="l">Wert</th><th>Anzahl</th><th>Kurs €</th><th>Wert €</th><th>Rendite % p.a.</th>
<th title="Teilfreistellung: Aktien-ETF 30 %, Mischfonds 15 %, Einzelaktie, Anleihe- und Geldmarkt-ETF 0 %">Teilfreist. %</th>
<th title="Kaufwert für die Steuer; leer = heutiger Wert">Einstand €</th><th></th></tr></thead>
<tbody id="rech-pos"></tbody>
<tfoot><tr><th class="l">Summe</th><th></th><th></th><th id="rech-summe"></th><th id="rech-schnitt"></th><th colspan="3"></th></tr></tfoot></table>
<div style="margin-top:6px">Hinzufügen: <input id="rech-suche" list="rech-liste" placeholder="Name oder Kürzel" style="width:260px;text-align:left">
<datalist id="rech-liste"></datalist> <button id="rech-dazu">Übernehmen</button>
<button id="rech-frei">Freie Position</button></div>
</fieldset>

<fieldset><legend>Ansparphase</legend><div class="gitter">
<label>Weiteres Kapital (z. B. Cash) € <input id="rech-cash"></label>
<label>… angelegt zu Rendite % p.a. <input id="rech-cashr"></label>
<label>… Teilfreistellung % <input id="rech-cashtf"></label>
<label>Sparrate € pro Monat <input id="rech-spar"></label>
<label>… Rendite % p.a. <input id="rech-sparr"></label>
<label>… Teilfreistellung % <input id="rech-spartf"></label>
<label>Jahre bis zur Entnahme <input id="rech-jahre"></label>
</div></fieldset>

<fieldset><legend>Entnahmephase</legend><div class="gitter">
<label>Netto-Entnahme € pro Monat <input id="rech-netto"></label>
<label>Dauer in Jahren <input id="rech-dauer"></label>
<label>Rendite % p.a. in der Entnahme <input id="rech-entr"></label>
<label>Inflation % p.a. <input id="rech-infl"></label>
<label>Entnahme mit Inflation erhöhen <input type="checkbox" id="rech-dyn"></label>
<label title="1.000 € ledig, 2.000 € zusammen veranlagt">Sparerpauschbetrag € pro Jahr <input id="rech-pausch"></label>
<label>Steuersatz % (inkl. Soli) <input id="rech-steuer"></label>
</div></fieldset>

<fieldset class="erg"><legend>Ergebnis</legend>
<table><thead><tr><th class="l"></th><th>Pessimistisch<br>(Annahme −2 Pp.)</th><th>Deine Annahme</th><th>Optimistisch<br>(Annahme +2 Pp.)</th></tr></thead>
<tbody id="rech-erg"></tbody></table>
<div id="rech-chart" style="height:360px;margin-top:8px"></div>
<p class="hinweis" id="rech-annahmen"></p>
</fieldset>
<div><button id="rech-export">Eingaben übertragen</button> <button id="rech-reset">Alles zurücksetzen</button></div>
<div id="rech-transfer" style="display:none">Diesen Text auf dem anderen Gerät hier einfügen und „Übernehmen“ drücken:
<textarea id="rech-text"></textarea><button id="rech-import">Übernehmen</button></div>
</div>
<script>
(function () {
var KURSE = __KURSE__, KEY = 'rechner_v1', MEM = null;
window.RADAR_KURSE = KURSE;
// neutrale Beispielwerte – eigene Zahlen bleiben nur im Browser (Seite ist öffentlich)
var STANDARD = { pos: [], cash: 10000, cashr: 6, cashtf: 30, spar: 500, sparr: 6, spartf: 30, jahre: 10,
                 netto: 1500, dauer: 20, entr: 4, infl: 2.5, dyn: false, pausch: 1000, steuer: 26.375 };
var FELDER = ['cash', 'cashr', 'cashtf', 'spar', 'sparr', 'spartf', 'jahre', 'netto', 'dauer', 'entr', 'infl', 'pausch', 'steuer'];
function el(id) { return document.getElementById('rech-' + id); }
function esc(s) { var d = document.createElement('span'); d.textContent = s == null ? '' : s; return d.innerHTML; }
function zahl(s, d) { if (s === '' || s == null) return d; var v = parseFloat(String(s).replace(/\./g, '').replace(',', '.')); return isFinite(v) ? v : d; }
function dez(s, d) { if (s === '' || s == null) return d; var v = parseFloat(String(s).replace(',', '.')); return isFinite(v) ? v : d; }
function eur(v) { return v == null ? '–' : Math.round(v).toLocaleString('de-DE') + ' €'; }
function pr(v, n) { return (v == null || !isFinite(v)) ? '' : v.toLocaleString('de-DE', { minimumFractionDigits: n || 0, maximumFractionDigits: n || 0 }); }
function laden() {
  try { var s = JSON.parse(localStorage.getItem(KEY) || 'null'); if (s) return s; } catch (e) {}
  return MEM || JSON.parse(JSON.stringify(STANDARD));
}
var Z = laden();
function speichern() { MEM = Z; try { localStorage.setItem(KEY, JSON.stringify(Z)); } catch (e) {} }

// ---------- Positionen ----------
function tfStandard(t) { return t === 'ETF' ? 30 : 0; }
window.rechnerHinzu = function (ticker) {
  var k = KURSE[ticker];
  if (!k) { alert('Für ' + ticker + ' ist kein Kurs vorhanden.'); return; }
  var da = Z.pos.filter(function (p) { return p.t === ticker; })[0];
  if (!da) Z.pos.push({ t: ticker, n: k.n, k: k.k, a: 0, r: 6, tf: tfStandard(k.t), e: '' });
  speichern(); positionen(); rechnen();
  if (window.radarTab) radarTab('rechner');
  var zeile = document.querySelector('#rech-pos tr[data-t="' + CSS.escape(ticker) + '"] input');
  if (zeile) { zeile.focus(); zeile.select(); }
};
function positionen() {
  var h = '';
  Z.pos.forEach(function (p, i) {
    var aktuell = KURSE[p.t] ? KURSE[p.t].k : null;
    if (aktuell && !p.kFest) p.k = aktuell;     // Kurs aus dem letzten Lauf übernehmen
    h += '<tr data-t="' + esc(p.t) + '"><td class="l">' + esc(p.n) + (p.t ? ' <span class="hinweis">' + esc(p.t) + '</span>' : '') + '</td>' +
         '<td><input data-i="' + i + '" data-f="a" value="' + pr(p.a, p.a % 1 ? 3 : 0) + '"></td>' +
         '<td><input data-i="' + i + '" data-f="k" value="' + pr(p.k, 2) + '"></td>' +
         '<td id="rech-w' + i + '">' + pr(p.a * p.k) + '</td>' +
         '<td><input data-i="' + i + '" data-f="r" value="' + pr(p.r, 1) + '"></td>' +
         '<td><input data-i="' + i + '" data-f="tf" value="' + pr(p.tf) + '"></td>' +
         '<td><input data-i="' + i + '" data-f="e" value="' + (p.e === '' || p.e == null ? '' : pr(p.e)) + '" placeholder="= Wert"></td>' +
         '<td><button class="weg" data-i="' + i + '" title="Entfernen">×</button></td></tr>';
  });
  el('pos').innerHTML = h || '<tr><td class="l hinweis" colspan="8">Noch keine Positionen – im Screener „+“ antippen.</td></tr>';
  el('pos').querySelectorAll('input').forEach(function (inp) {
    inp.oninput = function () {
      var p = Z.pos[+inp.dataset.i], f = inp.dataset.f;
      if (f === 'e') p.e = inp.value.trim() === '' ? '' : zahl(inp.value, '');
      else if (f === 'r') p.r = dez(inp.value, 0);
      else if (f === 'a') p.a = dez(inp.value.replace(/\./g, ''), 0);
      else if (f === 'k') { p.k = dez(inp.value.replace(/\./g, ''), 0); p.kFest = true; }
      else p[f] = zahl(inp.value, 0);
      el('w' + inp.dataset.i).textContent = pr(p.a * p.k);
      speichern(); rechnen();
    };
  });
  el('pos').querySelectorAll('.weg').forEach(function (b) {
    b.onclick = function () { Z.pos.splice(+b.dataset.i, 1); speichern(); positionen(); rechnen(); };
  });
}
var liste = '';
Object.keys(KURSE).forEach(function (t) { liste += '<option value="' + esc(KURSE[t].n + ' (' + t + ')') + '">'; });
el('liste').innerHTML = liste;
el('dazu').onclick = function () {
  var m = /\(([^()]+)\)\s*$/.exec(el('suche').value);
  var t = m ? m[1] : el('suche').value.trim().toUpperCase();
  if (KURSE[t]) { rechnerHinzu(t); el('suche').value = ''; } else alert('Nicht gefunden. Bitte aus der Liste wählen.');
};
el('frei').onclick = function () {
  var n = prompt('Name der Position (z. B. Immobilienfonds, Festgeld):'); if (!n) return;
  Z.pos.push({ t: '', n: n, k: 1, a: 0, r: 4, tf: 0, e: '', kFest: true }); speichern(); positionen(); rechnen();
};

// ---------- Rechnung ----------
function simulieren(d) {
  // Töpfe: [Wert, Einstand, Rendite, Teilfreistellung]
  var toepfe = Z.pos.map(function (p) { var w = p.a * p.k; return [w, p.e === '' || p.e == null ? w : p.e, p.r + d, p.tf]; });
  toepfe.push([Z.cash, Z.cash, Z.cashr + d, Z.cashtf]);
  var spar = [0, 0, Z.sparr + d, Z.spartf]; toepfe.push(spar);
  var monate = Math.round(Z.jahre * 12), verlauf = [], eingezahlt = 0, startwert = 0;
  toepfe.forEach(function (t) { startwert += t[0]; });
  verlauf.push(startwert);
  for (var m = 1; m <= monate; m++) {
    toepfe.forEach(function (t) { t[0] *= Math.pow(1 + t[2] / 100, 1 / 12); });
    spar[0] += Z.spar; spar[1] += Z.spar; eingezahlt += Z.spar;
    if (m % 12 === 0 || m === monate) { var s = 0; toepfe.forEach(function (t) { s += t[0]; }); verlauf.push(s); }
  }
  var V = 0, B = 0, TF = 0;
  toepfe.forEach(function (t) { V += t[0]; B += t[1]; TF += t[0] * t[3]; });
  TF = V > 0 ? TF / V / 100 : 0;
  var kapital = V, einstand = B, s = Z.steuer / 100, steuern = 0, leer = null, netto = Z.netto, rEnt = Z.entr + d;
  var em = Math.round(Z.dauer * 12);
  for (var j = 0; j < em; j++) {
    if (j % 12 === 0) { var pausch = Z.pausch; if (j > 0 && Z.dyn) netto *= 1 + Z.infl / 100; }
    V *= Math.pow(1 + rEnt / 100, 1 / 12);
    if (V <= 0) { if (leer === null) leer = j; continue; }
    var f = Math.max(0, (V - B) / V) * (1 - TF), G;
    if (netto * f <= pausch) G = netto; else G = (netto - pausch * s) / (1 - f * s);
    if (G >= V) { if (leer === null) leer = j; G = V; }
    var steuerpfl = G * f, st = Math.max(0, steuerpfl - pausch) * s;
    pausch = Math.max(0, pausch - steuerpfl); steuern += st;
    B -= B * (G / V); V -= G;
    if ((j + 1) % 12 === 0) verlauf.push(Math.max(0, V));
  }
  return { kapital: kapital, einstand: einstand, eingezahlt: eingezahlt, startwert: startwert, rest: Math.max(0, V),
           steuern: steuern, leer: leer, verlauf: verlauf, tf: TF };
}
function nachhaltig(d) {   // höchste Netto-Entnahme, die genau über die Dauer reicht
  var alt = Z.netto, lo = 0, hi = 100000;
  for (var i = 0; i < 40; i++) { Z.netto = (lo + hi) / 2; var r = simulieren(d); if (r.leer === null) lo = Z.netto; else hi = Z.netto; }
  Z.netto = alt; return lo;
}
function rechnen() {
  FELDER.forEach(function (f) { Z[f] = (f === 'cash' || f === 'spar' || f === 'netto' || f === 'pausch') ? zahl(el(f).value, 0) : dez(el(f).value, 0); });
  Z.dyn = el('dyn').checked; speichern();
  var summe = 0, gew = 0;
  Z.pos.forEach(function (p) { summe += p.a * p.k; gew += p.a * p.k * p.r; });
  el('summe').textContent = pr(summe);
  el('schnitt').textContent = summe ? 'Ø ' + pr(gew / summe, 1) : '';
  var sz = [-2, 0, 2].map(simulieren), nh = [-2, 0, 2].map(nachhaltig);
  var real = Math.pow(1 + Z.infl / 100, Z.jahre);
  function zeile(titel, fn, cls) { return '<tr><td class="l">' + titel + '</td>' + sz.map(function (r, i) { return '<td' + (cls ? ' class="' + cls(r, i) + '"' : '') + '>' + fn(r, i) + '</td>'; }).join('') + '</tr>'; }
  var h = zeile('Heutiges Vermögen', function (r) { return eur(r.startwert); }) +
    zeile('Eingezahlt bis Entnahme', function (r) { return eur(r.eingezahlt); }) +
    zeile('<b>Kapital bei Entnahmebeginn</b> (in ' + pr(Z.jahre) + ' J.)', function (r) { return '<b>' + eur(r.kapital) + '</b>'; }) +
    zeile('… in heutiger Kaufkraft', function (r) { return eur(r.kapital / real); }) +
    zeile('… davon Gewinn (steuerpflichtig)', function (r) { return eur(r.kapital - r.einstand); }) +
    zeile('Wunsch-Entnahme ' + eur(Z.netto) + ' netto/Monat über ' + pr(Z.dauer) + ' J.', function (r) {
      return r.leer === null ? 'reicht, Rest ' + eur(r.rest) : 'reicht nur ' + pr(r.leer / 12, 1) + ' Jahre';
    }, function (r) { return r.leer === null ? 'gut' : 'schlecht'; }) +
    zeile('Mögliche Netto-Entnahme/Monat für ' + pr(Z.dauer) + ' J.', function (r, i) { return eur(nh[i]); }) +
    zeile('… in heutiger Kaufkraft', function (r, i) { return eur(nh[i] / real); }) +
    zeile('Steuern während der Entnahme', function (r) { return eur(r.steuern); });
  el('erg').innerHTML = h;
  el('annahmen').innerHTML = 'Annahmen: Renditen nach Kosten, gleichmäßig pro Jahr; Szenarien verschieben alle Renditen um ±2 Prozentpunkte. ' +
    'Steuer nur auf den Gewinnanteil jeder Entnahme, abzüglich Teilfreistellung (gewichtet ' + pr(sz[1].tf * 100) + ' %) und Sparerpauschbetrag. ' +
    'Nicht enthalten: Vorabpauschale in der Ansparphase, Kirchensteuer, Kursschwankungen und Reihenfolge-Risiko, Steuern auf Dividenden. ' +
    (Z.dyn ? 'Entnahme steigt jährlich um die Inflation.' : 'Entnahme bleibt nominal gleich.');
  zeichnen(sz);
}
function zeichnen(sz) {
  if (!window.Plotly) return;
  var jahre = [], n = sz[1].verlauf.length;
  for (var i = 0; i < n; i++) jahre.push(i);
  var farben = ['#d73027', '#1a5fb4', '#1a9850'], namen = ['Pessimistisch', 'Deine Annahme', 'Optimistisch'];
  Plotly.react(el('chart'), sz.map(function (r, i) {
    return { x: jahre.slice(0, r.verlauf.length), y: r.verlauf, name: namen[i], mode: 'lines', line: { color: farben[i], width: i === 1 ? 3 : 1.5 },
             hovertemplate: 'Jahr %{x}: %{y:,.0f} €<extra>' + namen[i] + '</extra>' };
  }), { margin: { t: 20, r: 10, b: 40, l: 70 }, xaxis: { title: 'Jahre ab heute' }, yaxis: { title: 'Depotwert €', tickformat: ',.0f' },
        shapes: [{ type: 'line', x0: Z.jahre, x1: Z.jahre, yref: 'paper', y0: 0, y1: 1, line: { dash: 'dot', color: '#888' } }],
        annotations: [{ x: Z.jahre, yref: 'paper', y: 1, text: 'Entnahme beginnt', showarrow: false, xanchor: 'left' }],
        legend: { orientation: 'h' }, separators: ',.', dragmode: false }, { displayModeBar: false, responsive: true, scrollZoom: false, doubleClick: false });
}
window.rechnerZeichnen = rechnen;

// ---------- Felder, Übertragen ----------
function felderSetzen() {
  FELDER.forEach(function (f) { el(f).value = pr(Z[f], { steuer: 3, cashr: 1, sparr: 1, entr: 1, infl: 1 }[f] || 0); el(f).oninput = rechnen; });
  el('dyn').checked = !!Z.dyn; el('dyn').onchange = rechnen;
}
el('export').onclick = function () { var t = el('transfer'); t.style.display = t.style.display === 'none' ? '' : 'none'; el('text').value = JSON.stringify(Z); };
el('import').onclick = function () {
  try { Z = JSON.parse(el('text').value); } catch (e) { alert('Text nicht lesbar.'); return; }
  speichern(); felderSetzen(); positionen(); rechnen(); el('transfer').style.display = 'none';
};
el('reset').onclick = function () {
  if (!confirm('Alle Eingaben und Positionen im Rechner zurücksetzen?')) return;
  Z = JSON.parse(JSON.stringify(STANDARD)); speichern(); felderSetzen(); positionen(); rechnen();
};
felderSetzen(); positionen();
if (document.readyState === 'complete') rechnen(); else window.addEventListener('load', rechnen);
})();
</script>
"""

TABS_TEIL = r"""
<style>
#radar-tabs{margin:10px 0 14px}
#radar-tabs .gruppen{display:flex;gap:4px;flex-wrap:wrap;border-bottom:2px solid #14324f}
#radar-tabs .gruppen button{font-size:16px;padding:9px 18px;border:1px solid #ccc;border-bottom:0;background:#f3f3f3;border-radius:6px 6px 0 0;cursor:pointer}
#radar-tabs .gruppen button.an{background:#14324f;color:#fff;font-weight:bold;border-color:#14324f}
#radar-tabs .unter{display:none;gap:4px;flex-wrap:wrap;padding:7px 0;border-bottom:1px solid #ddd}
#radar-tabs .unter.an{display:flex}
#radar-tabs .unter button{font-size:14px;padding:6px 12px;border:1px solid #ccc;background:#fff;border-radius:15px;cursor:pointer}
#radar-tabs .unter button.an{background:#eef4fc;border-color:#1a5fb4;color:#1a5fb4;font-weight:bold}
@media(max-width:600px){#radar-tabs .gruppen button{font-size:14px;padding:8px 10px}#radar-tabs .unter button{font-size:13px;padding:5px 9px}}
</style>
<div id="radar-tabs"><div class="gruppen">
<button data-g="start">Start</button><button data-g="finden">Finden</button><button data-g="pruefen">Prüfen</button><button data-g="geld">Mein Geld</button>
<span style="margin-left:auto;align-self:center;font-size:13px">Analyse öffnen mit <select id="radar-link"></select></span></div>
<div class="unter" data-g="finden"><button data-tab="aktien">Aktien-Screener</button><button data-tab="etf">ETF-Screener</button><button data-tab="ranking">Ranking</button><button data-tab="topflop">Top &amp; Flop</button></div>
<div class="unter" data-g="pruefen"><button data-tab="charts">Charts</button><button data-tab="analyse">Chartanalyse</button></div>
<div class="unter" data-g="geld"><button data-tab="meindepot">Mein Depot</button><button data-tab="depots">Musterdepots</button><button data-tab="rechner">Rechner</button></div></div>
<script>
var RADAR_GRUPPEN = { start: ['start'], finden: ['aktien', 'etf', 'ranking', 'topflop'], pruefen: ['charts', 'analyse'], geld: ['meindepot', 'depots', 'rechner'] }, RADAR_ZULETZT = {};
window.radarTab = function (name) {
  var g = Object.keys(RADAR_GRUPPEN).filter(function (k) { return RADAR_GRUPPEN[k].indexOf(name) >= 0; })[0];
  RADAR_ZULETZT[g] = name;
  document.querySelectorAll('#radar-tabs [data-g]').forEach(function (b) { b.classList.toggle('an', b.dataset.g === g); });
  var favs = document.getElementById('radar-favs'); if (favs) favs.style.display = name === 'aktien' || name === 'charts' ? '' : 'none';
  if (name === 'start' && window.startNeu) window.startNeu();
  document.querySelectorAll('section[data-tab]').forEach(function (s) { s.style.display = s.dataset.tab === name ? '' : 'none'; });
  document.querySelectorAll('#radar-tabs .unter button').forEach(function (b) { b.classList.toggle('an', b.dataset.tab === name); });
  try { history.replaceState(null, '', '#' + name); } catch (e) {}   // in eingebetteten Vorschauen gesperrt
  if (name === 'charts' && window.Plotly) document.querySelectorAll('section[data-tab=charts] .js-plotly-plot').forEach(function (p) { Plotly.Plots.resize(p); });
  if (name === 'rechner' && window.rechnerZeichnen) window.rechnerZeichnen();
  if (name === 'meindepot' && window.meinDepotZeigen) window.meinDepotZeigen();
  if (name === 'depots' && window.depotsZeigen) window.depotsZeigen();
  if (name === 'analyse' && window.analyseZeigen) window.analyseZeigen();
};
document.querySelectorAll('#radar-tabs .unter button').forEach(function (b) { b.onclick = function () { radarTab(b.dataset.tab); }; });
document.querySelectorAll('#radar-tabs .gruppen button').forEach(function (b) { b.onclick = function () { radarTab(RADAR_ZULETZT[b.dataset.g] || RADAR_GRUPPEN[b.dataset.g][0]); }; });
(function () {
  var s = document.getElementById('radar-link'), h = '';
  Object.keys(RADAR_PLATTFORMEN).forEach(function (k) { h += '<option value="' + k + '">' + RADAR_PLATTFORMEN[k][0] + '</option>'; });
  s.innerHTML = h; s.value = radarPlattform();
  s.onchange = function () {
    try { localStorage.setItem('radar_link', s.value); } catch (e) {}
    ['screenerNeu', 'etfNeu', 'topflopNeu', 'rankingNeu'].forEach(function (f) { if (window[f]) window[f](); });
  };
})();
window.addEventListener('DOMContentLoaded', function () {
  var h = location.hash.replace('#', '');
  var namen = ['start', 'aktien', 'etf', 'ranking', 'topflop', 'rechner', 'meindepot', 'depots', 'charts', 'analyse'];
  var alt = { 'screener': 'aktien', 'etf-screener': 'etf' };
  h = alt[h] || h;
  radarTab(namen.indexOf(h) >= 0 ? h : 'start');
  window.addEventListener('hashchange', function () { var x = location.hash.replace('#', ''); if (namen.indexOf(x) >= 0) radarTab(x); });
});
</script>
"""
