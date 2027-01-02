# -*- coding: utf-8 -*-
"""
Aktien-Radar: Relative Stärke nach Levy (RSL) und 4-Wochen-Momentum.

  RSL      = aktueller Schlusskurs / Durchschnitt der letzten 130 Schlusskurse
  Momentum = aktueller Schlusskurs / Schlusskurs vor 20 Handelstagen

Liest tickers.csv (ticker,name,region,immer); immer=ja umgeht den Liquiditätsfilter, lädt Kurse von Yahoo Finance und
schreibt aktien_radar.html (Screener + Charts) und aktien_radar.csv (Rangliste).
Screener-Parameter: screener_parameter.json; Fundamentaldaten: screener.py.
"""
import json
import re
import sys
import time
import urllib.request
from html.parser import HTMLParser
from datetime import datetime
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import yfinance as yf

import etf_screener
import depots
import eigene
import finanzrechner
import achsen
import rechner
import topflop
import bewertung
import chartanalyse
import claude_frage
import design
import mein_depot
import ranking
import screener
import startseite

# ---------------- Einstellungen ----------------
RSL_TAGE = 130            # Fenster für den Levy-Durchschnitt
MOMENTUM_TAGE = 20        # 4 Wochen = 20 Handelstage
MIN_UMSATZ_MIO_EUR = 10   # Liquiditätsfilter für die Charts: mittlerer Tagesumsatz in Mio. EUR (0 = aus);
                          # im Screener per Häkchen "nur liquide" umschaltbar
INDIZES_LADEN = ["S&P 500", "Nasdaq-100", "DAX", "MDAX", "SDAX", "SMI", "FTSE 100",
                 "CAC 40", "AEX", "IBEX 35", "FTSE MIB", "OMX Stockholm 30",
                 "OMX Kopenhagen 25", "BEL 20"]   # komplett von Wikipedia ergänzen ([] = nur tickers.csv)
FUNDAMENTALDATEN = True   # KGV, KBV, Margen usw. für den Screener laden (erster Lauf dauert länger)
KEINE_AKTIEN = {"ETFs", "Rohstoffe", "Währungen", "Krypto"}  # eigene Charts, nicht im Welt-Chart, kein Liquiditätsfilter
SPUR_WOCHEN = 8           # Favoriten zeigen ihren Weg der letzten N Wochen
ETF_NAMEN_PRUEFEN = True  # zeigt nach dem Lauf, wie Yahoo die ETFs nennt (zur Kontrolle der Kürzel)
BREITE, HOEHE = 1150, 780 # Chartgröße in Pixeln
MAX_ALTER_TAGE = 7        # Aktien ohne Kurs in den letzten N Tagen überspringen
# -----------------------------------------------

if hasattr(time, "tzset"):   # GitHub rechnet in Weltzeit: Uhrzeiten in deutscher Zeit anzeigen
    os.environ["TZ"] = "Europe/Berlin"
    time.tzset()
ORDNER = Path(__file__).resolve().parent

# Börsenkürzel -> Handelswährung (für die Umrechnung des Umsatzes in EUR)
WAEHRUNG = {
    "DE": "EUR", "F": "EUR", "PA": "EUR", "AS": "EUR", "BR": "EUR", "MI": "EUR",
    "MC": "EUR", "HE": "EUR", "VI": "EUR", "LS": "EUR", "IR": "EUR",
    "SW": "CHF", "L": "GBp", "CO": "DKK", "ST": "SEK", "OL": "NOK",
    "T": "JPY", "HK": "HKD", "KS": "KRW", "KQ": "KRW", "TW": "TWD",
    "NS": "INR", "BO": "INR", "AX": "AUD", "TO": "CAD", "SI": "SGD",
    "SA": "BRL", "MX": "MXN", "JO": "ZAc", "SS": "CNY", "SZ": "CNY",
}

# Seite für eine Aktie ({t} = Yahoo-Kürzel)
AKTIEN_URL = "https://de.finance.yahoo.com/quote/{t}/"
LINK_JS = r"""
<script>
var RADAR_PLATTFORMEN = {
  yahoo: ['Yahoo Finance', function (t) { return 'https://de.finance.yahoo.com/quote/' + encodeURIComponent(t) + '/'; }],
  onvista: ['onvista', function (t, q) { return 'https://www.onvista.de/suche/?searchValue=' + encodeURIComponent(q); }],
  finanzen: ['finanzen.net', function (t, q) { return 'https://www.finanzen.net/suchergebnis.asp?_search=' + encodeURIComponent(q); }],
  wallstreet: ['wallstreet-online', function (t, q) { return 'https://www.wallstreet-online.de/suche/?q=' + encodeURIComponent(q); }],
  justetf: ['justETF', function (t, q, isin, etf) {
    if (!isin) return 'https://de.finance.yahoo.com/quote/' + encodeURIComponent(t) + '/';
    return etf ? 'https://www.justetf.com/de/etf-profile.html?isin=' + isin : 'https://www.justetf.com/de/stock-profiles/' + isin; }]
};
function radarPlattform() { try { return localStorage.getItem('radar_link') || 'yahoo'; } catch (e) { return 'yahoo'; } }
function radarLink(t) {
  var p = RADAR_PLATTFORMEN[radarPlattform()] || RADAR_PLATTFORMEN.yahoo;
  var isin = (window.RADAR_ISIN || {})[t], k = (window.RADAR_KURSE || {})[t];
  var name = (window.RADAR_NAMEN || {})[t] || (k && k.n) || t;
  return p[1](t, isin || name, isin, k && k.t === 'ETF');
}
function radarIsinPasst(q, t) {   // ab 6 Zeichen mit Ziffer: ISIN, Teil davon oder WKN
  q = String(q || '').replace(/\s/g, '').toUpperCase();
  return /^[A-Z0-9]{6,12}$/.test(q) && /\d/.test(q) && ((window.RADAR_WKN || {})[t] === q || ((window.RADAR_ISIN || {})[t] || '').indexOf(q) >= 0);
}
function radarFinden(s, werte) {   // Name (Kürzel), Kürzel mit/ohne Endung, ISIN, WKN oder Name -> Liste passender Kürzel
  s = String(s || '').trim(); if (!s) return [];
  var m = /\(([^()]+)\)\s*$/.exec(s); if (m && werte[m[1]]) return [m[1]];
  var g = s.toUpperCase(), alle = Object.keys(werte); if (werte[g]) return [g];
  var f = alle.filter(function (t) { return radarIsinPasst(s, t); }); if (f.length) return f;
  f = alle.filter(function (t) { return t.split('.')[0] === g; }); if (f.length) return f;
  return alle.filter(function (t) { var w = werte[t]; return String(w && w.n || w).toLowerCase().indexOf(s.toLowerCase()) >= 0; });
}
function radarNichtGefunden(s, treffer, werte) {
  if (treffer.length > 1) return 'Mehrere Treffer. Bitte genauer eingeben, zum Beispiel das Kürzel:\n\n' + treffer.slice(0, 8).map(function (t) { return t + '  ' + (werte[t].n || werte[t]); }).join('\n') + (treffer.length > 8 ? '\n…' : '');
  return /^[A-Za-z]{2}[A-Za-z0-9]{9}\d$/.test(String(s).replace(/\s/g, '')) ? 'Diese ISIN ist im Radar nicht hinterlegt. Bitte nach dem Namen suchen. Fehlt der Wert ganz, kannst du ihn im Screener unter „Wert hinzufügen“ aufnehmen.' : 'Nicht gefunden. Bitte Name, Kürzel, ISIN oder WKN prüfen.';
}
</script>
"""
KLICK_JS = "radarInit(document.getElementById('{plot_id}'));"

