# -*- coding: utf-8 -*-
"""
Musterdepots für das Aktien-Radar: 4 Depots mit je 200.000 € Startkapital.
Kauf direkt aus den Screenern ("+"), Bewertung mit den Kursen des letzten Laufs,
Wertverlauf je Lauf. Gespeichert wird nur im Browser (die Seite ist öffentlich).
"""
import json


def depots_html(stand):
    return DEPOT_TEIL.replace("__STAND__", json.dumps(stand))


DEPOT_TEIL = r"""
<style>
#md{font-size:14px}
#md .leiste{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:8px 0}
#md select{font-size:15px;padding:3px;max-width:340px}
#md table{border-collapse:collapse;width:100%;font-size:13px}
#md th{background:#f3f3f3;padding:4px;border-bottom:2px solid #bbb;text-align:right;white-space:nowrap}
#md td{padding:3px 4px;border-bottom:1px solid #eee;text-align:right;white-space:nowrap}
#md th.l,#md td.l{text-align:left}
#md .kacheln{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:8px;margin:8px 0}
#md .kachel{border:1px solid #ddd;border-radius:6px;padding:6px 10px}
#md .kachel b{display:block;font-size:17px;margin-top:2px}
#md .plus{color:#1a7f37}#md .minus{color:#c0392b}
#md .hinweis{color:#666;font-size:12px}
#md fieldset{border:1px solid #ccc;border-radius:6px;margin:10px 0;padding:6px 10px}
#md legend{font-weight:bold}
#md textarea{width:100%;height:60px;font-size:12px}
#md .tab{overflow:auto}
#radar-plusmenue{position:absolute;z-index:50;background:#fff;border:1px solid #999;border-radius:6px;box-shadow:0 3px 10px rgba(0,0,0,.25);padding:4px 0;font-size:14px}
#radar-plusmenue div{padding:6px 14px;cursor:pointer;white-space:nowrap}
#radar-plusmenue div:hover{background:#eef4fc}
#radar-plusmenue .titel{color:#666;font-size:12px;cursor:default}
#radar-plusmenue .titel:hover{background:none}
</style>
<div id="md">
<h2 id="musterdepots">Musterdepots</h2>
<p class="hinweis">Zum Testen von Strategien ohne echtes Geld. Kaufen über „+“ in den Screenern; Kurse aus dem letzten
Lauf (Stand siehe unten), keine Echtzeitkurse. Die Depots werden nur in diesem Browser gespeichert.</p>
<div class="leiste">Depot: <select id="md-wahl"></select>
<button id="md-umbenennen">Umbenennen</button>
<button id="md-zuruecksetzen">Depot zurücksetzen</button>
Ordergebühr € <input id="md-gebuehr" style="width:60px;text-align:right">
Vergleich mit <select id="md-bench"><option value="">– keinem –</option></select></div>
<div class="kacheln" id="md-kacheln"></div>
<div class="tab"><table><thead><tr><th class="l">Wert</th><th>Stück</th><th>Kaufkurs €</th><th>Kauf am</th>
<th>Kurs €</th><th>Wert €</th><th>G/V €</th><th>G/V %</th><th>Anteil</th><th></th></tr></thead>
<tbody id="md-pos"></tbody></table></div>
<div id="md-chart" style="height:320px;margin-top:8px"></div>
<fieldset><legend>Alle Depots im Vergleich</legend><div class="tab"><table><thead><tr><th class="l">Depot</th><th>Start</th>
<th>Gesamtwert €</th><th>Cash €</th><th>Performance</th><th>Vergleich</th><th>Positionen</th></tr></thead>
<tbody id="md-vergleich"></tbody></table></div></fieldset>
<fieldset><legend>Verkäufe</legend><div class="tab"><table><thead><tr><th class="l">Wert</th><th>Stück</th><th>Kaufkurs €</th>
<th>Verkauf €</th><th>Verkauft am</th><th>G/V €</th></tr></thead><tbody id="md-verk"></tbody></table></div></fieldset>
<div><button id="md-export">Depots übertragen</button></div>
<div id="md-transfer" style="display:none">Diesen Text auf dem anderen Gerät hier einfügen und „Übernehmen“ drücken:
<textarea id="md-text"></textarea><button id="md-import">Übernehmen</button></div>
<p class="hinweis" id="md-stand"></p>
</div>
<script>
(function () {
var STAND = __STAND__, KEY = 'musterdepots_v1', MEM = null, START = 200000;
function K() { return window.RADAR_KURSE || {}; }
function el(id) { return document.getElementById('md-' + id); }
function esc(s) { var d = document.createElement('span'); d.textContent = s == null ? '' : s; return d.innerHTML; }
function pr(v, n) { return (v == null || !isFinite(v)) ? '–' : v.toLocaleString('de-DE', { minimumFractionDigits: n || 0, maximumFractionDigits: n || 0 }); }
function proz(v) { return (v == null || !isFinite(v)) ? '–' : '<span class="' + (v >= 0 ? 'plus' : 'minus') + '">' + (v >= 0 ? '+' : '') + pr(v, 1) + ' %</span>'; }
function geld(v) { return (v == null || !isFinite(v)) ? '–' : '<span class="' + (v >= 0 ? 'plus' : 'minus') + '">' + (v >= 0 ? '+' : '') + pr(v) + '</span>'; }
function zahl(s) { var v = parseFloat(String(s || '').replace(/\./g, '').replace(',', '.')); return isFinite(v) ? v : null; }
function neuesDepot(i) { return { name: 'Depot ' + (i + 1), start: STAND, startCash: START, cash: START, pos: [], verk: [], verlauf: [], bench: '', benchStart: null }; }
function laden() {
  try { var s = JSON.parse(localStorage.getItem(KEY) || 'null'); if (s && s.depots) return s; } catch (e) {}
  return MEM || { aktiv: 0, gebuehr: 0, depots: [0, 1, 2, 3].map(neuesDepot) };
}
var Z = laden();
function speichern() { MEM = Z; try { localStorage.setItem(KEY, JSON.stringify(Z)); } catch (e) {} }

function kurs(p) {      // aktueller Kurs; fehlt er (z. B. ETF nicht mehr in der Liste), letzter bekannter
  var k = K()[p.t];
  if (k) { p.letzt = k.k; p.alt = false; return k.k; }
  p.alt = true; return p.letzt != null ? p.letzt : p.kauf;
}
function bewerten(d) {
  var wert = 0; d.pos.forEach(function (p) { wert += p.anz * kurs(p); });
  var gesamt = wert + d.cash, real = 0; d.verk.forEach(function (v) { real += (v.verkauf - v.kauf) * v.anz; });
  var bench = null;
  if (d.bench && d.benchStart && K()[d.bench]) bench = (K()[d.bench].k / d.benchStart - 1) * 100;
  return { wert: wert, gesamt: gesamt, perf: (gesamt / d.startCash - 1) * 100, real: real, bench: bench };
}
function verlaufPflegen() {   // ein Punkt je Lauf (Stand), wenn die Seite geöffnet wird
  Z.depots.forEach(function (d) {
    var b = bewerten(d), letzter = d.verlauf[d.verlauf.length - 1];
    var bk = d.bench && K()[d.bench] ? K()[d.bench].k : null;
    if (letzter && letzter.s === STAND) { letzter.w = b.gesamt; letzter.b = bk; }
    else d.verlauf.push({ s: STAND, w: b.gesamt, b: bk });
  });
  speichern();
}

// ---------- Kaufen / Verkaufen ----------
function kaufen(i, ticker) {
  var k = K()[ticker], d = Z.depots[i];
  if (!k) { alert('Für ' + ticker + ' ist kein Kurs vorhanden.'); return; }
  var max = Math.floor((d.cash - (Z.gebuehr || 0)) / k.k);
  var e = prompt(k.n + '\nKurs ' + pr(k.k, 2) + ' € (Stand ' + STAND + ')\nVerfügbar in „' + d.name + '“: ' + pr(d.cash) +
                 ' € (max. ' + pr(max) + ' Stück)\n\nStückzahl kaufen:', max > 0 ? '' : '0');
  if (e === null) return;
  var anz = zahl(e);
  if (!anz || anz <= 0) return;
  var kosten = anz * k.k + (Z.gebuehr || 0);
  if (kosten > d.cash + 0.005) { alert('Nicht genug Cash: ' + pr(kosten) + ' € nötig, ' + pr(d.cash) + ' € verfügbar.'); return; }
  d.cash -= kosten;
  var p = d.pos.filter(function (x) { return x.t === ticker; })[0];
  if (p) { p.kauf = (p.kauf * p.anz + k.k * anz) / (p.anz + anz); p.anz += anz; }
  else d.pos.push({ t: ticker, n: k.n, typ: k.t, anz: anz, kauf: k.k, datum: STAND, letzt: k.k });
  Z.aktiv = i; speichern(); verlaufPflegen(); zeigen();
  if (window.radarTab) radarTab('depots');
}
function verkaufen(j) {
  var d = Z.depots[Z.aktiv], p = d.pos[j], k = kurs(p);
  var e = prompt(p.n + '\nKurs ' + pr(k, 2) + ' €' + (p.alt ? ' (kein aktueller Kurs, letzter bekannter)' : '') +
                 '\n\nStückzahl verkaufen (alle: ' + pr(p.anz, p.anz % 1 ? 3 : 0) + '):', String(p.anz).replace('.', ','));
  if (e === null) return;
  var anz = zahl(e);
  if (!anz || anz <= 0) return;
  anz = Math.min(anz, p.anz);
  d.cash += anz * k - (Z.gebuehr || 0);
  d.verk.push({ t: p.t, n: p.n, anz: anz, kauf: p.kauf, verkauf: k, datum: STAND });
  p.anz -= anz;
  if (p.anz <= 1e-9) d.pos.splice(j, 1);
  speichern(); verlaufPflegen(); zeigen();
}

// ---------- "+"-Menü in den Screenern ----------
window.radarPlus = function (ticker, knopf) {
  var alt = document.getElementById('radar-plusmenue'); if (alt) alt.remove();
  var m = document.createElement('div'); m.id = 'radar-plusmenue';
  var h = '<div class="titel">' + esc((K()[ticker] || {}).n || ticker) + '</div><div data-z="r">→ Rechner</div>';
  Z.depots.forEach(function (d, i) { h += '<div data-z="' + i + '">→ ' + esc(d.name) + ' <span class="hinweis">(' + pr(d.cash) + ' € Cash)</span></div>'; });
  m.innerHTML = h; document.body.appendChild(m);
  var r = knopf.getBoundingClientRect();
  m.style.left = (window.scrollX + r.left) + 'px'; m.style.top = (window.scrollY + r.bottom + 2) + 'px';
  m.querySelectorAll('div[data-z]').forEach(function (z) {
    z.onclick = function (ev) {
      ev.stopPropagation(); m.remove();
      if (z.dataset.z === 'r') { if (window.rechnerHinzu) rechnerHinzu(ticker); }
      else kaufen(+z.dataset.z, ticker);
    };
  });
  setTimeout(function () { document.addEventListener('click', function weg() { m.remove(); document.removeEventListener('click', weg); }); }, 0);
};

// ---------- Anzeige ----------
function zeigen() {
  var d = Z.depots[Z.aktiv], b = bewerten(d);
  el('wahl').innerHTML = Z.depots.map(function (x, i) { return '<option value="' + i + '"' + (i === Z.aktiv ? ' selected' : '') + '>' + esc(x.name) + '</option>'; }).join('');
  el('gebuehr').value = pr(Z.gebuehr || 0, 2);
  el('bench').value = d.bench || '';
  el('kacheln').innerHTML =
    '<div class="kachel">Gesamtwert<b>' + pr(b.gesamt) + ' €</b></div>' +
    '<div class="kachel">Performance seit ' + esc(d.start) + '<b>' + proz(b.perf) + '</b>' + geld(b.gesamt - d.startCash) + ' €</div>' +
    '<div class="kachel">Positionen<b>' + pr(b.wert) + ' €</b>' + d.pos.length + ' Werte</div>' +
    '<div class="kachel">Cash<b>' + pr(d.cash) + ' €</b>' + pr(b.gesamt ? d.cash / b.gesamt * 100 : 0, 1) + ' %</div>' +
    '<div class="kachel">Realisiert<b>' + geld(b.real) + ' €</b>aus ' + d.verk.length + ' Verkäufen</div>' +
    (d.bench ? '<div class="kachel">Vergleich ' + esc((K()[d.bench] || {}).n || d.bench).slice(0, 28) + '<b>' + proz(b.bench) + '</b>seit Auswahl</div>' : '');
  var h = '';
  d.pos.slice().map(function (p, j) { return [p, j]; }).sort(function (a, c) { return c[0].anz * kurs(c[0]) - a[0].anz * kurs(a[0]); }).forEach(function (pj) {
    var p = pj[0], j = pj[1], k = kurs(p), w = p.anz * k;
    h += '<tr><td class="l">' + esc(p.n) + ' <span class="hinweis">' + esc(p.t) + (p.alt ? ' · kein aktueller Kurs' : '') + '</span></td>' +
         '<td>' + pr(p.anz, p.anz % 1 ? 3 : 0) + '</td><td>' + pr(p.kauf, 2) + '</td><td>' + esc(p.datum) + '</td><td>' + pr(k, 2) + '</td>' +
         '<td>' + pr(w) + '</td><td>' + geld((k - p.kauf) * p.anz) + '</td><td>' + proz((k / p.kauf - 1) * 100) + '</td>' +
         '<td>' + pr(b.gesamt ? w / b.gesamt * 100 : 0, 1) + ' %</td><td><button data-j="' + j + '">Verkaufen</button></td></tr>';
  });
  el('pos').innerHTML = h || '<tr><td class="l hinweis" colspan="10">Noch leer – im Aktien- oder ETF-Screener „+“ antippen und dieses Depot wählen.</td></tr>';
  el('pos').querySelectorAll('button[data-j]').forEach(function (bt) { bt.onclick = function () { verkaufen(+bt.dataset.j); }; });
  el('verk').innerHTML = d.verk.slice().reverse().map(function (v) {
    return '<tr><td class="l">' + esc(v.n) + '</td><td>' + pr(v.anz, v.anz % 1 ? 3 : 0) + '</td><td>' + pr(v.kauf, 2) + '</td><td>' + pr(v.verkauf, 2) +
           '</td><td>' + esc(v.datum) + '</td><td>' + geld((v.verkauf - v.kauf) * v.anz) + '</td></tr>';
  }).join('') || '<tr><td class="l hinweis" colspan="6">Keine Verkäufe.</td></tr>';
  el('vergleich').innerHTML = Z.depots.map(function (x, i) {
    var bx = bewerten(x);
    return '<tr' + (i === Z.aktiv ? ' style="font-weight:bold"' : '') + '><td class="l">' + esc(x.name) + '</td><td>' + esc(x.start) + '</td><td>' + pr(bx.gesamt) +
           '</td><td>' + pr(x.cash) + '</td><td>' + proz(bx.perf) + '</td><td>' + (x.bench ? proz(bx.bench) : '–') + '</td><td>' + x.pos.length + '</td></tr>';
  }).join('');
  el('stand').textContent = 'Kursstand: Lauf vom ' + STAND + '. Werte ohne Steuern. Fehlt bei einer Position der aktuelle Kurs ' +
    '(z. B. ETF nach der Quartals-Recherche nicht mehr in der Liste), wird der letzte bekannte Kurs verwendet – ' +
    'ETFs, die du dauerhaft halten willst, am besten in etf_eigene.csv eintragen.';
  zeichnen(d);
}
function zeichnen(d) {
  if (!window.Plotly || !document.getElementById('md-chart').offsetParent) return;
  var x = d.verlauf.map(function (v) { return v.s; }), y = d.verlauf.map(function (v) { return v.w; });
  var spuren = [{ x: x, y: y, name: d.name, mode: 'lines+markers', line: { color: '#1a5fb4', width: 3 } }];
  var b0 = null; d.verlauf.forEach(function (v) { if (b0 === null && v.b) b0 = v; });
  if (d.bench && b0) spuren.push({ x: x, y: d.verlauf.map(function (v) { return v.b ? b0.w * v.b / b0.b : null; }), name: 'Vergleich (gleicher Startwert)',
                                   mode: 'lines', line: { color: '#888', dash: 'dot' } });
  Plotly.react('md-chart', spuren, { margin: { t: 20, r: 10, b: 60, l: 70 }, yaxis: { title: 'Gesamtwert €', tickformat: ',.0f' },
    legend: { orientation: 'h' }, separators: ',.' }, { displayModeBar: false, responsive: true });
}

el('wahl').onchange = function () { Z.aktiv = +this.value; speichern(); zeigen(); };
el('umbenennen').onclick = function () {
  var d = Z.depots[Z.aktiv], n = prompt('Neuer Name für „' + d.name + '“:', d.name);
  if (n && n.trim()) { d.name = n.trim().slice(0, 40); speichern(); zeigen(); }
};
el('zuruecksetzen').onclick = function () {
  var d = Z.depots[Z.aktiv];
  var e = prompt('„' + d.name + '“ leeren und neu starten. Alle Positionen, Verkäufe und der Verlauf werden gelöscht.\n\nStartkapital €:', pr(START));
  if (e === null) return;
  var s = zahl(e) || START, n = neuesDepot(Z.aktiv); n.name = d.name; n.startCash = s; n.cash = s; n.bench = d.bench;
  n.benchStart = d.bench && K()[d.bench] ? K()[d.bench].k : null;
  Z.depots[Z.aktiv] = n; speichern(); verlaufPflegen(); zeigen();
};
el('gebuehr').oninput = function () { Z.gebuehr = zahl(this.value) || 0; speichern(); };
el('bench').onchange = function () {
  var d = Z.depots[Z.aktiv]; d.bench = this.value; d.benchStart = this.value && K()[this.value] ? K()[this.value].k : null;
  d.verlauf.forEach(function (v) { v.b = null; });
  speichern(); verlaufPflegen(); zeigen();
};
el('export').onclick = function () { var t = el('transfer'); t.style.display = t.style.display === 'none' ? '' : 'none'; el('text').value = JSON.stringify(Z); };
el('import').onclick = function () {
  try { var neu = JSON.parse(el('text').value); if (!neu.depots) throw 0; Z = neu; } catch (e) { alert('Text nicht lesbar.'); return; }
  speichern(); verlaufPflegen(); zeigen(); el('transfer').style.display = 'none';
};
window.depotsZeigen = zeigen;
function start() {
  var opt = '<option value="">– keinem –</option>', k = K();
  Object.keys(k).filter(function (t) { return k[t].t === 'ETF'; }).sort(function (a, b) { return k[a].n.localeCompare(k[b].n); })
    .forEach(function (t) { opt += '<option value="' + esc(t) + '">' + esc(k[t].n) + '</option>'; });
  el('bench').innerHTML = opt;
  verlaufPflegen(); zeigen();
}
if (document.readyState === 'complete') start(); else window.addEventListener('load', start);
})();
</script>
"""
