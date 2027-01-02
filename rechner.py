# -*- coding: utf-8 -*-
"""
Kapitalanlagenrechner: Ansparen (Positionen aus den Screenern, Kapital, Sparrate mit Steigerung, Einmalzahlungen,
Vorabpauschale) und Auszahlen (Rate fest, Dauer fest, Kapital erhalten) mit frei benennbaren Szenarien.
Beim Übergang wird das Depot nicht verkauft: Steuer fällt erst anteilig bei den Auszahlungen an.
Läuft komplett im Browser; Eingaben werden pro Gerät gespeichert (rechner_v2, übernimmt rechner_v1).
"""
import json


def rechner_html(kurse):
    """kurse: {Ticker: {"n": Name, "k": Kurs in EUR, "t": "Aktie"|"ETF"}}"""
    return RECHNER_TEIL.replace("__KURSE__", json.dumps(kurse, ensure_ascii=False, separators=(",", ":")))


RECHNER_TEIL = r"""
<style>
#rech{font-size:14px}
#rech .oben{display:flex;justify-content:space-between;align-items:flex-end;gap:14px 30px;flex-wrap:wrap;margin-bottom:16px}
#rech .oben h2{margin-bottom:6px}
#rech .oben p{margin:0;max-width:60ch}
#rech .haupt{text-align:right;margin-left:auto}
#rech .haupt b{display:block;font-size:40px;line-height:1.1;font-weight:700;font-stretch:115%;letter-spacing:-.02em}
#rech .seg{display:inline-flex;border:1px solid #a9bac6;border-radius:9px;overflow:hidden;background:#fff}
#rech .seg button,#rech .seg button.an{border:0;border-radius:0;background:none;padding:8px 14px;font-size:14px;cursor:pointer}
#rech .seg button+button{border-left:1px solid #d5dee5}
#rech .seg button.an{background:#1d6f78;color:#fff;font-weight:600}
#rech .phase{margin-bottom:14px}#rech .phase button,#rech .phase button.an{font-size:16px;padding:10px 22px}
#rech .spalten{display:grid;grid-template-columns:minmax(330px,390px) minmax(0,1fr);gap:16px;align-items:start}
#rech .box{background:#fff;border:1px solid #d5dee5;border-radius:14px;padding:16px 18px;margin-bottom:16px}
#rech .box h3{margin:0 0 12px;display:flex;justify-content:space-between;align-items:center;gap:10px}
#rech .zwei{display:grid;grid-template-columns:1fr 1fr;gap:10px 12px}
#rech .fe{display:block;font-size:12.5px;color:#52657a}
#rech .fe span{display:flex;align-items:center;background:#fff;border:1px solid #b8c6d1;border-radius:8px;margin-top:3px;color:#52657a}
#rech .fe span:focus-within{outline:3px solid #f0bd55;outline-offset:1px}
#rech .fe input,#rech .fe input[type=text]{border:0;background:none;width:100%;min-width:0;padding:8px 4px 8px 10px;font-size:15px;text-align:left;outline:0;color:#10243a}
#rech .fe i{font-style:normal;padding-right:10px;white-space:nowrap}
#rech .ha{display:flex;gap:9px;align-items:center;margin:10px 0;font-size:14px}
#rech .ha input{width:18px;height:18px;margin:0}
#rech .post{border-top:1px solid #d5dee5;padding:10px 0}
#rech .post .kopf{display:flex;gap:8px;align-items:baseline}
#rech .post .kopf b{flex:1;font-weight:600;overflow-wrap:anywhere}
#rech .post .f3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;margin-top:6px}
#rech .post .fe input{font-size:14px;padding:6px 2px 6px 8px}
#rech .post .fe i{padding-right:7px}
#rech .weg{border:0;background:none;color:#8a2c26;font-size:19px;line-height:1;cursor:pointer;padding:4px 6px}
#rech .dazu{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}
#rech .dazu input{flex:1;min-width:150px;font-size:14px;text-align:left}
#rech .sz{border:1px solid #d5dee5;border-radius:10px;padding:9px 12px;margin-bottom:8px;cursor:pointer}
#rech .sz.an{border-color:#1d6f78;background:#eef6f6;box-shadow:inset 4px 0 0 var(--f)}
#rech .sz .kopf{display:flex;align-items:center;gap:8px}
#rech .sz .p{width:12px;height:12px;border-radius:50%;border:2px solid var(--f);flex:none}#rech .sz.an .p{background:var(--f)}
#rech .sz input[type=text]{border:0;background:none;padding:2px 0;font-weight:600;font-size:15px;flex:1;min-width:0;text-align:left;width:auto}
#rech .sz input[type=range]{width:100%;margin:6px 0 0}
#rech .zahlen{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));background:#d5dee5;gap:1px;border:1px solid #d5dee5;border-radius:14px;overflow:hidden;margin-bottom:16px}
#rech .zahlen div{background:#fff;padding:13px 16px;font-size:13px;color:#52657a}
#rech .zahlen b{display:block;font-size:22px;font-weight:650;color:#10243a;margin:2px 0;letter-spacing:-.01em}
#rech .roll{overflow-x:auto}
#rech table{border-collapse:collapse;width:100%}
#rech th,#rech td{text-align:right;white-space:nowrap}
#rech th.l,#rech td.l{text-align:left}
#rech tr.an td{background:#eef6f6;font-weight:600}
#rech td .p{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:7px}
#rech .hinweis{color:#52657a;font-size:12.5px}
#rech .gut{color:#0e7550}#rech .schlecht{color:#b3322c}
#rech summary{cursor:pointer;font-size:17px;font-weight:650}
#rech textarea{width:100%;height:70px;font-size:12px;box-sizing:border-box}
#rech [hidden]{display:none!important}
@media(max-width:860px){#rech .spalten{grid-template-columns:minmax(0,1fr)}#rech .haupt{text-align:left;margin:0}}
@media(max-width:560px){#rech .zahlen{grid-template-columns:1fr 1fr}#rech .zahlen b{font-size:18px}#rech .haupt b{font-size:32px}#rech .box{padding:14px}}
</style>
<div id="rech">
<div class="oben"><div><h2>Kapitalanlagenrechner</h2>
<p class="hinweis">Renditen sind deine Annahmen, keine Prognose. Deine Eingaben bleiben nur in diesem Browser.</p></div>
<div class="haupt" aria-live="polite"><span class="hinweis" id="rech-h1"></span><b id="rech-h2"></b><span class="hinweis" id="rech-h3"></span></div></div>
<div class="seg phase" data-z="tab"><button data-v="sparen">Ansparen</button><button data-v="entnahme">Auszahlen</button></div>
<div class="spalten"><div>

<div data-p="sparen">
<div class="box"><h3>Aktien und ETFs <span id="rech-summe" class="hinweis"></span></h3>
<div id="rech-pos"></div>
<div class="dazu"><input type="text" id="rech-suche" list="rech-liste" placeholder="Name, Kürzel, ISIN oder WKN" aria-label="Aktie oder ETF suchen"><datalist id="rech-liste"></datalist>
<button id="rech-dazu">Hinzufügen</button><button id="rech-frei">Eigene Position</button></div></div>

<div class="box"><h3>Einzahlungen</h3><div class="zwei">
<label class="fe">Weiteres Kapital<span><input type="text" inputmode="decimal" data-e="cash"><i>€</i></span></label>
<label class="fe">Rendite darauf<span><input type="text" inputmode="decimal" data-d="cashr"><i>%</i></span></label>
<label class="fe">Sparrate im Monat<span><input type="text" inputmode="decimal" data-e="spar"><i>€</i></span></label>
<label class="fe">Rendite darauf<span><input type="text" inputmode="decimal" data-d="sparr"><i>%</i></span></label>
<label class="fe">Zusätzlich im Jahr<span><input type="text" inputmode="decimal" data-e="jahrrate"><i>€</i></span></label>
<label class="fe">Sparrate steigt jährlich um<span><input type="text" inputmode="decimal" data-d="steig"><i>%</i></span></label>
<label class="fe">Dauer<span><input type="text" inputmode="numeric" data-d="jahre"><i>Jahre</i></span></label></div>
<h3 style="margin:18px 0 0">Einmalzahlungen <button id="rech-einmal">Hinzufügen</button></h3>
<div id="rech-einm"></div>
<p class="hinweis">Gezahlt wird jeweils am Anfang des Jahres. Rendite leer lassen heißt: gleiche Rendite wie die Sparrate.</p></div>
</div>

<div data-p="entnahme">
<div class="box"><h3>Auszahlung</h3>
<div class="seg" data-z="modus" style="display:flex;margin-bottom:8px"><button data-v="dauer" style="flex:1">Rate fest</button><button data-v="rate" style="flex:1">Dauer fest</button><button data-v="ewig" style="flex:1">Kapital erhalten</button></div>
<p class="hinweis" id="rech-modush" style="margin:0 0 12px"></p>
<div class="zwei">
<label class="fe" data-m="dauer">Netto im Monat<span><input type="text" inputmode="decimal" data-e="netto"><i>€</i></span></label>
<label class="fe"><em id="rech-dauert" style="font-style:normal"></em><span><input type="text" inputmode="numeric" data-d="dauer"><i>Jahre</i></span></label>
<label class="fe">Rendite nach Kosten<span><input type="text" inputmode="decimal" data-d="entr"><i>%</i></span></label></div>
<label class="ha"><input type="checkbox" data-c="dyn"> Auszahlung steigt jedes Jahr mit der Inflation</label></div>
<div class="box"><h3>Startkapital</h3>
<div class="seg" data-z="start" style="display:flex;margin-bottom:12px"><button data-v="auto" style="flex:1">Aus dem Ansparen</button><button data-v="hand" style="flex:1">Selbst eingeben</button></div>
<div class="zwei" id="rech-hand">
<label class="fe">Kapital<span><input type="text" inputmode="decimal" data-e="hk"><i>€</i></span></label>
<label class="fe">Davon eingezahlt<span><input type="text" inputmode="decimal" data-e="hb"><i>€</i></span></label>
<label class="fe">Teilfreistellung<span><input type="text" inputmode="decimal" data-d="htf"><i>%</i></span></label></div>
<p class="hinweis" id="rech-starth" style="margin:0"></p></div>
</div>

<div class="box"><h3>Szenarien <button id="rech-szneu">Hinzufügen</button></h3><div id="rech-sz"></div>
<p class="hinweis" style="margin:4px 0 0">Der Regler verschiebt alle deine Renditen um diesen Wert, auch die in der Auszahlung.</p></div>

<div class="box"><h3>Kosten, Inflation, Steuer</h3><div class="zwei">
<label class="fe">Kosten der ETFs (TER)<span><input type="text" inputmode="decimal" data-d="ter"><i>%</i></span></label>
<label class="fe">Inflation<span><input type="text" inputmode="decimal" data-d="infl"><i>%</i></span></label>
<label class="fe">Steuersatz mit Soli<span><input type="text" inputmode="decimal" data-d="steuer"><i>%</i></span></label>
<label class="fe">Basiszins (2026: 3,20)<span><input type="text" inputmode="decimal" data-d="basis"><i>%</i></span></label>
<label class="fe">Teilfreistellung Kapital<span><input type="text" inputmode="decimal" data-d="cashtf"><i>%</i></span></label>
<label class="fe">Teilfreistellung Sparrate<span><input type="text" inputmode="decimal" data-d="spartf"><i>%</i></span></label></div>
<p class="hinweis" style="margin:12px 0 4px">Sparerpauschbetrag im Jahr</p>
<div class="seg" data-z="pausch" style="display:flex"><button data-v="0" style="flex:1">keiner</button><button data-v="1000" style="flex:1">1.000 €</button><button data-v="2000" style="flex:1">2.000 €</button></div>
<label class="ha"><input type="checkbox" data-c="stan"> Steuern mitrechnen</label>
<label class="ha"><input type="checkbox" data-c="vorab"> Vorabpauschale jedes Jahr abziehen</label>
<p class="hinweis" style="margin:0">Teilfreistellung: Aktien-ETF 30 %, Einzelaktien und Festgeld 0&nbsp;%.</p></div>

<div class="dazu"><button id="rech-export">Eingaben übertragen</button><button id="rech-reset">Alles zurücksetzen</button></div>
<div id="rech-transfer" class="box" style="margin-top:12px" hidden>Diesen Text auf dem anderen Gerät hier einfügen und „Übernehmen“ drücken:
<textarea id="rech-text"></textarea><button id="rech-import">Übernehmen</button></div>
</div>

<div><div class="zahlen" id="rech-kpi"></div>
<div class="box"><h3>Verlauf</h3><div id="rech-chart" style="height:380px"></div></div>
<div class="box"><h3>Szenarien im Vergleich</h3><div class="roll"><table id="rech-vgl"></table></div></div>
<details class="box" id="rech-jahr"><summary>Jahr für Jahr</summary><div class="roll" style="margin-top:12px"><table id="rech-jt"></table></div></details>
<p class="hinweis" id="rech-annahmen"></p></div>
</div></div>
<script>
(function () {
var KURSE = __KURSE__, KEY = 'rechner_v2', MEM = null;
window.RADAR_KURSE = KURSE;
// neutrale Beispielwerte – eigene Zahlen bleiben nur im Browser (Seite ist öffentlich)
var STANDARD = { v: 2, tab: 'sparen', pos: [], cash: 20000, cashr: 6, cashtf: 30, spar: 300, sparr: 6, spartf: 30, jahrrate: 0, steig: 2, jahre: 25,
  einmal: [{ j: 5, b: 10000, r: '' }], szen: [{ n: 'Vorsichtig', d: -3 }, { n: 'Erwartet', d: 0 }, { n: 'Optimistisch', d: 2 }], aktiv: 1,
  ter: 0.2, infl: 2, steuer: 26.375, stan: true, vorab: true, basis: 3.2, pausch: 1000,
  modus: 'dauer', netto: 1800, dauer: 30, entr: 4, dyn: true, start: 'auto', hk: 500000, hb: 200000, htf: 30 };
var FARBE = ['#c2410c', '#1d6f78', '#0e7550', '#7c5aa6', '#a16207', '#334155'];
function el(id) { return document.getElementById('rech-' + id); }
function alle(s) { return Array.prototype.slice.call(document.querySelectorAll('#rech ' + s)); }
function esc(s) { var d = document.createElement('span'); d.textContent = s == null ? '' : s; return d.innerHTML.replace(/"/g, '&quot;'); }
function zahl(s) { var v = parseFloat(String(s).replace(/[\s€]/g, '').replace(/\./g, '').replace(',', '.')); return isFinite(v) ? v : 0; }
function dez(s) { var v = parseFloat(String(s).replace('−', '-').replace(',', '.')); return isFinite(v) ? v : 0; }
function eur(v) { return Math.round(v).toLocaleString('de-DE') + ' €'; }
function pr(v, n) { return (v == null || v === '' || !isFinite(v)) ? '' : (+v).toLocaleString('de-DE', { minimumFractionDigits: n || 0, maximumFractionDigits: Math.max(n || 0, 3) }); }
function eins(v) { return v.toLocaleString('de-DE', { minimumFractionDigits: 1, maximumFractionDigits: 1 }); }
function kopie(o) { return JSON.parse(JSON.stringify(o)); }
function heben(s) {   // Eingaben aus dem alten Rechner übernehmen
  if (!s || typeof s !== 'object') return null;
  var z = kopie(STANDARD), alt = s.v !== 2;
  Object.keys(z).forEach(function (k) { if (s[k] !== undefined && s[k] !== null) z[k] = s[k]; });
  if (alt) { z.v = 2; z.jahre = Math.round(z.jahre); z.dauer = Math.round(z.dauer); z.einmal = []; z.steig = 0; z.ter = 0;
    z.szen = [{ n: 'Vorsichtig', d: -2 }, { n: 'Erwartet', d: 0 }, { n: 'Optimistisch', d: 2 }]; z.aktiv = 1; z.tab = 'sparen'; }
  if (!Array.isArray(z.pos)) z.pos = []; if (!Array.isArray(z.einmal)) z.einmal = [];
  if (!Array.isArray(z.szen) || !z.szen.length) z.szen = kopie(STANDARD.szen);
  z.aktiv = Math.max(0, Math.min(z.aktiv, z.szen.length - 1));
  return z;
}
function lies(k) { try { return heben(JSON.parse(localStorage.getItem(k) || 'null')); } catch (e) { return null; } }
var Z = lies(KEY) || lies('rechner_v1') || kopie(STANDARD);
function speichern() { MEM = Z; try { localStorage.setItem(KEY, JSON.stringify(Z)); } catch (e) {} }

// ---------- Rechnung ----------
function jahre() { return Math.max(0, Math.min(70, Math.round(Z.jahre))); }
function satz() { return Z.stan ? Z.steuer / 100 : 0; }
function istFonds(p) { return p.tf > 0 || (KURSE[p.t] && KURSE[p.t].t === 'ETF'); }
function topf(w, b, r, tf, fonds) { return { v: w, b: b, m: Math.pow(Math.max(0, 1 + (r - (fonds ? Z.ter : 0)) / 100), 1 / 12), r: r, tf: tf / 100, f: fonds }; }
function ansparen(d) {
  var T = Z.pos.map(function (p) { var w = p.a * p.k; return topf(w, p.e === '' || p.e == null ? w : p.e, p.r + d, p.tf, istFonds(p)); });
  T.push(topf(Z.cash, Z.cash, Z.cashr + d, Z.cashtf, Z.cashtf > 0));
  var spar = topf(0, 0, Z.sparr + d, Z.spartf, Z.spartf > 0); T.push(spar);
  function summe(k) { return T.reduce(function (a, t) { return a + t[k]; }, 0); }
  var s = satz(), n = jahre(), start = summe('v'), ein = start, stSum = 0, frei = Z.stan ? Z.pausch : 0;
  var rows = [{ j: 0, e: start, ein: start, st: 0, w: start, ertrag: 0 }];
  for (var y = 1; y <= n; y++) {
    var neu = 0, fak = Math.pow(1 + Z.steig / 100, y - 1);
    Z.einmal.forEach(function (e) {
      if (Math.round(e.j) !== y || !e.b) return;
      neu += e.b;
      if (e.r === '' || e.r == null) { spar.ex = (spar.ex || 0) + e.b; } else { var t = topf(0, 0, e.r + d, Z.spartf, Z.spartf > 0); t.ex = e.b; T.push(t); }
    });
    spar.ex = (spar.ex || 0) + Z.jahrrate * fak; neu += Z.jahrrate * fak;
    T.forEach(function (t) { t.a0 = t.v; var x = t.ex || 0; t.ex = 0; t.v += x; t.b += x; t.zu = x; t.basis = t.a0 + x; });
    for (var m = 1; m <= 12; m++) {
      T.forEach(function (t) { t.v *= t.m; });
      var rate = Z.spar * fak; spar.v += rate; spar.b += rate; spar.zu += rate; spar.basis += rate * (13 - m) / 12; neu += rate;
    }
    ein += neu; frei = Z.stan ? Z.pausch : 0;
    var st = 0;
    if (s && Z.vorab) {   // Vorabpauschale: 70 % des Basiszinses, höchstens der Wertzuwachs
      var pfl = 0;
      T.forEach(function (t) { t.vp = t.f ? Math.max(0, Math.min(t.basis * Z.basis / 100 * 0.7, t.v - t.a0 - t.zu)) : 0; t.pf = t.vp * (1 - t.tf); pfl += t.pf; });
      st = Math.max(0, pfl - frei) * s; frei = Math.max(0, frei - pfl);
      T.forEach(function (t) {
        t.b += t.vp;
        var x = pfl ? st * t.pf / pfl : 0; if (x > 0 && t.v > 0) { t.b *= 1 - x / t.v; t.v -= x; }
      });
    }
    stSum += st; var w = summe('v');
    rows.push({ j: y, e: neu, ein: ein, st: st, w: w, ertrag: w + stSum - ein });
  }
  var V = summe('v'), B = summe('b'), pf = 0, tfw = 0;
  T.forEach(function (t) { pf += (t.v - t.b) * (1 - t.tf); tfw += t.v * t.tf; });
  var verkauf = Math.max(0, pf - frei) * s;
  return { rows: rows, start: start, ein: ein, ertrag: V + stSum - ein, vorab: stSum, verkauf: verkauf, brutto: V, netto: V - verkauf, b: B, tf: V > 0 ? tfw / V : 0 };
}
function auszahlen(K, B, tf, rate, r, jahreMax) {   // Steuer nur auf den Gewinnanteil jeder Auszahlung
  var V = K, s = satz(), m = Math.pow(Math.max(0, 1 + r / 100), 1 / 12), rows = [{ j: 0, rate: 0, n: 0, st: 0, w: K }], leer = null, sumN = 0, sumS = 0;
  for (var y = 1; y <= jahreMax && leer === null; y++) {
    var frei = Z.stan ? Z.pausch : 0, jn = 0, js = 0;
    for (var i = 0; i < 12; i++) {
      V *= m;
      if (V <= 0.005) { leer = (y - 1) * 12 + i; V = 0; break; }
      var f = Math.max(0, (V - B) / V) * (1 - tf), G = rate * f <= frei ? rate : (rate - frei * s) / (1 - f * s), knapp = G > V + 0.005;
      if (G > V) G = V;
      var pf = G * f, st = Math.max(0, pf - frei) * s;
      frei = Math.max(0, frei - pf); B -= B * (G / V); V -= G; jn += G - st; js += st;
      if (knapp) { leer = (y - 1) * 12 + i; V = 0; break; }
    }
    sumN += jn; sumS += js; rows.push({ j: y, rate: rate, n: jn, st: js, w: Math.max(0, V) });
    if (Z.dyn) rate *= 1 + Z.infl / 100;
  }
  return { rows: rows, leer: leer, rest: Math.max(0, V), netto: sumN, st: sumS };
}
function moeglich(K, B, tf, r, n, ziel) {
  var lo = 0, hi = Math.max(1, K);
  for (var i = 0; i < 50; i++) { var x = (lo + hi) / 2, a = auszahlen(K, B, tf, x, r, n); if (a.leer === null && a.rest >= ziel) lo = x; else hi = x; }
  return lo;
}
function phase2(A, d) {
  var hand = Z.start === 'hand', K = hand ? Z.hk : A.brutto, B = hand ? Z.hb : A.b, tf = hand ? Z.htf / 100 : A.tf, r = Z.entr + d;
  var n = Math.max(1, Math.min(70, Math.round(Z.dauer))), rate = Z.netto, max = moeglich(K, B, tf, r, n, 0);
  if (Z.modus === 'rate') rate = max;
  if (Z.modus === 'ewig') rate = moeglich(K, B, tf, r, n, K);
  return { K: K, B: B, rate: rate, max: max, n: n, a: auszahlen(K, B, tf, rate, r, Z.modus === 'dauer' ? 70 : n), w: auszahlen(K, B, tf, Z.netto, r, n) };
}
window.rechnerKern = { ansparen: ansparen, auszahlen: auszahlen, moeglich: moeglich, setzen: function (z) { Z = heben(z); }, stand: function () { return Z; } };   // für Prüfungen

// ---------- Anzeige ----------
function lang(m) { var j = Math.floor(m / 12), r = m % 12; return j + (j === 1 ? ' Jahr' : ' Jahre') + (r ? ' ' + r + (r === 1 ? ' Monat' : ' Monate') : ''); }
function kachel(t, w, h, c) { return '<div>' + t + '<b' + (c ? ' class="' + c + '"' : '') + '>' + w + '</b>' + (h || '&nbsp;') + '</div>'; }
function schnitt(d) {   // mittlere Rendite, gewichtet nach Betrag
  var w = 0, s = 0, n = Math.max(1, jahre());
  Z.pos.forEach(function (p) { w += p.a * p.k; s += p.a * p.k * p.r; });
  w += Z.cash; s += Z.cash * Z.cashr; var x = (Z.spar * 12 + Z.jahrrate) * n / 2; w += x; s += x * Z.sparr;
  return (w ? s / w : Z.sparr) + d;
}
function rechnen() {
  speichern();
  var akt = Z.szen[Z.aktiv], L = Z.szen.map(function (z) { var A = ansparen(z.d); return { A: A, E: phase2(A, z.d) }; });
  var A = L[Z.aktiv].A, E = L[Z.aktiv].E, n = jahre(), real = Math.pow(1 + Z.infl / 100, n), spar = Z.tab === 'sparen', name = esc(akt.n);
  alle('[data-p]').forEach(function (x) { x.hidden = x.dataset.p !== Z.tab; });
  alle('[data-m]').forEach(function (x) { x.hidden = Z.modus !== x.dataset.m; });
  alle('.seg').forEach(function (g) { Array.prototype.forEach.call(g.children, function (b) { var an = String(Z[g.dataset.z]) === b.dataset.v; b.classList.toggle('an', an); b.setAttribute('aria-pressed', an); }); });
  var ps = Z.pos.reduce(function (a, p) { return a + p.a * p.k; }, 0); el('summe').textContent = ps ? eur(ps) : '';
  alle('.sz').forEach(function (b, i) { b.classList.toggle('an', i === Z.aktiv); b.querySelector('.wert').textContent = (Z.szen[i].d > 0 ? '+' : Z.szen[i].d < 0 ? '−' : '±') + eins(Math.abs(Z.szen[i].d)) + ' Pp. · Ø ' + eins(spar ? schnitt(Z.szen[i].d) : Z.entr + Z.szen[i].d) + ' %'; });
  var hand = Z.start === 'hand'; el('hand').hidden = !hand;
  el('starth').textContent = hand ? 'Der Rest gilt als Gewinn und wird bei jeder Auszahlung anteilig versteuert.' : eur(A.brutto) + ' aus „' + akt.n + '“, davon ' + eur(Math.max(0, A.brutto - A.b)) + ' noch nicht versteuerter Gewinn. Das Depot wird nicht auf einmal verkauft, deshalb fällt die Steuer erst bei den Auszahlungen an.';
  el('modush').textContent = { dauer: 'Du legst die Rate fest. Wie lange reicht das Geld?', rate: 'Du legst die Dauer fest. Welche Rate ist möglich?', ewig: 'Welche Rate ist möglich, wenn am Ende noch das ganze Startkapital da ist?' }[Z.modus];
  el('dauert').textContent = Z.modus === 'dauer' ? 'Gewünschte Dauer' : 'Dauer';
  var k2 = hand ? 1 : real;
  if (spar) {
    el('h1').textContent = 'Depotwert nach ' + n + ' Jahren, ' + akt.n; el('h2').textContent = eur(A.brutto); el('h3').textContent = 'in heutiger Kaufkraft ' + eur(A.brutto / real);
    el('kpi').innerHTML = kachel('Eingezahlt', eur(A.ein), 'mit heutigem Vermögen ' + eur(A.start)) + kachel('Ertrag', eur(A.ertrag), A.ein > 0 ? (A.ertrag >= 0 ? '+' : '−') + Math.abs(Math.round(A.ertrag / A.ein * 100)) + ' % auf das Eingezahlte' : '', A.ertrag >= 0 ? 'gut' : 'schlecht') +
      kachel('Vorabpauschale', eur(A.vorab), 'Steuer während des Ansparens') + kachel('Depotwert am Ende', eur(A.brutto), 'vor Steuer auf den Verkauf') +
      kachel('Steuer bei Verkauf', eur(A.verkauf), 'nur wenn du alles auf einmal verkaufst') + kachel('Netto nach Verkauf', eur(A.netto), 'heutige Kaufkraft ' + eur(A.netto / real));
    el('vgl').innerHTML = '<thead><tr><th class="l">Szenario</th><th>Ø Rendite</th><th>Ertrag</th><th>Steuern</th><th>Depotwert</th><th>Netto nach Verkauf</th><th>Heutige Kaufkraft</th></tr></thead><tbody>' +
      L.map(function (x, i) { return '<tr' + (i === Z.aktiv ? ' class="an"' : '') + '><td class="l"><i class="p" style="background:' + FARBE[i % 6] + '"></i>' + esc(Z.szen[i].n) + '</td><td>' + eins(schnitt(Z.szen[i].d)) + ' %</td><td>' + eur(x.A.ertrag) + '</td><td>' + eur(x.A.vorab + x.A.verkauf) + '</td><td>' + eur(x.A.brutto) + '</td><td>' + eur(x.A.netto) + '</td><td>' + eur(x.A.netto / real) + '</td></tr>'; }).join('') + '</tbody>';
    el('jt').innerHTML = '<thead><tr><th class="l">Jahr</th><th>Einzahlung</th><th>Eingezahlt gesamt</th><th>Ertrag gesamt</th><th>Steuer im Jahr</th><th>Depotwert</th></tr></thead><tbody>' +
      A.rows.map(function (r) { return '<tr><td class="l">' + r.j + '</td><td>' + eur(r.e) + '</td><td>' + eur(r.ein) + '</td><td>' + eur(r.ertrag) + '</td><td>' + (r.st > .5 ? eur(r.st) : '–') + '</td><td><b>' + eur(r.w) + '</b></td></tr>'; }).join('') + '</tbody>';
  } else {
    var a = E.a, lauf = a.leer; if (Z.modus === 'dauer' && lauf === null) a = E.w;   // reicht über 70 Jahre: nur die gewünschte Dauer zeigen
    var sicht = a.rows.length - 1;
    el('h1').textContent = 'Netto im Monat, ' + akt.n; el('h2').textContent = eur(E.rate); el('h3').textContent = hand ? (Z.dyn ? 'im ersten Jahr, danach steigend' : 'gleichbleibend') : 'in heutiger Kaufkraft ' + eur(E.rate / k2);
    el('kpi').innerHTML = kachel('Startkapital', eur(E.K), hand ? 'selbst eingegeben' : 'aus dem Ansparen') + kachel('Reicht', lauf === null ? (Z.modus === 'dauer' ? 'über 70 Jahre' : E.n + ' Jahre') : lang(lauf), Z.modus === 'ewig' ? 'Startkapital bleibt erhalten' : lauf !== null && lauf < E.n * 12 && Z.modus === 'dauer' ? 'weniger als gewünscht' : 'wie gewünscht', lauf !== null && lauf < E.n * 12 && Z.modus === 'dauer' ? 'schlecht' : 'gut') +
      kachel('Möglich über ' + E.n + ' Jahre', eur(E.max), 'netto im Monat, Kapital aufgebraucht') + kachel('Ausgezahlt', eur(a.netto), 'netto in ' + sicht + ' Jahren') + kachel('Steuern', eur(a.st), 'auf den Gewinnanteil') + kachel('Rest', eur(a.rest), 'nach ' + sicht + ' Jahren');
    el('vgl').innerHTML = '<thead><tr><th class="l">Szenario</th><th>Rendite</th><th>Startkapital</th><th>Möglich im Monat</th><th>Heutige Kaufkraft</th><th>' + eur(Z.netto) + ' über ' + E.n + ' Jahre</th></tr></thead><tbody>' +
      L.map(function (x, i) { var w = x.E.w; return '<tr' + (i === Z.aktiv ? ' class="an"' : '') + '><td class="l"><i class="p" style="background:' + FARBE[i % 6] + '"></i>' + esc(Z.szen[i].n) + '</td><td>' + eins(Z.entr + Z.szen[i].d) + ' %</td><td>' + eur(x.E.K) + '</td><td>' + eur(x.E.max) + '</td><td>' + eur(x.E.max / k2) + '</td><td class="' + (w.leer === null ? 'gut">reicht, Rest ' + eur(w.rest) : 'schlecht">reicht ' + lang(w.leer)) + '</td></tr>'; }).join('') + '</tbody>';
    el('jt').innerHTML = '<thead><tr><th class="l">Jahr</th><th>Netto im Monat</th><th>Ausgezahlt im Jahr</th><th>Steuer im Jahr</th><th>Depotwert</th></tr></thead><tbody>' +
      a.rows.map(function (r) { return '<tr><td class="l">' + r.j + '</td><td>' + (r.j ? eur(r.rate) : '–') + '</td><td>' + (r.j ? eur(r.n) : '–') + '</td><td>' + (r.st > .5 ? eur(r.st) : '–') + '</td><td><b>' + eur(r.w) + '</b></td></tr>'; }).join('') + '</tbody>';
  }
  var spaet = Z.einmal.filter(function (e) { return e.b && (Math.round(e.j) > n || Math.round(e.j) < 1); }).length;
  el('annahmen').innerHTML = (spaet ? '<b class="schlecht">' + spaet + ' Einmalzahlung' + (spaet > 1 ? 'en liegen' : ' liegt') + ' außerhalb der Dauer und zählt nicht mit.</b> ' : '') +
    'Modellrechnung, keine Steuer- oder Anlageberatung. Die Rendite ist jedes Jahr gleich, Kursschwankungen und ein Crash kurz vor der Auszahlung sind nicht enthalten. ' +
    'Die Vorabpauschale wird nur für ETFs in der Ansparphase gerechnet, mit gleichbleibendem Basiszins, und beim Verkauf angerechnet. In der Auszahlungsphase ist sie nicht enthalten. Es fehlen außerdem Kirchensteuer und Steuern auf Dividenden von Einzelaktien.';
  zeichnen(L, spar);
}
function zeichnen(L, spar) {
  if (!window.Plotly || !el('chart').offsetParent) return;
  var sp = [], A = L[Z.aktiv].A;
  if (spar) sp.push({ x: A.rows.map(function (r) { return r.j; }), y: A.rows.map(function (r) { return r.ein; }), name: 'Eingezahlt', mode: 'lines', line: { color: '#a9bac6', width: 1 }, fill: 'tozeroy', fillcolor: 'rgba(169,186,198,.35)', hovertemplate: '%{y:,.0f} €' });
  L.forEach(function (x, i) {
    var R = spar ? x.A.rows : x.E.a.rows;
    if (!spar && Z.modus === 'dauer') R = R.slice(0, Math.max(E1(L[Z.aktiv].E), 1) + 1);
    sp.push({ x: R.map(function (r) { return r.j; }), y: R.map(function (r) { return r.w; }), name: esc(Z.szen[i].n), mode: 'lines', line: { color: FARBE[i % 6], width: i === Z.aktiv ? 3.5 : 1.6 }, hovertemplate: '%{y:,.0f} €' });
  });
  Plotly.react(el('chart'), sp, { margin: { t: 10, r: 10, b: 45, l: 75 }, font: { family: 'Archivo, sans-serif', color: '#10243a' }, paper_bgcolor: '#fff', plot_bgcolor: '#fff', hovermode: 'x unified',
    xaxis: { title: { text: spar ? 'Jahre ab heute' : 'Jahre ab der ersten Auszahlung' }, gridcolor: '#edf1f4', rangemode: 'tozero' }, yaxis: { tickformat: ',.0f', ticksuffix: ' €', gridcolor: '#edf1f4', rangemode: 'tozero' },
    legend: { orientation: 'h', y: 1.1 }, separators: ',.', dragmode: false }, { displayModeBar: false, responsive: true, scrollZoom: false, doubleClick: false });
}
function E1(E) { return Math.max(E.n, Math.min(70, E.a.leer === null ? E.n : Math.ceil(E.a.leer / 12))); }
window.rechnerZeichnen = rechnen;

// ---------- Listen ----------
function feld(t, attr, w, e) { return '<label class="fe">' + t + '<span><input type="text" inputmode="decimal" ' + attr + ' value="' + esc(w) + '"><i>' + e + '</i></span></label>'; }
function positionen() {
  el('pos').innerHTML = Z.pos.map(function (p, i) {
    if (KURSE[p.t] && !p.kFest) p.k = KURSE[p.t].k;     // Kurs aus dem letzten Lauf
    var x = 'data-i="' + i + '" data-f=';
    return '<div class="post" data-t="' + esc(p.t) + '"><div class="kopf"><b>' + esc(p.n) + ' <span class="hinweis">' + esc(p.t) + '</span></b><span id="rech-w' + i + '">' + eur(p.a * p.k) + '</span><button class="weg" data-i="' + i + '" aria-label="' + esc(p.n) + ' entfernen">×</button></div><div class="f3">' +
      feld('Anzahl', x + '"a"', pr(p.a), 'St.') + feld('Kurs', x + '"k"', pr(p.k, 2), '€') + feld('Rendite', x + '"r"', pr(p.r), '%') + feld('Teilfreist.', x + '"tf"', pr(p.tf), '%') + feld('Kaufwert', x + '"e" placeholder="wie heute"', p.e === '' || p.e == null ? '' : pr(p.e), '€') + '</div></div>';
  }).join('') || '<p class="hinweis" style="margin:0 0 6px">Noch keine. Im Screener oder Ranking auf „+“ tippen oder hier suchen.</p>';
  alle('#rech-pos input').forEach(function (inp) {
    inp.oninput = function () {
      var p = Z.pos[+inp.dataset.i], f = inp.dataset.f;
      if (f === 'e') p.e = inp.value.trim() === '' ? '' : zahl(inp.value);
      else if (f === 'k') { p.k = zahl(inp.value); p.kFest = true; } else p[f] = f === 'a' ? zahl(inp.value) : dez(inp.value);
      el('w' + inp.dataset.i).textContent = eur(p.a * p.k); rechnen();
    };
  });
  alle('#rech-pos .weg').forEach(function (b) { b.onclick = function () { Z.pos.splice(+b.dataset.i, 1); positionen(); rechnen(); }; });
}
function einmal() {
  el('einm').innerHTML = Z.einmal.map(function (e, i) {
    var x = 'data-i="' + i + '" data-f=';
    return '<div style="display:grid;grid-template-columns:62px 1fr 84px 30px;gap:8px;align-items:end;margin-top:8px">' + feld('Jahr', x + '"j"', pr(e.j), '') + feld('Betrag', x + '"b"', pr(e.b), '€') + feld('Rendite', x + '"r"', pr(e.r), '%') + '<button class="weg" data-i="' + i + '" aria-label="Einmalzahlung entfernen" style="padding-bottom:9px">×</button></div>';
  }).join('');
  alle('#rech-einm input').forEach(function (inp) { inp.oninput = function () { var e = Z.einmal[+inp.dataset.i], f = inp.dataset.f; e[f] = f === 'r' && inp.value.trim() === '' ? '' : f === 'b' ? zahl(inp.value) : dez(inp.value); rechnen(); }; });
  alle('#rech-einm .weg').forEach(function (b) { b.onclick = function () { Z.einmal.splice(+b.dataset.i, 1); einmal(); rechnen(); }; });
}
function szenarien() {
  el('sz').innerHTML = Z.szen.map(function (s, i) {
    return '<div class="sz" style="--f:' + FARBE[i % 6] + '"><div class="kopf"><i class="p"></i><input type="text" value="' + esc(s.n) + '" aria-label="Name des Szenarios"><span class="wert hinweis"></span>' + (Z.szen.length > 1 ? '<button class="weg" aria-label="Szenario entfernen">×</button>' : '') + '</div><input type="range" min="-8" max="8" step="0.5" value="' + s.d + '" aria-label="Abweichung in Prozentpunkten"></div>';
  }).join('');
  alle('.sz').forEach(function (b, i) {
    b.onclick = function () { if (Z.aktiv !== i) { Z.aktiv = i; rechnen(); } };
    b.querySelector('input[type=text]').oninput = function () { Z.szen[i].n = this.value; rechnen(); };
    b.querySelector('input[type=range]').oninput = function () { Z.szen[i].d = +this.value; Z.aktiv = i; rechnen(); };
    var w = b.querySelector('.weg'); if (w) w.onclick = function (ev) { ev.stopPropagation(); Z.szen.splice(i, 1); if (Z.aktiv > i || Z.aktiv >= Z.szen.length) Z.aktiv--; Z.aktiv = Math.max(0, Z.aktiv); szenarien(); rechnen(); };
  });
}
window.rechnerHinzu = function (ticker) {
  var k = KURSE[ticker];
  if (!k) { alert('Für ' + ticker + ' ist kein Kurs vorhanden.'); return; }
  if (!Z.pos.some(function (p) { return p.t === ticker; })) Z.pos.push({ t: ticker, n: k.n, k: k.k, a: 0, r: 6, tf: k.t === 'ETF' ? 30 : 0, e: '' });
  Z.tab = 'sparen'; positionen(); rechnen();
  if (window.radarTab) radarTab('rechner');
  var inp = document.querySelector('#rech-pos .post[data-t="' + CSS.escape(ticker) + '"] input'); if (inp) { inp.focus(); inp.select(); }
};
el('liste').innerHTML = Object.keys(KURSE).map(function (t) { return '<option value="' + esc(KURSE[t].n + ' (' + t + ')') + '">'; }).join('');
el('dazu').onclick = function () {
  if (!el('suche').value.trim()) return;
  var f = radarFinden(el('suche').value, KURSE);
  if (f.length === 1) { rechnerHinzu(f[0]); el('suche').value = ''; } else alert(radarNichtGefunden(el('suche').value, f, KURSE));
};
el('frei').onclick = function () {
  var n = prompt('Name der Position (z. B. Immobilienfonds, Festgeld):'); if (!n) return;
  Z.pos.push({ t: '', n: n, k: 1, a: 0, r: 4, tf: 0, e: '', kFest: true }); positionen(); rechnen();
};
el('einmal').onclick = function () { Z.einmal.push({ j: Math.min(Math.max(1, jahre()), Z.einmal.length + 1), b: 5000, r: '' }); einmal(); rechnen(); };
el('szneu').onclick = function () { Z.szen.push({ n: 'Szenario ' + (Z.szen.length + 1), d: 1 }); Z.aktiv = Z.szen.length - 1; szenarien(); rechnen(); };
alle('.seg button').forEach(function (b) { b.onclick = function () { var k = b.parentNode.dataset.z; Z[k] = k === 'pausch' ? +b.dataset.v : b.dataset.v; rechnen(); }; });
function felder() {
  alle('[data-e]').forEach(function (i) { i.value = pr(Z[i.dataset.e]); i.oninput = function () { Z[i.dataset.e] = zahl(i.value); rechnen(); }; });
  alle('[data-d]').forEach(function (i) { i.value = pr(Z[i.dataset.d]); i.oninput = function () { Z[i.dataset.d] = dez(i.value); rechnen(); }; });
  alle('[data-c]').forEach(function (i) { i.checked = !!Z[i.dataset.c]; i.onchange = function () { Z[i.dataset.c] = i.checked; rechnen(); }; });
  positionen(); einmal(); szenarien();
}
el('export').onclick = function () { el('transfer').hidden = !el('transfer').hidden; el('text').value = JSON.stringify(Z); };
el('import').onclick = function () {
  var n; try { n = heben(JSON.parse(el('text').value)); } catch (e) {} if (!n) { alert('Text nicht lesbar.'); return; }
  Z = n; felder(); rechnen(); el('transfer').hidden = true;
};
el('reset').onclick = function () { if (!confirm('Alle Eingaben und Positionen im Rechner zurücksetzen?')) return; Z = kopie(STANDARD); felder(); rechnen(); };
felder();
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
#radar-tabs .unter button.an{background:#e3f0f0;border-color:#1d6f78;color:#1d6f78;font-weight:bold}
@media(max-width:600px){#radar-tabs .gruppen button{font-size:14px;padding:8px 10px}#radar-tabs .unter button{font-size:13px;padding:5px 9px}}
</style>
<div id="radar-tabs"><div class="gruppen">
<button data-g="start">Start</button><button data-g="finden">Finden</button><button data-g="pruefen">Prüfen</button><button data-g="geld">Mein Geld</button>
<span style="margin-left:auto;align-self:center;font-size:13px">Analyse öffnen mit <select id="radar-link"></select></span></div>
<div class="unter" data-g="finden"><button data-tab="aktien">Aktien-Screener</button><button data-tab="etf">ETF-Screener</button><button data-tab="ranking">Ranking</button><button data-tab="topflop">Top &amp; Flop</button></div>
<div class="unter" data-g="pruefen"><button data-tab="charts">Charts</button><button data-tab="analyse">Chartanalyse</button><button data-tab="bewertung">Bewertung</button></div>
<div class="unter" data-g="geld"><button data-tab="meindepot">Mein Depot</button><button data-tab="depots">Musterdepots</button><button data-tab="rechner">Rechner</button><button data-tab="finanzrechner">Finanzrechner</button></div></div>
<script>
var RADAR_GRUPPEN = { start: ['start'], finden: ['aktien', 'etf', 'ranking', 'topflop'], pruefen: ['charts', 'analyse', 'bewertung'], geld: ['meindepot', 'depots', 'rechner', 'finanzrechner'] }, RADAR_ZULETZT = {};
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
  if (name === 'bewertung' && window.bewertungZeigen) window.bewertungZeigen();
};
document.querySelectorAll('#radar-tabs .unter button').forEach(function (b) { b.onclick = function () { radarTab(b.dataset.tab); }; });
document.querySelectorAll('#radar-tabs .gruppen button').forEach(function (b) { b.onclick = function () { radarTab(RADAR_ZULETZT[b.dataset.g] || RADAR_GRUPPEN[b.dataset.g][0]); }; });
(function () {
  var s = document.getElementById('radar-link'), h = '';
  Object.keys(RADAR_PLATTFORMEN).forEach(function (k) { h += '<option value="' + k + '">' + RADAR_PLATTFORMEN[k][0] + '</option>'; });
  s.innerHTML = h; s.value = radarPlattform();
  s.onchange = function () {
    try { localStorage.setItem('radar_link', s.value); } catch (e) {}
    ['screenerNeu', 'etfNeu', 'topflopNeu', 'rankingNeu', 'depotsZeigen'].forEach(function (f) { if (window[f]) window[f](); });
  };
})();
window.addEventListener('DOMContentLoaded', function () {
  var h = location.hash.replace('#', '');
  var namen = ['start', 'aktien', 'etf', 'ranking', 'topflop', 'rechner', 'finanzrechner', 'meindepot', 'depots', 'charts', 'analyse', 'bewertung'];
  var alt = { 'screener': 'aktien', 'etf-screener': 'etf' };
  h = alt[h] || h;
  radarTab(namen.indexOf(h) >= 0 ? h : 'start');
  window.addEventListener('hashchange', function () { var x = location.hash.replace('#', ''); if (namen.indexOf(x) >= 0) radarTab(x); });
});
</script>
"""