# Favoriten: werden im Browser gespeichert (pro Gerät) und mit Spur der letzten Wochen gezeichnet
SEITEN_JS = r"""
<style>
.radar-zoom{margin:6px 0 2px;font-size:14px;position:sticky;top:var(--kopf2,0px);z-index:18;background:#fff;padding:4px 0}.radar-zoom.schwebt{position:fixed;top:0;left:0;margin:0;padding:6px 8px;transform-origin:0 0;box-shadow:0 2px 8px rgba(0,0,0,.25);border-radius:0 0 10px 0;z-index:40}.radar-platz{display:none}.radar-platz.an{display:block}.radar-zoom button{font-size:18px;min-width:44px;height:38px;margin-right:6px;border:1px solid #bbb;border-radius:8px;background:#f7f7f7;cursor:pointer}.radar-zoom button[data-z=null]{font-size:14px}.radar-zoom span{display:none;color:#666;margin-left:6px}.radar-zoom.an span{display:inline}
.radar-zoom select{font-size:15px;height:38px;max-width:100%;padding:0 8px;border:1px solid #bbb;border-radius:8px;background:#fff;margin-right:8px}
.radar-info{font-size:14px;color:#52657a;margin:4px 0 8px;max-width:1150px}
#radar-vergleich{overflow-x:auto}#radar-vergleich table{border-collapse:collapse;font-size:14px;background:#fff;margin:4px 0 14px}
#radar-vergleich :is(th,td){text-align:left;padding:7px 12px;border-bottom:1px solid #e3e9ee;white-space:nowrap}
#radar-vergleich th[data-p]{cursor:pointer;color:#1d6f78}#radar-vergleich .an{background:#e3f0f0}
#radar-vergleich i{display:inline-block;width:10px;height:10px;border-radius:5px;margin-right:6px}
#radar-tabs{position:sticky;top:var(--kopf1,0px);z-index:19;background:#fff}
#radar-favs{position:sticky;top:0;z-index:20;background:#fff;border-bottom:1px solid #ddd;padding:8px 4px;font-size:14px}
#radar-favs .chip{display:inline-block;background:#fff6d6;border:1px solid #e0c060;border-radius:14px;padding:3px 6px 3px 10px;margin:2px}
#radar-favs .chip button{border:0;background:none;font-size:15px;cursor:pointer;color:#933;padding:0 4px}
#radar-suche{font-size:14px;padding:4px 6px;width:230px;max-width:60vw}
#radar-favs .modus{margin-bottom:6px}
#radar-favs label{margin-right:12px;white-space:nowrap;cursor:pointer}
</style>
<div id="radar-favs"></div>
<script>
var RADAR_PLOTS = [], RADAR_MEM = [], RADAR_KEY = 'radar_favoriten';
function radarFavs() {
  try { var v = JSON.parse(localStorage.getItem(RADAR_KEY) || 'null'); if (Array.isArray(v)) return v; } catch (e) {}
  return RADAR_MEM;
}
function radarSetzen(f) {
  RADAR_MEM = f;
  try { localStorage.setItem(RADAR_KEY, JSON.stringify(f)); } catch (e) {}
  RADAR_PLOTS.forEach(radarZeichnen); radarLeiste(); radarVergleich();
  if (window.screenerNeu) window.screenerNeu();
}
function radarUmschalten(t) {
  var f = radarFavs().slice(), i = f.indexOf(t);
  if (i >= 0) f.splice(i, 1); else f.push(t);
  radarSetzen(f);
}
function radarText(s) { var d = document.createElement('span'); d.textContent = s; return d.innerHTML; }
function radarLeiste() {
  var f = radarFavs(), m = radarModus();
  var h = '<div class="modus"><b>Klick auf einen Punkt:</b> ' +
          '<label><input type="radio" name="radar-modus"' + (m === 'yahoo' ? ' checked' : '') + ' onchange="radarModusSetzen(\'yahoo\')"> Analyse-Seite &ouml;ffnen</label> ' +
          '<label><input type="radio" name="radar-modus"' + (m === 'favorit' ? ' checked' : '') + ' onchange="radarModusSetzen(\'favorit\')"> Favorit setzen / entfernen</label></div>' +
          '<b>Favoriten:</b> ';
  f.forEach(function (t) {
    h += '<span class="chip">' + radarText(RADAR_NAMEN[t] || t) +
         '<button title="entfernen" onclick="radarUmschalten(\'' + t.replace(/'/g, '') + '\')">&#10005;</button></span>';
  });
  if (!f.length) h += '<span style="color:#777">noch keine &ndash; oben auf &bdquo;Favorit setzen&ldquo; stellen und Punkte anklicken, oder hier suchen</span> ';
  h += ' <input id="radar-suche" list="radar-liste" placeholder="Name, K&uuml;rzel, ISIN oder WKN">';
  if (f.length) h += ' <button onclick="radarSetzen([])">alle entfernen</button>';
  document.getElementById('radar-favs').innerHTML = h;
  document.getElementById('radar-suche').onchange = function () {
    var f = radarFinden(this.value, RADAR_NAMEN), t = f.length === 1 ? f[0] : null;
    if (this.value.trim() && !t) {
      var s = this.value, m = radarNichtGefunden(s, f, RADAR_NAMEN);
      if (f.length > 1 || !window.claudeFrageOeffnen) alert(m); else if (confirm(m + '\n\nStattdessen Claude dazu fragen?')) { this.value = ''; claudeFrageOeffnen(s); }
      return;
    }
    if (RADAR_NAMEN[t] && radarFavs().indexOf(t) < 0) radarUmschalten(t);
    this.value = '';
  };
}
function radarModus() {
  try { if (localStorage.getItem('radar_modus') === 'favorit') return 'favorit'; } catch (e) {}
  return window._radarModus || 'yahoo';
}
function radarModusSetzen(m) {
  window._radarModus = m;
  try { localStorage.setItem('radar_modus', m); } catch (e) {}
  radarLeiste();
}
function radarKlick(t) {
  if (radarModus() === 'favorit') radarUmschalten(t);
  else window.open(radarLink(t), '_blank');
}
// Umschaltbare Achsen. i = Stelle in RADAR_HIST, q = Namen der Quadranten: rechts oben, links oben, rechts unten, links unten
var RADAR_FARBEN = { gut: '#1a9850', blau: '#4575b4', gelb: '#f39c12', rot: '#d73027' };
var RADAR_PAARE = [
  { id: 'klassik', name: 'Klassik: RSL / Momentum', im: 'im Aufwärtstrend',
    x: { i: 0, t: 'RSL (130 Tage)', k: 'RSL', g: 1 }, y: { i: 1, t: 'Momentum (20 Tage)', k: 'Momentum', g: 1 },
    q: [['Aufwärtstrend', 'gut'], ['Erholung', 'blau'], ['Rücksetzer', 'gelb'], ['Abwärtstrend', 'rot']],
    info: 'Vergleicht jeden Wert mit seinem eigenen Durchschnitt.' },
  { id: 'welt', name: 'Gegen den Weltmarkt', im: 'führend',
    x: { i: 6, t: 'Stärke gegen Welt-ETF (130 Tage, in EUR)', k: 'Stärke', g: 1 }, y: { i: 7, t: 'Momentum gegen Welt-ETF (20 Tage, in EUR)', k: 'Momentum', g: 1 },
    q: [['Führend', 'gut'], ['Aufholend', 'blau'], ['Nachlassend', 'gelb'], ['Zurückbleibend', 'rot']],
    info: 'Über 1 heißt: besser gelaufen als der Welt-ETF. Steigt der ganze Markt, reicht Mitlaufen hier nicht.' },
  { id: 'lang', name: 'Langer / kurzer Trend', im: 'lang und kurz im Plus',
    x: { i: 3, t: 'Rendite 12 Monate ohne letzten Monat (%)', k: '12M ohne letzten Monat', g: 0, p: 1 }, y: { i: 1, t: 'Momentum (20 Tage)', k: 'Momentum', g: 1 },
    q: [['Beide Trends aufwärts', 'gut'], ['Wende nach oben', 'blau'], ['Pause im Aufwärtstrend', 'gelb'], ['Beide Trends abwärts', 'rot']],
    info: 'Trennt den langen Trend vom letzten Monat: Pause im Aufwärtstrend oder nur kurzes Aufflackern?' },
  { id: 'risiko', name: 'Rendite / Schwankung', im: 'ruhig im Plus',
    x: { i: 4, t: 'Schwankung 6 Monate (% pro Jahr)', k: 'Schwankung', g: null, p: 1 }, y: { i: 5, t: 'Rendite 6 Monate (%)', k: 'Rendite 6M', g: 0, p: 1 },
    q: [['Unruhig im Plus', 'gelb'], ['Ruhig im Plus', 'gut'], ['Unruhig im Minus', 'rot'], ['Ruhig im Minus', 'blau']],
    info: 'Hier ist links oben am besten. Die senkrechte Linie ist die mittlere Schwankung aller Aktien im Welt-Chart.' }
];
var RADAR_PAAR = 0;
try { RADAR_PAARE.forEach(function (p, i) { if (p.id === localStorage.getItem('radar_paar')) RADAR_PAAR = i; }); } catch (e) {}
function radarGrenze(a) {
  if (a.g === null) {                              // Mitte aller Aktien im ersten Chart, gilt für alle Charts
    var gd = RADAR_PLOTS[0], v = gd ? Object.keys(gd._punkte0).map(function (t) { return radarWert(t, a); }).filter(function (w) { return w != null; }).sort(function (p, q) { return p - q; }) : [];
    if (v.length) a.g = v[Math.floor(v.length / 2)]; else return 30;
  }
  return a.g;
}
function radarWert(t, a) { var h = RADAR_HIST[t] || [], z = h[h.length - 1]; return z && z[a.i] != null ? z[a.i] : null; }
function radarQuadrant(p, x, y) { return (y >= radarGrenze(p.y) ? 0 : 2) + (x >= radarGrenze(p.x) ? 0 : 1); }
function radarHover(p) {
  function f(a, n) { return '<br>' + a.k + ' %{' + n + (a.p ? ':.1f} %' : ':.3f}'); }
  return f(p.x, 'x') + f(p.y, 'y');
}
function radarPaarSetzen(n) {
  RADAR_PAAR = n;
  try { localStorage.setItem('radar_paar', RADAR_PAARE[n].id); } catch (e) {}
  document.querySelectorAll('.radar-achsen').forEach(function (s) { s.value = n; });
  radarVergleich();
  var mitte = window.innerHeight / 2;              // sichtbaren Chart zuerst umstellen, die übrigen danach
  var reihe = RADAR_PLOTS.map(function (gd) { var r = gd.getBoundingClientRect(); return [Math.max(r.top - mitte, mitte - r.bottom, 0), gd]; })
    .sort(function (a, b) { return a[0] - b[0]; });
  (function weiter() {
    var r = reihe.shift(); if (!r || RADAR_PAAR !== n) return;
    radarPaarAnwenden(r[1]); setTimeout(weiter, 0);
  })();
}
function radarPaarAnwenden(gd) {
  var n = RADAR_PAAR, p = RADAR_PAARE[n], o = gd._orig, idx = [0, 1, 2, 3], fehlt = [], aussen = [];
  var d = { x: [], y: [], customdata: [], name: [], text: [], textposition: [], hovertemplate: [], mode: n ? 'markers' : 'markers+text', 'marker.color': [] };
  gd._beschriftet = !!n; gd._ruhe = !!n;
  if (!n) {
    o.tr.forEach(function (t) { ['x', 'y', 'customdata', 'name', 'text', 'textposition', 'hovertemplate'].forEach(function (k) { d[k].push(t[k]); }); d['marker.color'].push(t.farbe); });
    gd._punkte = gd._punkte0; gd._x0 = o.x0.slice(); gd._y0 = o.y0.slice();
  } else {
    var g = [[], [], [], []], xs = [], ys = [];
    gd._punkte = {};
    Object.keys(gd._punkte0).forEach(function (t) {
      var x = radarWert(t, p.x), y = radarWert(t, p.y), q = gd._punkte0[t];
      if (x == null || y == null) { fehlt.push(q.name); return; }
      gd._punkte[t] = { x: x, y: y, name: q.name, kurs: q.kurs }; xs.push(x); ys.push(y);
      g[radarQuadrant(p, x, y)].push([x, y, q.cd]);
    });
    g.forEach(function (l, i) {
      d.x.push(l.map(function (e) { return e[0]; })); d.y.push(l.map(function (e) { return e[1]; })); d.customdata.push(l.map(function (e) { return e[2]; }));
      d.name.push(p.q[i][0] + ' (' + l.length + ')'); d.text.push([]); d.textposition.push('middle right'); d['marker.color'].push(RADAR_FARBEN[p.q[i][1]]);
      d.hovertemplate.push('<b>%{customdata[0]}</b> (%{customdata[1]})<br>%{customdata[2]}<br>Kurs %{customdata[4]}' + radarHover(p) + '<br>Umsatz %{customdata[3]}<extra></extra>');
    });
    var bereich = function (v, a, oben) {          // große Charts: einzelne Ausreißer sollen nicht alle anderen zusammendrücken
      v = v.slice().sort(function (a, b) { return a - b; });
      var s = v.length > 100 ? Math.ceil(v.length * 0.005) : 0, lo = v[s], hi = v[v.length - 1 - s], gr = radarGrenze(a);
      if (!v.length) { lo = hi = gr; }
      lo = Math.min(lo, gr); hi = Math.max(hi, gr); var w = (hi - lo) || 0.1;
      return [lo - 0.06 * w, hi + oben * w];
    };
    gd._x0 = bereich(xs, p.x, 0.12); gd._y0 = bereich(ys, p.y, 0.06);
    Object.keys(gd._punkte).forEach(function (t) { var q = gd._punkte[t];
      if (radarFavs().indexOf(t) < 0 && (q.x < gd._x0[0] || q.x > gd._x0[1] || q.y < gd._y0[0] || q.y > gd._y0[1])) aussen.push(q.name); });
  }
  var gut = p.q.map(function (q) { return q[1]; }).indexOf('gut'), alle = 0;
  if (n) d.x.forEach(function (l) { alle += l.length; });
  var weg = []; for (var i = gd._basis; i < gd.data.length; i++) weg.push(i);
  if (weg.length) Plotly.deleteTraces(gd, weg);
  Plotly.restyle(gd, d, idx);
  Plotly.relayout(gd, { 'xaxis.title.text': p.x.t, 'yaxis.title.text': p.y.t,
    'shapes[0].x0': radarGrenze(p.x), 'shapes[0].x1': radarGrenze(p.x), 'shapes[1].y0': radarGrenze(p.y), 'shapes[1].y1': radarGrenze(p.y),
    'title.text': n ? o.titel.slice(0, o.titel.lastIndexOf(': ') + 2) + d.x[gut].length + ' von ' + alle + ' ' + p.im + '</b>' : o.titel });
  radarZeichnen(gd);
  function liste(l) { return l.slice(0, 8).map(radarText).join(', ') + (l.length > 8 ? ' und ' + (l.length - 8) + ' weitere' : ''); }
  gd._info.innerHTML = radarText(p.info) + (aussen.length ? '<br>Ausreißer außerhalb des Bildes: ' + liste(aussen) + '.' : '') +
    (fehlt.length ? '<br>Ohne passende Daten für diese Achsen: ' + liste(fehlt) + '.' : '');
}
// Übersicht: in welchem Quadranten steht jeder Favorit bei jedem Achsenpaar?
function radarVergleich() {
  var el = document.getElementById('radar-vergleich'), f = radarFavs().filter(function (t) { return RADAR_NAMEN[t]; });
  if (!el) return;
  if (!f.length || !RADAR_PLOTS.length) { el.innerHTML = ''; return; }
  var h = '<table><tr><th>Favorit</th>' + RADAR_PAARE.map(function (p, i) { return '<th data-p="' + i + '"' + (i === RADAR_PAAR ? ' class="an"' : '') + '>' + p.name + '</th>'; }).join('') + '</tr>';
  f.forEach(function (t) {
    h += '<tr><td><b>' + radarText(RADAR_NAMEN[t]) + '</b></td>' + RADAR_PAARE.map(function (p, i) {
      var x = radarWert(t, p.x), y = radarWert(t, p.y);
      if (!i && x == null) RADAR_PLOTS.forEach(function (gd) { var q = gd._punkte0[t]; if (q) { x = q.x; y = q.y; } });   // junge Werte
      var q = x == null || y == null ? null : p.q[radarQuadrant(p, x, y)];
      return '<td' + (i === RADAR_PAAR ? ' class="an"' : '') + '>' + (q ? '<i style="background:' + RADAR_FARBEN[q[1]] + '"></i>' + q[0] : '–') + '</td>';
    }).join('') + '</tr>';
  });
  el.innerHTML = h + '</table>';
  el.querySelectorAll('th[data-p]').forEach(function (th) { th.onclick = function () { radarPaarSetzen(+th.dataset.p); }; });
}
function radarInit(gd) {
  gd._basis = gd.data.length; gd._punkte = {};
  gd._x0 = gd.layout.xaxis.range.slice(); gd._y0 = gd.layout.yaxis.range.slice();
  gd.data.forEach(function (tr, k) {
    var voll = (gd._fullData && gd._fullData[k]) || tr;      // dort sind die Zahlen entpackt
    (tr.customdata || []).forEach(function (c, i) {
      var h = RADAR_HIST[c[1]] || [], letzter = h[h.length - 1] || [null, null];
      var x = Number(voll.x[i]), y = Number(voll.y[i]);
      gd._punkte[c[1]] = { x: isFinite(x) ? x : letzter[0], y: isFinite(y) ? y : letzter[1], name: c[0], kurs: c[4] || '–', cd: c };
    });
  });
  gd._punkte0 = gd._punkte;
  gd._orig = { x0: gd._x0, y0: gd._y0, titel: gd.layout.title.text, tr: gd.data.map(function (tr, k) {
    var voll = (gd._fullData && gd._fullData[k]) || tr;
    return { x: Array.from(voll.x || []), y: Array.from(voll.y || []), customdata: tr.customdata, name: tr.name, text: tr.text, textposition: tr.textposition, hovertemplate: tr.hovertemplate, farbe: tr.marker.color };
  }) };
  gd.on('plotly_click', function (d) { if (Date.now() - (gd._pinchZeit || 0) < 700) return; var c = d.points[0].customdata; if (c) radarKlick(c[1]); });
  var leiste = document.createElement('div'); leiste.className = 'radar-zoom';
  leiste.innerHTML = '<select class="radar-achsen" aria-label="Achsen wählen" title="Achsen für alle Charts">' +
    RADAR_PAARE.map(function (p, i) { return '<option value="' + i + '"' + (i === RADAR_PAAR ? ' selected' : '') + '>' + p.name + '</option>'; }).join('') + '</select><button type="button" data-z="rein" title="10 % hineinzoomen">+</button>' +
    '<button type="button" data-z="raus" title="10 % herauszoomen">&minus;</button>' +
    '<button type="button" data-z="null">Ganzes Bild</button>' +
    '<span>Gezoomt: mit einem Finger oder der Maus verschieben · zwei Finger zoomen</span>';
  leiste.onclick = function (e) { var z = e.target.getAttribute('data-z'); if (z) radarZoom(gd, z); };
  gd.parentNode.insertBefore(leiste, gd);
  var platz = document.createElement('div'); platz.className = 'radar-platz'; gd.parentNode.insertBefore(platz, gd);
  leiste.querySelector('select').onchange = function () { radarPaarSetzen(+this.value); };
  var info = document.createElement('div'); info.className = 'radar-info'; gd.parentNode.insertBefore(info, gd);
  gd._zoomLeiste = leiste; gd._zoomPlatz = platz; gd._info = info;
  gd.style.height = gd.layout.height + 'px'; gd.parentNode.style.height = 'auto';          // Plotly gibt dem Rahmen eine feste Höhe, Leiste und Hinweis brauchen Platz
  radarPinch(gd);
  radarTrackpad(gd);
  gd.on('plotly_relayout', function () {       // erst nach dem Neuzeichnen beschriften, sonst verwirft Plotly die Texte
    clearTimeout(gd._beschriftTimer); gd._beschriftTimer = setTimeout(function () { radarBeschriften(gd); }, 60);
  });
  RADAR_PLOTS.push(gd);
  if (RADAR_PAAR) radarPaarAnwenden(gd); else { radarZeichnen(gd); info.textContent = RADAR_PAARE[0].info; }
  if (RADAR_PLOTS.length === 1) radarVergleich();
}
// Zwei Finger im Chart: Chart zoomen statt der ganzen Seite (iPhone/iPad)
function radarPinch(gd) {
  var st = null, plan = null;
  gd.style.touchAction = 'pan-x pan-y';           // Seite darf mit einem Finger scrollen, aber nicht über dem Chart zoomen
  function mitte(t) { return [(t[0].clientX + t[1].clientX) / 2, (t[0].clientY + t[1].clientY) / 2]; }
  function abst(t) { return Math.hypot(t[0].clientX - t[1].clientX, t[0].clientY - t[1].clientY) || 1; }
  function daten(px, py) {                        // Bildschirmpunkt -> Werte im Chart (zu Beginn der Geste)
    var r = gd.getBoundingClientRect(), s = gd._fullLayout._size;
    return [st.xa0 + (px - r.left - s.l) / s.w * (st.xa1 - st.xa0), st.ya1 - (py - r.top - s.t) / s.h * (st.ya1 - st.ya0)];
  }
  gd.addEventListener('touchstart', function (e) {
    if (e.touches.length !== 2 || !gd._xb) return;
    var fl = gd._fullLayout;
    st = { xa0: fl.xaxis.range[0], xa1: fl.xaxis.range[1], ya0: fl.yaxis.range[0], ya1: fl.yaxis.range[1], d: abst(e.touches) };
    st.m = daten.apply(null, mitte(e.touches)); gd._pinchZeit = Date.now();
    e.preventDefault(); e.stopPropagation();
  }, { passive: false, capture: true });
  gd.addEventListener('touchmove', function (e) {
    if (!st || e.touches.length !== 2) return;
    e.preventDefault(); e.stopPropagation(); gd._pinchZeit = Date.now();
    var f = st.d / abst(e.touches), bx = gd._xb, by = gd._yb;
    var wx = (st.xa1 - st.xa0) * f, wy = (st.ya1 - st.ya0) * f;
    if (wx >= (bx[1] - bx[0]) * 0.999) { plan = 'null'; } else {
      wx = Math.max(wx, (bx[1] - bx[0]) * 0.03); wy = Math.max(wy, (by[1] - by[0]) * 0.03);
      var m = mitte(e.touches), r = gd.getBoundingClientRect(), s = gd._fullLayout._size;
      var ax = (m[0] - r.left - s.l) / s.w, ay = (m[1] - r.top - s.t) / s.h;   // Finger-Mitte bleibt auf demselben Wert
      var x0 = st.m[0] - ax * wx, y1 = st.m[1] + ay * wy;
      plan = { 'xaxis.range': [x0, x0 + wx], 'yaxis.range': [y1 - wy, y1], dragmode: 'pan' };
    }
    if (!gd._pinchRaf) gd._pinchRaf = requestAnimationFrame(function () {
      gd._pinchRaf = null; if (!plan) return;
      if (plan === 'null') radarZoom(gd, 'null'); else { Plotly.relayout(gd, plan); gd._zoomLeiste.classList.add('an'); }
      plan = null;
    });
  }, { passive: false, capture: true });
  function ende(e) { if (st && e.touches.length < 2) { st = null; gd._pinchZeit = Date.now(); } }
  gd.addEventListener('touchend', ende, { capture: true });
  gd.addEventListener('touchcancel', ende, { capture: true });
}
// Trackpad (Mac/PC): zwei Finger auseinanderziehen zoomt den Chart, der Wert unter dem Mauszeiger bleibt stehen
function radarTrackpad(gd) {
  var f = 1, ort = null, raf = null, alt = 1;
  function zoom(faktor, e) {
    if (!gd._xb) return;
    f *= faktor; ort = [e.clientX, e.clientY];
    if (raf) return;
    raf = requestAnimationFrame(function () {
      raf = null;
      var fl = gd._fullLayout, x = fl.xaxis.range, y = fl.yaxis.range, bx = gd._xb, by = gd._yb, s = fl._size, r = gd.getBoundingClientRect(), g = f;
      f = 1;
      var wx = (x[1] - x[0]) * g, wy = (y[1] - y[0]) * g;
      if (wx >= (bx[1] - bx[0]) * 0.999) { if (gd._zoomLeiste.classList.contains('an')) radarZoom(gd, 'null'); return; }
      wx = Math.max(wx, (bx[1] - bx[0]) * 0.03); wy = Math.max(wy, (by[1] - by[0]) * 0.03);
      var ax = Math.min(1, Math.max(0, (ort[0] - r.left - s.l) / s.w)), ay = Math.min(1, Math.max(0, (ort[1] - r.top - s.t) / s.h));
      var x0 = x[0] + ax * (x[1] - x[0] - wx), y1 = y[1] - ay * (y[1] - y[0] - wy);
      Plotly.relayout(gd, { 'xaxis.range': [x0, x0 + wx], 'yaxis.range': [y1 - wy, y1], dragmode: 'pan' });
      gd._zoomLeiste.classList.add('an');
    });
  }
  gd.addEventListener('wheel', function (e) {       // Chrome, Opera, Firefox melden die Geste als Mausrad mit Strg
    if (!e.ctrlKey) return;                         // normales Scrollen bleibt normales Scrollen
    e.preventDefault(); e.stopPropagation();
    zoom(Math.exp(Math.max(-50, Math.min(50, e.deltaMode ? e.deltaY * 16 : e.deltaY)) * 0.01), e);
  }, { passive: false, capture: true });
  if (navigator.maxTouchPoints > 0) return;         // iPhone/iPad: dafür ist radarPinch zuständig
  gd.addEventListener('gesturestart', function (e) { e.preventDefault(); alt = 1; }, { passive: false });   // Safari am Mac
  gd.addEventListener('gesturechange', function (e) { e.preventDefault(); zoom(alt / e.scale, e); alt = e.scale; }, { passive: false });
  gd.addEventListener('gestureend', function (e) { e.preventDefault(); }, { passive: false });
}
// Seite mit zwei Fingern vergrößert (iPhone): Zoom-Leiste des sichtbaren Charts oben am Bildschirm mitführen
function radarSchwebe() {
  var vv = window.visualViewport; if (!vv) return;
  var gross = vv.scale > 1.05, wahl = null, mitteY = vv.offsetTop + vv.height / 2;
  if (gross) RADAR_PLOTS.forEach(function (gd) {
    if (!gd.offsetParent) return;                   // Reiter nicht sichtbar
    var r = gd.getBoundingClientRect();
    if (r.top - 50 < mitteY && r.bottom > mitteY) wahl = gd;
  });
  RADAR_PLOTS.forEach(function (gd) {
    var l = gd._zoomLeiste, p = gd._zoomPlatz;
    if (gd === wahl) {
      if (!l.classList.contains('schwebt')) { p.style.height = l.offsetHeight + 8 + 'px'; p.classList.add('an'); l.classList.add('schwebt'); }
      l.style.transform = 'translate(' + vv.offsetLeft + 'px,' + vv.offsetTop + 'px) scale(' + (1 / vv.scale) + ')';
    } else if (l.classList.contains('schwebt')) { l.classList.remove('schwebt'); l.style.transform = ''; p.classList.remove('an'); }
  });
}
if (window.visualViewport) {
  var radarSchwebeRaf = null, radarSchwebePlan = function () { if (!radarSchwebeRaf) radarSchwebeRaf = requestAnimationFrame(function () { radarSchwebeRaf = null; radarSchwebe(); }); };
  visualViewport.addEventListener('resize', radarSchwebePlan); visualViewport.addEventListener('scroll', radarSchwebePlan);
  window.addEventListener('scroll', radarSchwebePlan, { passive: true });
}
function radarBeschriften(gd) {
  if (!gd._xb) return;
  var fl = gd._fullLayout, xa = fl.xaxis, ya = fl.yaxis, k, i;
  var alt = []; gd.data.forEach(function (tr, j) { if (tr.name === '_beschriftung') alt.push(j); });
  if (alt.length) Plotly.deleteTraces(gd, alt);
  var idx = []; for (k = 0; k < gd._basis; k++) idx.push(k);
  var gezoomt = (xa.range[1] - xa.range[0]) < (gd._xb[1] - gd._xb[0]) * 0.999 ||
                (ya.range[1] - ya.range[0]) < (gd._yb[1] - gd._yb[0]) * 0.999;
  if (!gezoomt && !gd._ruhe) {
    if (gd._beschriftet) { gd._beschriftet = false; Plotly.restyle(gd, { mode: 'markers+text' }, idx); }
    return;
  }
  var pw = fl._size.w, ph = fl._size.h, sicht = [];
  for (k = 0; k < gd._basis; k++) {
    var voll = (gd._fullData && gd._fullData[k]) || gd.data[k], cd = gd.data[k].customdata || [];
    for (i = 0; i < cd.length; i++) {
      var vx = Number(voll.x[i]), vy = Number(voll.y[i]), x = xa.l2p(vx), y = ya.l2p(vy);
      if (isFinite(x) && isFinite(y) && x >= 0 && x <= pw && y >= 0 && y <= ph) sicht.push({ x: x, y: y, vx: vx, vy: vy, n: String(cd[i][0]) });
    }
  }
  var mx = pw / 2, my = ph / 2;
  sicht.sort(function (a, b) { return Math.hypot((b.x - mx) / pw, (b.y - my) / ph) - Math.hypot((a.x - mx) / pw, (a.y - my) / ph); });
  var belegt = [], lx_ = [], ly_ = [], lt = [], lp = [];
  sicht.forEach(function (p) {
    var b = p.n.length * 6.4 + 6, h = 15;
    var kand = [['middle right', p.x + 7, p.y - h / 2], ['middle left', p.x - 7 - b, p.y - h / 2],
                ['top center', p.x - b / 2, p.y - 7 - h], ['bottom center', p.x - b / 2, p.y + 7]];
    for (var c = 0; c < kand.length; c++) {
      var lx = kand[c][1], ly = kand[c][2], frei = !(lx < 0 || ly < 0 || lx + b > pw || ly + h > ph);
      for (var j = 0; frei && j < sicht.length; j++) {
        var q = sicht[j]; if (q === p) continue;
        if (q.x > lx - 4 && q.x < lx + b + 4 && q.y > ly - 4 && q.y < ly + h + 4) frei = false;
      }
      for (j = 0; frei && j < belegt.length; j++) {
        var e = belegt[j]; if (lx < e[0] + e[2] && e[0] < lx + b && ly < e[1] + e[3] && e[1] < ly + h) frei = false;
      }
      if (frei) { belegt.push([lx, ly, b, h]); lx_.push(p.vx); ly_.push(p.vy); lt.push(p.n); lp.push(kand[c][0]); break; }
    }
  });
  if (!gd._beschriftet) { gd._beschriftet = true; Plotly.restyle(gd, { mode: 'markers' }, idx); }
  Plotly.addTraces(gd, { x: lx_, y: ly_, text: lt, textposition: lp, mode: 'markers+text', name: '_beschriftung',
    marker: { size: 8, opacity: 0 }, textfont: { size: 11 }, cliponaxis: false, hoverinfo: 'skip', showlegend: false });
}
function radarZoom(gd, wie) {
  var bx = gd._xb, by = gd._yb, xa = gd._fullLayout.xaxis.range, ya = gd._fullLayout.yaxis.range;
  if (wie === 'null') { Plotly.relayout(gd, { 'xaxis.range': bx.slice(), 'yaxis.range': by.slice(), dragmode: false }); gd._zoomLeiste.classList.remove('an'); return; }
  var f = wie === 'rein' ? 0.9 : 1 / 0.9;
  var cx = (xa[0] + xa[1]) / 2, cy = (ya[0] + ya[1]) / 2, hx = (xa[1] - xa[0]) / 2 * f, hy = (ya[1] - ya[0]) / 2 * f;
  if (2 * hx >= (bx[1] - bx[0]) * 0.999) { radarZoom(gd, 'null'); return; }   // weiter raus als das ganze Bild geht nicht
  Plotly.relayout(gd, { 'xaxis.range': [cx - hx, cx + hx], 'yaxis.range': [cy - hy, cy + hy], dragmode: 'pan' });
  gd._zoomLeiste.classList.add('an');
}
function radarZeichnen(gd) {
  var weg = []; for (var i = gd._basis; i < gd.data.length; i++) weg.push(i);
  if (weg.length) Plotly.deleteTraces(gd, weg);
  var neu = [], xr = gd._x0.slice(), yr = gd._y0.slice(), paar = RADAR_PAARE[RADAR_PAAR];
  var ax = RADAR_PAAR ? (xr[1] - xr[0]) / 60 : 0.01, ay = RADAR_PAAR ? (yr[1] - yr[0]) / 60 : 0.01;   // Rand um die Spur
  radarFavs().forEach(function (t) {
    var p = gd._punkte[t]; if (!p) return;
    var h = (RADAR_HIST[t] || []).map(function (q, i, l) { return { x: q[paar.x.i], y: q[paar.y.i], e: q[2], w: l.length - 1 - i }; })
      .filter(function (q) { return q.x != null && q.y != null; });
    if (!h.length) h = [{ x: p.x, y: p.y, w: 0 }];
    var xs = h.map(function (q) { return q.x; }), ys = h.map(function (q) { return q.y; });
    xs.forEach(function (v) { xr[0] = Math.min(xr[0], v - ax); xr[1] = Math.max(xr[1], v + 3 * ax); });
    ys.forEach(function (v) { yr[0] = Math.min(yr[0], v - ay); yr[1] = Math.max(yr[1], v + ay); });
    var euro = function (v) { return v == null ? '–' : v.toLocaleString('de-DE', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' €'; };
    var wann = xs.map(function (v, i) { var w = h[i].w;
      return (w === 0 ? 'heute' : (w === 1 ? 'vor 1 Woche' : 'vor ' + w + ' Wochen')) + ')<br>Kurs ' + (w === 0 ? p.kurs : euro(h[i].e)); });
    neu.push({ x: xs, y: ys, mode: 'lines+markers', line: { color: '#111', width: 2.5 },
               marker: { size: 6, color: '#111' }, text: wann, customdata: xs.map(function () { return [p.name, t]; }),
               hovertemplate: '<b>' + p.name + '</b> (%{text}' + radarHover(paar) + '<extra></extra>',
               showlegend: false });
    neu.push({ x: [p.x], y: [p.y], mode: 'markers+text', text: ['<b>' + p.name + '</b>'], textposition: 'top center',
               textfont: { size: 12, color: '#000' }, cliponaxis: false,
               marker: { symbol: 'star', size: 20, color: '#f1c40f', line: { color: '#000', width: 1.5 } },
               customdata: [[p.name, t]], hovertemplate: '<b>' + p.name + '</b> (Favorit)<br>Kurs ' + p.kurs + radarHover(paar) + '<extra></extra>',
               showlegend: false });
  });
  if (neu.length) Plotly.addTraces(gd, neu);
  gd._xb = xr.slice(); gd._yb = yr.slice();
  Plotly.relayout(gd, { 'xaxis.range': xr, 'yaxis.range': yr, dragmode: false });
  if (gd._zoomLeiste) gd._zoomLeiste.classList.remove('an');
}
document.addEventListener('DOMContentLoaded', function () {
  var dl = document.createElement('datalist'); dl.id = 'radar-liste';
  Object.keys(RADAR_NAMEN).forEach(function (t) { var o = document.createElement('option'); o.value = RADAR_NAMEN[t] + ' (' + t + ')'; dl.appendChild(o); });
  document.body.appendChild(dl); radarLeiste();
  // Kopfbereich (Favoriten + Reiter) bleibt oben, Zoom-Knöpfe direkt darunter
  var favs = document.getElementById('radar-favs'), tabs = document.getElementById('radar-tabs');
  function kopf() {
    var h1 = favs ? favs.offsetHeight : 0, h2 = tabs ? tabs.offsetHeight : 0;
    document.documentElement.style.setProperty('--kopf1', h2 + 'px');
    document.documentElement.style.setProperty('--kopf2', (h1 + h2) + 'px');
  }
  kopf(); window.addEventListener('resize', kopf);
  if (window.ResizeObserver) { var ro = new ResizeObserver(kopf); if (favs) ro.observe(favs); if (tabs) ro.observe(tabs); }
});
</script>
"""

QUADRANTEN = {  # Name -> Farbe
    "Aufwärtstrend": "#1a9850",
    "Erholung": "#4575b4",
    "Rücksetzer": "#f39c12",
    "Abwärtstrend": "#d73027",
}


# Werte, die an ihrer Börse in einer anderen Währung gehandelt werden als dort üblich
WAEHRUNG_ABWEICHEND = {"CPG.L": "USD", "IHG.L": "USD", "MTLN.L": "EUR"}


def waehrung_von(ticker):
    if ticker in WAEHRUNG_ABWEICHEND:
        return WAEHRUNG_ABWEICHEND[ticker]
    if "." not in ticker:
        return "USD"
    return WAEHRUNG.get(ticker.rsplit(".", 1)[1].upper())


W = "https://en.wikipedia.org/wiki/"
INDIZES = {  # Name -> (Wikipedia-Seite, Mindestzahl Aktien, Yahoo-Endung, Region, Cache-Datei)
    "S&P 500": (W + "List_of_S%26P_500_companies", 400, "", "USA", "sp500"),
    "Nasdaq-100": (W + "List_of_NASDAQ-100_companies", 80, "", "USA", "nasdaq100"),
    "DAX": (W + "DAX", 35, "DE", "Deutschland", "dax"),
    "MDAX": (W + "MDAX", 40, "DE", "Deutschland", "mdax"),
    "SDAX": (W + "SDAX", 50, "DE", "Deutschland", "sdax"),
    "SMI": (W + "Swiss_Market_Index", 15, "SW", "Europa", "smi"),
    "FTSE 100": (W + "FTSE_100_Index", 80, "L", "Europa", "ftse100"),
    "CAC 40": (W + "CAC_40", 30, "PA", "Europa", "cac40"),
    "AEX": (W + "AEX_index", 18, "AS", "Europa", "aex"),
    "IBEX 35": (W + "IBEX_35", 25, "MC", "Europa", "ibex35"),
    "FTSE MIB": (W + "FTSE_MIB", 30, "MI", "Europa", "ftsemib"),
    "OMX Stockholm 30": (W + "OMX_Stockholm_30", 25, "ST", "Europa", "omxs30"),
    "OMX Kopenhagen 25": (W + "OMX_Copenhagen_25", 20, "CO", "Europa", "omxc25"),
    "BEL 20": (W + "BEL_20", 15, "BR", "Europa", "bel20"),
}


# Indizes ohne Kürzelspalte bei Wikipedia: Kürzel per Yahoo-Suche über den Firmennamen
NUR_NAMEN = {"SDAX"}
# Wird ein Kürzel nicht gefunden, an diesen Börsen nachsehen (z. B. Ahold: AD.BR -> AD.AS)
ERSATZ_ENDUNGEN = {"BR": ["AS", "PA"], "AS": ["PA", "BR"], "PA": ["AS", "BR"], "CO": ["ST", "HE"], "ST": ["HE", "CO"]}
KUERZEL_CACHE = ORDNER / "kuerzel_cache.json"
KUERZEL_FEST = {"Klöckner & Co SE": "KCO.DE", "MLP": "MLP.DE"}   # findet die Yahoo-Suche nicht


def _suchvarianten(name):
    """'Dürr AG' -> ['Dürr AG', 'Dürr', 'Duerr', 'Durr']: ohne Rechtsform, Umlaute umgeschrieben."""
    kurz = re.sub(r"\b(AG|SE|KGaA|GmbH|N\.?V\.?|S\.?A\.?|plc|& Co\.?)\b\.?", "", name)
    kurz = re.sub(r"\s+", " ", kurz.replace("&", " ")).strip(" .,-")
    erstes = kurz.split(" ")[0] if len(kurz.split(" ")[0]) > 3 else kurz
    varianten = [name, kurz, erstes]
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        varianten += [v.replace(a, b) for v in (kurz, erstes)]
    for a, b in (("ä", "a"), ("ö", "o"), ("ü", "u")):
        varianten += [v.replace(a, b) for v in (kurz, erstes)]
    return list(dict.fromkeys(v for v in varianten if v))


def kuerzel_suchen(namen, endung):
    """Firmenname -> Yahoo-Kürzel an der Börse mit dieser Endung (Ergebnis wird gespeichert)."""
    try:
        cache = json.loads(KUERZEL_CACHE.read_text(encoding="utf-8"))
    except Exception:
        cache = {}
    paare, neu = [], 0
    for name in namen:
        schluessel = f"{name}|{endung}"
        if name in KUERZEL_FEST:
            cache[schluessel] = KUERZEL_FEST[name]
        if not cache.get(schluessel):          # Fehlschläge beim nächsten Lauf erneut versuchen
            treffer = None
            try:
                for suchwort in _suchvarianten(name):
                    quotes = yf.Search(suchwort, max_results=10).quotes
                    aktien = [q for q in quotes if q.get("quoteType") == "EQUITY"]
                    for e in (endung, "F"):
                        treffer = next((q["symbol"] for q in aktien if q.get("symbol", "").endswith("." + e)), None)
                        if treffer:
                            break
                    if treffer:
                        break
                    time.sleep(0.4)
                if treffer and treffer.endswith(".F"):
                    treffer = treffer[:-2] + "." + endung   # Frankfurter Kürzel gilt meist auch auf Xetra
            except Exception as ex:
                print(f"  Suche nach {name} fehlgeschlagen ({ex})")
                continue
            cache[schluessel] = treffer
            neu += 1
            time.sleep(0.4)
        if cache[schluessel]:
            paare.append((cache[schluessel], name))
        else:
            print(f"  kein Kürzel gefunden für {name}")
    if neu:
        KUERZEL_CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    return paare


def _namen(html, minimum):
    """Namensspalte der größten passenden Tabelle (für Indizes ohne Kürzel)."""
    p = _Tabellen()
    p.feed(html)
    for tab in sorted(p.tabellen, key=lambda t: -len(t["zeilen"])):
        z = tab["zeilen"]
        if len(z) <= minimum:
            continue
        kopf = [c.lower() for c in z[0]]
        i = next((i for i, c in enumerate(kopf) if c in ("name", "company", "unternehmen")), None)
        if i is not None:
            return [re.sub(r"\[.*?\]", "", r[i]).strip() for r in z[1:] if len(r) > i and r[i].strip()]
    raise ValueError("keine Tabelle mit Namensspalte gefunden")


def yahoo_kuerzel(t, endung):
    """Wikipedia-Kürzel -> Yahoo: 'BT.A' + L -> 'BT-A.L', 'ATCO A' + ST -> 'ATCO-A.ST', 'AI.PA' bleibt."""
    t = t.strip().upper()
    if "." in t and t.rsplit(".", 1)[1] in WAEHRUNG:
        return t
    t = re.sub(r"[.\s]+", "-", t)
    return f"{t}.{endung}" if endung else t


class _Tabellen(HTMLParser):
    """Liest alle Tabellen einer Seite als Listen von Zeilen."""
    def __init__(self):
        super().__init__()
        self.tabellen, self.tiefe, self.in_zelle = [], 0, False
        self.zeile, self.text = [], []

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tiefe += 1
            if self.tiefe == 1:
                self.tabellen.append({"id": dict(attrs).get("id"), "zeilen": []})
        elif self.tiefe == 1 and tag == "tr":
            self.zeile = []
        elif self.tiefe == 1 and tag in ("td", "th"):
            self.in_zelle, self.text = True, []

    def handle_endtag(self, tag):
        if tag == "table" and self.tiefe:
            self.tiefe -= 1
        elif self.tiefe == 1 and tag in ("td", "th"):
            self.zeile.append("".join(self.text).strip())
            self.in_zelle = False
        elif self.tiefe == 1 and tag == "tr" and self.zeile:
            self.tabellen[-1]["zeilen"].append(self.zeile)
            self.zeile = []

    def handle_data(self, data):
        if self.tiefe == 1 and self.in_zelle:
            self.text.append(data)


BOERSEN = {"brussels": "BR", "amsterdam": "AS", "paris": "PA", "milan": "MI", "madrid": "MC",
           "lisbon": "LS", "dublin": "IR", "oslo": "OL", "copenhagen": "CO", "stockholm": "ST",
           "helsinki": "HE", "xetra": "DE", "frankfurt": "DE", "six": "SW", "swiss": "SW", "london": "L"}


def _boersen_kuerzel(zelle):
    """'Euronext Amsterdam: APAM' -> 'APAM.AS'; 'ABI' -> 'ABI'."""
    text = zelle.split("[")[0].strip()
    if ":" not in text:
        return text
    boerse, kuerzel = [x.strip() for x in text.split(":", 1)]
    endung = next((e for name, e in BOERSEN.items() if name in boerse.lower()), None)
    return f"{kuerzel}.{endung}" if endung else kuerzel


def _mitglieder(html, minimum):
    """Sucht die Tabelle mit Spalte Symbol/Ticker und liefert (Kürzel, Name)-Paare."""
    p = _Tabellen()
    p.feed(html)
    gesehen = []
    for tab in sorted(p.tabellen, key=lambda t: t["id"] != "constituents"):
        zeilen = tab["zeilen"]
        if len(zeilen) < 15:
            continue
        for k in range(min(3, len(zeilen))):             # Kopfzeile in den ersten Zeilen suchen
            kopf = [c.lower() for c in zeilen[k]]
            i_t = next((i for i, c in enumerate(kopf) if "symbol" in c or "ticker" in c), None)
            i_n = next((i for i, c in enumerate(kopf)
                        if i != i_t and any(w in c for w in ("security", "company", "name"))), None)
            if i_t is not None:
                break
        else:
            gesehen.append(f"{len(zeilen)} Zeilen, Kopf {zeilen[0][:4]}")
            continue
        if i_n is None:
            i_n = i_t
        paare = [(_boersen_kuerzel(z[i_t]), z[i_n]) for z in zeilen[k + 1:] if len(z) > max(i_t, i_n)]
        paare = [(t, n) for t, n in paare if re.fullmatch(r"[A-Z0-9][A-Z0-9.\- ]{0,9}", t)]
        if len(paare) >= minimum:
            return paare
        gesehen.append(f"{len(zeilen)} Zeilen, Kopf {zeilen[k][:4]}, {len(paare)} Kürzel erkannt")
    raise ValueError("Mitgliedertabelle nicht gefunden; Tabellen: " + " / ".join(gesehen[:6]))


def index_liste(name):
    """Indexmitglieder von Wikipedia; bei Fehler die zuletzt gespeicherte Liste."""
    url, minimum, endung, region, datei = INDIZES[name]
    cache = ORDNER / f"{datei}_cache.csv"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Aktien-Radar, privat)"})
        html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
        if name in NUR_NAMEN:
            paare = kuerzel_suchen(_namen(html, minimum), endung)
            if len(paare) < minimum:
                raise ValueError(f"nur {len(paare)} Kürzel über die Namenssuche gefunden")
        else:
            paare = _mitglieder(html, minimum)
        kuerzel = [yahoo_kuerzel(t, endung) for t, _ in paare]
        kuerzel = ["|".join([k] + [k.rsplit(".", 1)[0] + "." + e for e in ERSATZ_ENDUNGEN.get(endung, [])])
                   for k in kuerzel]
        df = pd.DataFrame({"ticker": kuerzel,
                           "name": [n for _, n in paare], "region": region})
        df.to_csv(cache, index=False, encoding="utf-8-sig")
        print(f"{name}: {len(df)} Aktien von Wikipedia geladen.")
        return df
    except Exception as e:
        if cache.exists():
            print(f"{name}: Liste nicht abrufbar ({e}); nutze gespeicherte Liste.")
            return pd.read_csv(cache, dtype=str, encoding="utf-8-sig")
        print(f"{name}: Liste nicht abrufbar ({e}); nutze nur tickers.csv.")
        return pd.DataFrame(columns=["ticker", "name", "region"])


def lade_block(tickers):
    """Schlusskurse und Volumen als zwei Tabellen (Spalten = Ticker)."""
    # mindestens 1 Jahr, bei Bedarf zurück bis zum Screener-Start (für "seit Start")
    beginn = min(pd.Timestamp.now().normalize() - pd.Timedelta(days=540), pd.Timestamp(topflop.START) - pd.Timedelta(days=7))
    daten = yf.download(tickers, start=beginn.strftime("%Y-%m-%d"), interval="1d", auto_adjust=True,
                        progress=False, threads=True, group_by="column")
    if daten is None or daten.empty:
        return pd.DataFrame(), pd.DataFrame()
    if not isinstance(daten.columns, pd.MultiIndex):  # einzelner Ticker, alte Version
        daten.columns = pd.MultiIndex.from_product([daten.columns, tickers[:1]])
    chartanalyse.merken(daten)   # Kerzen für die Chartanalyse aufheben
    kurs = daten["Close"]
    vol = daten["Volume"] if "Volume" in daten.columns.get_level_values(0) else pd.DataFrame()
    return kurs, vol


def lade(tickers, block=150):
    """Lädt in Blöcken, damit Yahoo bei langen Listen nicht abbricht."""
    kurse, vols = [], []
    for i in range(0, len(tickers), block):
        k, v = lade_block(tickers[i:i + block])
        if not k.empty:
            kurse.append(k)
            vols.append(v)
    if not kurse:
        return pd.DataFrame(), pd.DataFrame()
    return pd.concat(kurse, axis=1, sort=True), pd.concat(vols, axis=1, sort=True)


FX_REIHE = {}   # Währung -> Kursverlauf (Einheiten je 1 EUR), für den Vergleich mit dem Welt-ETF


def eur_kurse(waehrungen):
    """Wie viele Einheiten der Währung kostet 1 EUR? Fehlende Kurse -> nicht enthalten."""
    basis = {"GBp": "GBP", "ZAc": "ZAR"}
    brauche = sorted({basis.get(w, w) for w in waehrungen if w and w != "EUR"})
    kurse = {"EUR": 1.0}
    if not brauche:
        return kurse
    fx, _ = lade([f"EUR{w}=X" for w in brauche])
    for w in brauche:
        spalte = f"EUR{w}=X"
        if spalte in fx.columns and fx[spalte].dropna().size:
            kurse[w] = float(fx[spalte].dropna().iloc[-1])
            FX_REIHE[w] = fx[spalte].dropna()
    for klein, gross in basis.items():   # Pence/Cent = 1/100
        if gross in kurse:
            kurse[klein] = kurse[gross] * 100
    return kurse


jung = []   # (Name, Anzahl Kurse) für Aktien mit kürzerer Historie als RSL_TAGE


def in_eur(k, ticker):
    """Kursverlauf in EUR; None, wenn die Währung unklar ist (z. B. Währungspaare)."""
    w = {"GBp": "GBP", "ZAc": "ZAR"}.get(waehrung_von(ticker), waehrung_von(ticker))   # Pence: Faktor kürzt sich heraus
    if ticker.endswith("=X") or (w != "EUR" and w not in FX_REIHE):
        return None
    return k if w == "EUR" else (k / FX_REIHE[w].reindex(k.index, method="ffill")).dropna()


def welt_verlauf(kurs):
    """Kursverlauf des Welt-ETF in EUR (Vergleichsmaßstab); None, wenn nicht ladbar."""
    t = startseite.WELT
    try:
        k = kurs[t] if t in kurs.columns else lade([t])[0][t]
        k = k.dropna()
        return k if len(k) > RSL_TAGE else None
    except Exception as e:
        print(f"Welt-ETF {t} nicht geladen ({e}); Achsen 'Gegen den Weltmarkt' bleiben leer.")
        return None


def berechne(liste, kurs, vol, fx):
    zeilen, fehler, spuren = [], [], {}
    welt = welt_verlauf(kurs)
    jung.clear()
    heute = pd.Timestamp(datetime.now().date())
    for _, z in liste.iterrows():
        t = z["ticker"]
        if t not in kurs.columns:
            fehler.append((t, "keine Daten"))
            continue
        k = kurs[t].dropna()
        if len(k) <= MOMENTUM_TAGE:
            fehler.append((t, f"nur {len(k)} Kurse (brauche mindestens {MOMENTUM_TAGE + 1})"))
            continue
        if len(k) < RSL_TAGE:                    # junge Aktie (z. B. Börsengang): RSL über die vorhandenen Tage
            jung.append((z["name"], len(k)))
        if (heute - k.index[-1].tz_localize(None)).days > MAX_ALTER_TAGE:
            fehler.append((t, f"letzter Kurs vom {k.index[-1]:%d.%m.%Y}"))
            continue
        letzter = float(k.iloc[-1])
        teiler = fx.get(waehrung_von(t)) if waehrung_von(t) else None    # Einheiten je 1 EUR
        rsl = letzter / float(k.iloc[-RSL_TAGE:].mean())
        mom = letzter / float(k.iloc[-1 - MOMENTUM_TAGE])

        umsatz = None
        w = waehrung_von(t)
        aktie = z["region"] not in KEINE_AKTIEN
        if aktie and t in vol.columns and w in fx:
            u = (kurs[t] * vol[t]).dropna().iloc[-20:]
            if len(u):
                umsatz = float(u.median()) / fx[w] / 1e6
        liquide = not (MIN_UMSATZ_MIO_EUR and not z["immer"] and umsatz is not None
                       and umsatz < MIN_UMSATZ_MIO_EUR)
        a200 = (letzter / float(k.iloc[-200:].mean()) - 1) * 100 if len(k) >= 200 else None
        h52 = (letzter / float(k.iloc[-250:].max()) - 1) * 100

        if rsl >= 1 and mom >= 1:
            q = "Aufwärtstrend"
        elif rsl < 1 and mom >= 1:
            q = "Erholung"
        elif rsl >= 1:
            q = "Rücksetzer"
        else:
            q = "Abwärtstrend"
        try:
            extra = achsen.tabelle(k, in_eur(k, t), welt, RSL_TAGE).reindex(k.index)
        except Exception as e:   # Zusatzachsen dürfen den Lauf nicht verhindern
            print(f"  Zusatzachsen für {t} übersprungen ({e})")
            extra = None
        spur = []
        for zurueck in range(SPUR_WOCHEN * 5, -1, -5):          # wöchentliche Stützpunkte, alt -> neu
            kk = k.iloc[:len(k) - zurueck]
            if len(kk) > max(RSL_TAGE, MOMENTUM_TAGE + 1):
                spur.append([round(float(kk.iloc[-1] / kk.iloc[-RSL_TAGE:].mean()), 4),
                             round(float(kk.iloc[-1] / kk.iloc[-1 - MOMENTUM_TAGE]), 4),
                             round(float(kk.iloc[-1]) / teiler, 2) if teiler else None]
                            + (achsen.LEER if extra is None else achsen.werte(extra, zurueck)))
        spuren[t] = spur
        zeilen.append({"Ticker": t, "Name": z["name"], "Region": z["region"], "Indizes": z["indizes"],
                       "RSL": round(rsl, 4), "Momentum": round(mom, 4),
                       "Quadrant": q, "Kurs": round(letzter, 2),
                       "Kurs_EUR": round(letzter / teiler, 2) if teiler else None,
                       "Umsatz_Mio_EUR": None if umsatz is None else round(umsatz, 1),
                       "Liquide": liquide,
                       "Abstand_200T": None if a200 is None else round(a200, 2),
                       "Abstand_52W_Hoch": round(h52, 2),
                       "TF": topflop.renditen(k),
                       "Stand": k.index[-1].strftime("%d.%m.%Y")})
    df = pd.DataFrame(zeilen)
    if len(df):
        df = df.sort_values("RSL", ascending=False).reset_index(drop=True)
    return df, fehler, spuren


def labels_setzen(df, x0, x1, y0, y1):
    """Beschriftet Punkte nur dort, wo Platz ist. Auffällige Werte zuerst."""
    pw, ph = BREITE - 90, HOEHE - 150            # Zeichenfläche ohne Ränder
    px = (df["RSL"].values - x0) / (x1 - x0) * pw
    py = (y1 - df["Momentum"].values) / (y1 - y0) * ph
    namen = df["Name"].tolist()
    text, pos = [""] * len(df), ["middle right"] * len(df)
    belegt = []                                   # gesetzte Textkästen
    reihenfolge = np.argsort(-np.hypot((px - px.mean()) / pw, (py - py.mean()) / ph))
    for i in reihenfolge:
        b, h = len(namen[i]) * 6.4 + 6, 15
        kandidaten = [("middle right", px[i] + 7, py[i] - h / 2),
                      ("middle left", px[i] - 7 - b, py[i] - h / 2),
                      ("top center", px[i] - b / 2, py[i] - 7 - h),
                      ("bottom center", px[i] - b / 2, py[i] + 7)]
        for name, lx, ly in kandidaten:
            if lx < 0 or ly < 0 or lx + b > pw or ly + h > ph:
                continue
            andere = np.arange(len(df)) != i
            if np.any(andere & (px > lx - 5) & (px < lx + b + 5) & (py > ly - 5) & (py < ly + h + 5)):
                continue
            if any(lx < ex + eb and ex < lx + b and ly < ey + eh and ey < ly + h
                   for ex, ey, eb, eh in belegt):
                continue
            belegt.append((lx, ly, b, h))
            text[i], pos[i] = namen[i], name
            break
    return text, pos


def chart(df, titel):
    df = df.reset_index(drop=True)
    n_auf = int((df["Quadrant"] == "Aufwärtstrend").sum())
    dx = (df["RSL"].max() - df["RSL"].min()) or 0.1
    dy = (df["Momentum"].max() - df["Momentum"].min()) or 0.1
    x0, x1 = min(df["RSL"].min(), 0.98) - 0.06 * dx, max(df["RSL"].max(), 1.02) + 0.12 * dx
    y0, y1 = min(df["Momentum"].min(), 0.98) - 0.06 * dy, max(df["Momentum"].max(), 1.02) + 0.06 * dy
    df["_text"], df["_pos"] = labels_setzen(df, x0, x1, y0, y1)
    df["_umsatz"] = [f"{u:.1f}".replace(".", ",") + " Mio. EUR/Tag" if pd.notna(u) else "–" for u in df["Umsatz_Mio_EUR"]]
    df["_kurs"] = [f"{k:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " €" if pd.notna(k) else "–"
                   for k in df.get("Kurs_EUR", pd.Series([None] * len(df), index=df.index))]
    fig = go.Figure()
    for q, farbe in QUADRANTEN.items():
        teil = df[df["Quadrant"] == q]
        fig.add_trace(go.Scatter(
            x=teil["RSL"], y=teil["Momentum"], mode="markers+text",
            name=f"{q} ({len(teil)})",
            text=teil["_text"].tolist(), textposition=teil["_pos"].tolist() or "middle right",
            textfont=dict(size=11), cliponaxis=False,
            marker=dict(size=8, color=farbe, line=dict(width=1, color="white")),
            customdata=teil[["Name", "Ticker", "Region", "_umsatz", "_kurs"]].values,
            hovertemplate="<b>%{customdata[0]}</b> (%{customdata[1]})<br>"
                          "%{customdata[2]}<br>Kurs %{customdata[4]}<br>RSL %{x:.3f}<br>Momentum %{y:.3f}<br>"
                          "Umsatz %{customdata[3]}<extra></extra>"))
    fig.add_vline(x=1, line_width=1.5, line_color="#222")
    fig.add_hline(y=1, line_width=1.5, line_color="#222")
    fig.update_xaxes(range=[x0, x1], title=f"RSL ({RSL_TAGE} Tage)")
    fig.update_yaxes(range=[y0, y1], title=f"Momentum ({MOMENTUM_TAGE} Tage)")
    fig.update_layout(
        title=dict(text=f"<b>{titel}: {n_auf} von {len(df)} im Aufwärtstrend</b>", font=dict(size=20)),
        template="plotly_white", font=dict(family="Archivo, sans-serif", color="#10243a"), width=BREITE, height=HOEHE, separators=",.",
        legend=dict(orientation="h", y=-0.1), margin=dict(l=60, r=30, t=70, b=80),
        dragmode=False)   # kein Zoom per Finger/Maus-Ziehen; Zoom über die Knöpfe +/−
    return fig


def etf_namen_pruefen(df):
    """Gibt für jeden ETF den Namen aus, den Yahoo zum Kürzel führt."""
    etfs = df[df["Region"].isin(["ETFs", "Krypto"])]
    if etfs.empty:
        return
    print("Kürzel-Kontrolle ETFs und Krypto (mein Name | Name bei Yahoo):")
    for _, z in etfs.sort_values("Ticker").iterrows():
        try:
            info = yf.Ticker(z["Ticker"]).info or {}
            yahoo = info.get("longName") or info.get("shortName") or "?"
        except Exception:
            yahoo = "? (nicht abrufbar)"
        print(f"  {z['Ticker']}: {z['Name']} | {yahoo}")


def main():
    pfad = ORDNER / "tickers.csv"
    if not pfad.exists():
        sys.exit("tickers.csv fehlt im Ordner des Skripts.")
    liste = pd.read_csv(pfad, dtype=str, encoding="utf-8-sig").dropna(subset=["ticker"])
    liste["ticker"] = liste["ticker"].str.strip()
    liste["index"] = "Eigene Liste"
    for name in INDIZES_LADEN:
        teil = index_liste(name)
        teil["index"] = name
        liste = pd.concat([liste, teil], ignore_index=True)
    eig_isin, eig_wkn = {}, {}
    try:   # in der App hinzugefügte Aktien (aktien_eigene.csv)
        teil, eig_isin, eig_wkn, eig_waehrung = eigene.aktien(set(WAEHRUNG))
        teil["index"] = "Eigene Liste"
        liste = pd.concat([liste, teil], ignore_index=True)
        WAEHRUNG_ABWEICHEND.update({t: w for t, w in eig_waehrung.items() if w != waehrung_von(t)})
    except Exception as e:   # eigene Werte dürfen den Lauf nicht verhindern
        print(f"Eigene Aktien übersprungen ({e})")
    if "immer" not in liste.columns:
        liste["immer"] = ""
    liste["immer"] = liste["immer"].fillna("").str.strip().str.lower().eq("ja")
    liste["name"] = liste["name"].fillna(liste["ticker"])
    liste["region"] = liste["region"].fillna("Sonstige")

    # "ROG.SW|RO.SW" = Ersatzkürzel, falls Yahoo das erste nicht kennt
    liste["ersatz"] = liste["ticker"].str.split("|").str[1:]
    liste["ticker"] = liste["ticker"].str.split("|").str[0].str.strip()
    rang = {n: i for i, n in enumerate(INDIZES_LADEN + ["Eigene Liste"])}
    mitglied = liste.groupby("ticker")["index"].agg(lambda s: sorted(set(s), key=lambda n: rang.get(n, 99)))
    liste = liste.drop_duplicates("ticker").reset_index(drop=True)
    liste["indizes"] = liste["ticker"].map(mitglied)

    print(f"Lade Kurse für {len(liste)} Aktien ...")
    kurs, vol = lade(list(liste["ticker"]))
    if kurs.empty:
        sys.exit("Keine Kursdaten erhalten. Internetverbindung prüfen oder später erneut versuchen.")
    for i, z in liste.iterrows():
        t = z["ticker"]
        if t in kurs.columns and kurs[t].dropna().size >= RSL_TAGE:
            continue
        for alt in [a.strip() for a in z["ersatz"] if a.strip()]:
            if alt in kurs.columns and kurs[alt].dropna().size >= RSL_TAGE:   # schon aus anderem Index geladen
                liste.at[i, "ticker"] = alt
                print(f"  {t} nicht verfügbar, nutze Ersatzkürzel {alt}.")
                break
            k, v = lade([alt])
            if alt in k.columns and k[alt].dropna().size >= RSL_TAGE:
                kurs = kurs.join(k[[alt]], how="outer")
                if alt in v.columns:
                    vol = vol.join(v[[alt]], how="outer")
                liste.at[i, "ticker"] = alt
                print(f"  {t} nicht verfügbar, nutze Ersatzkürzel {alt}.")
                break
    # Ersatzkürzel können doppelt vorkommen (z. B. Ahold aus BEL 20 und AEX): zusammenführen
    liste["indizes"] = liste.groupby("ticker")["indizes"].transform(
        lambda s: [sorted({n for ix in s for n in ix}, key=lambda n: rang.get(n, 99))] * len(s))
    liste = liste.drop_duplicates("ticker").reset_index(drop=True)
    fx = eur_kurse({waehrung_von(t) for t in liste["ticker"]})
    fx = {w: k for w, k in fx.items() if k}

    df, fehler, spuren = berechne(liste, kurs, vol, fx)
    if df.empty:
        sys.exit("Keine Aktie hat die Kriterien erfüllt.")

    ist_aktie = ~df["Region"].isin(KEINE_AKTIEN)
    if FUNDAMENTALDATEN and ist_aktie.any():
        fund = screener.fundamentaldaten(list(df.loc[ist_aktie, "Ticker"]))
        if len(fund):
            df = df.merge(fund, on="Ticker", how="left")
    for _, spalte, _, _ in screener.SPALTEN:
        if spalte not in df.columns and spalte != "Marktkap_Mrd_EUR":
            df[spalte] = None
    if "Aktien_Anzahl" not in df.columns:
        df["Aktien_Anzahl"] = None
    mk = []
    for _, z in df.iterrows():
        w, n = waehrung_von(z["Ticker"]), z["Aktien_Anzahl"]
        mk.append(round(float(n) * z["Kurs"] / fx[w] / 1e9, 2)
                  if w in fx and pd.notna(n) and n else None)
    df["Marktkap_Mrd_EUR"] = mk
    try:
        roh_w = screener.ranking_rohdaten()
        fx_w = {**eur_kurse({(roh_w.get(t) or {}).get("fw") for t in df["Ticker"]} - set(fx) - {"", None}), **fx}
        df = screener.fremde_bilanz(df, roh_w, fx_w, waehrung_von)
    except Exception as e:   # Korrektur darf die Seite nicht verhindern
        print(f"Kennzahlen bei fremder Bilanzwährung nicht geprüft ({e})")

    aus = df.drop(columns=["Aktien_Anzahl", "TF"]).copy()
    aus["Indizes"] = aus["Indizes"].apply(", ".join)
    aus.to_csv(ORDNER / "aktien_radar.csv", index=False, sep=";", decimal=",", encoding="utf-8-sig")

    sichtbar = df[df["Liquide"] | ~ist_aktie]          # Charts: nur liquide Aktien
    aktien = sichtbar[~sichtbar["Region"].isin(KEINE_AKTIEN)]
    teile = [chart(aktien, "Aktien weltweit")] if len(aktien) else []
    titel = ["Aktien weltweit"] if len(aktien) else []
    for region in sorted(sichtbar["Region"].unique(), key=lambda r: (r in KEINE_AKTIEN, r)):
        teil = sichtbar[sichtbar["Region"] == region]
        if len(teil) >= 3 and len(teil) < len(sichtbar):
            teile.append(chart(teil, region)); titel.append(region)

    screener_df = df[ist_aktie]
    vorhanden = {n for ix in screener_df["Indizes"] for n in ix}
    screener_teil = screener.screener_html(
        screener_df, [n for n in INDIZES_LADEN + ["Eigene Liste"] if n in vorhanden])
    n_illiquide = int((~df["Liquide"] & ist_aktie).sum())
    try:
        etf_teil = etf_screener.etf_html(RSL_TAGE, MOMENTUM_TAGE)
    except Exception as e:   # ETF-Teil darf die Seite nicht verhindern
        print(f"ETF-Screener übersprungen: {e}")
        etf_teil = ""
    etf_namen = {}
    if len(etf_screener.CHART) >= 3:     # zweiter ETF-Chart: jeder Themen-ETF einzeln
        etf_df = pd.DataFrame(etf_screener.CHART)
        stelle = titel.index("ETFs") + 1 if "ETFs" in titel else len(teile)
        teile.insert(stelle, chart(etf_df, "ETFs einzeln (Themen-Screener)"))
        etf_namen = dict(zip(etf_df["Ticker"], etf_df["Name"]))
        for t, sp in etf_screener.SPUREN.items():
            spuren.setdefault(t, sp)

    kurse_rechner = {}
    for _, z in df[ist_aktie].iterrows():
        w = waehrung_von(z["Ticker"])
        if w in fx:
            kurse_rechner[z["Ticker"]] = {"n": z["Name"], "k": round(float(z["Kurs"]) / fx[w], 4), "t": "Aktie"}
    kurse_rechner.update(etf_screener.KURSE)
    md = depots.lade_datei()
    try:
        md_verlauf = depots.auswerten(md, kurse_rechner, waehrung_von, eur_kurse)
    except Exception as e:   # Depots dürfen die Seite nicht verhindern
        print(f"Musterdepots: Auswertung übersprungen ({e})")
        md_verlauf = {}

    stand = datetime.now().strftime("%d.%m.%Y %H:%M")
    isin_karte = dict(etf_screener.ISIN)
    try:   # Xetra-Aktien: ISIN über die Instrumentenliste der Deutschen Börse
        from etf_recherche import xetra_liste
        mn = {m: i for i, m in xetra_liste().items()}
        for t in df.loc[ist_aktie, "Ticker"]:
            if t.endswith(".DE") and t[:-3] in mn:
                isin_karte[t] = mn[t[:-3]]
    except Exception as e:
        print(f"ISIN-Zuordnung übersprungen ({e})")
    try:   # übrige Aktien (USA, Europa): ISIN über yfinance, dauerhaft gecacht
        import isin as isin_modul
        rest = [t for t in df.loc[ist_aktie, "Ticker"] if t not in isin_karte]
        isin_karte.update(isin_modul.isins(rest))
        for t, i in isin_modul.ERGAENZT.items():
            isin_karte.setdefault(t, i)
    except Exception as e:
        print(f"ISIN-Suche übersprungen ({e})")
    isin_karte.update({t: i for t, i in eig_isin.items() if t in set(df["Ticker"])})
    wkn_karte = {}
    try:   # WKN ausländischer Werte (bei deutschen steckt sie in der ISIN)
        import wkn
        from etf_recherche import XETRA_WKN
        wkn_karte = wkn.karte(isin_karte, XETRA_WKN)
    except Exception as e:
        print(f"WKN-Zuordnung übersprungen ({e})")
    wkn_karte.update({t: w for t, w in eig_wkn.items() if w not in isin_karte.get(t, w)})
    eigene.ohne_kurse(set(df["Ticker"]) | set(etf_screener.KURSE), dict(fehler))
    eigene.dateien_schreiben()
    tf_aktien = [[z["Ticker"], z["Name"]] + [None if v is None else round(v, 2) for v in z["TF"]]
                 for _, z in df[ist_aktie & df["Liquide"]].iterrows()]
    try:
        roh = screener.ranking_rohdaten()
        fx_rk = {**eur_kurse({(r or {}).get("fw") for r in roh.values()} - set(fx) - {"", None}), **fx}
        ranking_teil = ranking.html(ranking.aktien(df[ist_aktie], roh, fx_rk), ranking.guenstig(df[ist_aktie], roh, fx_rk, isin_karte), etf_screener.RANKING, stand)
    except Exception as e:   # Ranking darf die Seite nicht verhindern
        print(f"Ranking übersprungen: {e}")
        ranking_teil = "<h2>Ranking</h2><p>Ranking nicht verfügbar.</p>"
    try:
        roh_fin = screener.ranking_rohdaten()
        fx_fin = {**eur_kurse({(r or {}).get("fw") for r in roh_fin.values()} - set(fx) - {"", None}), **fx}
        fin_aktien = finanzrechner.aktien_daten(df[ist_aktie], roh_fin, {w: k for w, k in fx_fin.items() if k}, waehrung_von)
    except Exception as e:   # ohne Aktiendaten bleibt der Finanzrechner nutzbar
        print(f"Finanzrechner: Aktiendaten übersprungen ({e})")
        fin_aktien = {}
    try:
        roh_bw = screener.bewertung_rohdaten()
        fx_bw = {**eur_kurse({(d or {}).get("c") for d in roh_bw.values()} - set(fx) - {"", None}), **fx}
        bewertung_teil = bewertung.html(bewertung.daten(df[ist_aktie], roh_bw, fx_bw, waehrung_von))
    except Exception as e:   # darf die Seite nicht verhindern
        print(f"Bewertung übersprungen: {e}")
        bewertung_teil = "<h2>Historische Bewertung</h2><p>Zurzeit nicht verfügbar.</p>"
    try:
        start_teil = startseite.html(stand, datetime.now().strftime("%Y-%m-%d"), etf_screener.WELT,
                                     startseite.maerkte(etf_screener.RANKING, etf_screener.TOPFLOP), startseite.breite(df[ist_aktie]), tf_aktien)
    except Exception as e:   # Startseite darf den Rest nicht verhindern
        print(f"Startseite übersprungen: {e}")
        start_teil = "<h2>Übersicht</h2><p>Übersicht nicht verfügbar.</p>"
    html = ["<!DOCTYPE html><html lang='de'><head><meta charset='utf-8'>",
            "<title>Deine Super-Finanz-App</title>",
            "<link rel='manifest' href='manifest.json'>",
            "<link rel='icon' type='image/svg+xml' href='icons/logo.svg'>",
            "<link rel='icon' type='image/png' sizes='32x32' href='icons/icon-32.png'>",
            "<link rel='apple-touch-icon' href='icons/icon-180.png'>",
            "<meta name='apple-mobile-web-app-title' content='Finanz-App'>",
            "<meta name='application-name' content='Deine Super-Finanz-App'>",
            "<meta name='theme-color' content='#14324f'></head>",
            "<body style='font-family:Arial,sans-serif;max-width:1180px;margin:20px auto'>",
            design.kopf(stand, len(df), etf_screener.WELT),
            "<script>var RADAR_URL = %s; var RADAR_ISIN = %s; var RADAR_WKN = %s; var RADAR_NAMEN = %s; var RADAR_HIST = %s;</script>" % (
                json.dumps(AKTIEN_URL), json.dumps(isin_karte, separators=(",", ":")), json.dumps(wkn_karte, separators=(",", ":")),
                json.dumps({**etf_namen, **dict(zip(df["Ticker"], df["Name"]))}, ensure_ascii=False),
                json.dumps({t: spuren.get(t, []) for t in list(df["Ticker"]) + list(etf_namen)}, separators=(",", ":"))),
            LINK_JS, rechner.TABS_TEIL, claude_frage.TEIL, SEITEN_JS,
            "<section data-tab='start'>", start_teil, "</section>",
            "<section data-tab='aktien'>", eigene.einsetzen(screener_teil, "aktie"), "</section>",
            "<section data-tab='etf'>", eigene.einsetzen(etf_teil, "etf") or "<p>ETF-Screener nicht verfügbar.</p>", "</section>",
            eigene.skript(),
            "<section data-tab='ranking'>", ranking_teil, "</section>",
            "<section data-tab='topflop'>", topflop.html(tf_aktien, etf_screener.TOPFLOP, stand), "</section>",
            "<section data-tab='rechner'>", rechner.rechner_html(kurse_rechner), "</section>",
            "<section data-tab='finanzrechner'>", finanzrechner.html(fin_aktien), "</section>",
            "<section data-tab='meindepot'>", mein_depot.html(stand, datetime.now().strftime("%Y-%m-%d")), "</section>",
            "<section data-tab='depots'>", depots.depots_html(stand, datetime.now().strftime("%Y-%m-%d"), md_verlauf, md), "</section>",
            "<section data-tab='charts'><h2>Charts</h2><div id='radar-vergleich'></div>",
            f"<p>Favoriten zeigen als Linie ihren Weg der letzten {SPUR_WOCHEN} Wochen; die Liste gilt pro Gerät.<br>"
            f"Charts zeigen nur liquide Aktien (ab {MIN_UMSATZ_MIO_EUR} Mio. EUR Tagesumsatz); "
            f"{n_illiquide} weniger liquide stehen nur im Screener. <a href='aktien_radar.csv'>Rangliste als CSV</a></p>"]
    for i, f in enumerate(teile):
        html.append(f.to_html(full_html=False, include_plotlyjs=(i == 0), post_script=KLICK_JS,
                             config={"displayModeBar": False, "scrollZoom": False, "doubleClick": False}))
    if jung:
        html.append("<p><b>Junge Werte</b> (RSL über weniger als %d Handelstage, daher nur bedingt vergleichbar): %s</p>"
                    % (RSL_TAGE, ", ".join(f"{n} ({a} Tage)" for n, a in jung)))
    if fehler:
        html.append("<h3>Übersprungen</h3><ul>" +
                    "".join(f"<li>{t}: {grund}</li>" for t, grund in fehler) + "</ul>")
    html.append("</section>")
    try:   # Chartanalyse nach den Charts, damit Plotly schon geladen ist
        typ = df["Region"].where(df["Region"].isin(KEINE_AKTIEN), "Aktie")
        chartanalyse.fundamente(df.assign(Typ=typ), screener.SPALTEN, typ_spalte="Typ")
        analyse_teil = chartanalyse.teil_fuer_radar(include_plotlyjs=("cdn" if not teile else False))
    except Exception as e:   # darf die Seite nicht verhindern
        print(f"Chartanalyse übersprungen: {e}")
        analyse_teil = "<h2>Chartanalyse</h2><p>Chartanalyse nicht verfügbar.</p>"
    html.append("<section data-tab='analyse'>" + analyse_teil + "</section><section data-tab='bewertung'>" + bewertung_teil + "</section>" + design.css() + "</body></html>")
    (ORDNER / "aktien_radar.html").write_text("\n".join(html), encoding="utf-8")

    print(f"Fertig: {len(df)} Werte ausgewertet, {len(fehler)} übersprungen.")
    for t, grund in fehler:
        print(f"  übersprungen: {t} ({grund})")
    if ETF_NAMEN_PRUEFEN:
        etf_namen_pruefen(df)
    print("Ergebnis: aktien_radar.html und aktien_radar.csv")


if __name__ == "__main__":
    main()
