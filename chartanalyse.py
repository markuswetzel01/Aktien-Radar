# -*- coding: utf-8 -*-
"""Chartanalyse für alle Werte des Radars (Aktien, ETFs, Rohstoffe, Krypto, Indizes).

Python liefert nur die Daten: je Wert eine kleine JSON-Datei in ca/ (Tageskerzen + Kennzahlen).
Erkennung (Unterstützungen/Widerstände, Doppelboden/-top, Trendlinien, MACD-Divergenz), Zeichnen,
eigene Analysen (gespeichert in analysen.json auf GitHub) und der Knopf „Claude fragen“ laufen im Browser.

Einzeln testen:  python chartanalyse.py SPY ^GDAXI   ->  chartanalyse.html (Daten eingebettet)
"""
import json
import os
import re
import sys
from pathlib import Path

import pandas as pd

ORDNER = Path(__file__).resolve().parent
DATEI = ORDNER / "chartanalyse.json"
REPO = os.environ.get("GITHUB_REPOSITORY", "markuswetzel01/Aktien-Radar")
KERZEN = 330            # gespeicherte Handelstage je Wert (GD 200 + sichtbarer Bereich)

OHLC = {}    # Ticker -> DataFrame Open/High/Low/Close
INFO = {}    # Ticker -> {"n": Name, "typ": ..., "q": Quadrant, "f": [[Bezeichnung, Wert, Nachkommastellen], ...]}

STANDARD = {"werte": [{"ticker": "SPY", "name": "S&P 500 (SPY)"}, {"ticker": "^GDAXI", "name": "DAX"}]}


def lade_datei():
    if DATEI.exists():
        try:
            return json.loads(DATEI.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"chartanalyse.json fehlerhaft ({e}), nutze Standard.")
    return STANDARD


def merken(daten):
    """Nimmt einen yf.download(..., group_by='column') entgegen und hebt die Kerzen auf."""
    try:
        if daten is None or daten.empty or not isinstance(daten.columns, pd.MultiIndex):
            return
        felder = set(daten.columns.get_level_values(0))
        if not {"Open", "High", "Low", "Close"} <= felder:
            return
        for t in daten["Close"].columns:
            d = pd.DataFrame({f: daten[f][t] for f in ("Open", "High", "Low", "Close")}).dropna()
            if len(d) >= 60 and (t not in OHLC or len(d) > len(OHLC[t])):
                d.index = d.index.tz_localize(None) if d.index.tz is not None else d.index
                OHLC[t] = d
    except Exception as e:
        print(f"Chartanalyse: Kerzen nicht übernommen ({e})")


def fundamente(df, spalten, typ_spalte=None, typ=None):
    """df: Zeilen aus Screener/Radar. spalten: [(kurz, Spalte, Bezeichnung, Nachkommastellen), ...]."""
    for _, z in df.iterrows():
        t = z["Ticker"]
        werte = []
        for _, sp, titel, nk in spalten:
            v = z.get(sp)
            if v is not None and not (isinstance(v, float) and pd.isna(v)):
                try:
                    werte.append([titel, round(float(v), nk + 1), nk])
                except (TypeError, ValueError):
                    pass
        alt = INFO.get(t, {})
        da = {w[0] for w in werte}
        werte += [w for w in alt.get("f", []) if w[0] not in da]   # z. B. TER aus dem ETF-Screener behalten
        INFO[t] = {"n": z.get("Name") or alt.get("n") or t,
                   "typ": typ or (z.get(typ_spalte) if typ_spalte else None) or alt.get("typ") or "",
                   "q": z.get("Quadrant") or alt.get("q") or "",
                   "s": (z.get("Sektor") or "") if isinstance(z.get("Sektor"), str) else "",
                   "f": werte or alt.get("f", [])}


def extras_laden(konfig):
    """Werte aus chartanalyse.json (z. B. Indizes), die nicht im Radar sind."""
    fehlt = [w["ticker"] for w in konfig.get("werte", []) if w.get("ticker") and w["ticker"] not in OHLC]
    if fehlt:
        import yfinance as yf
        merken(yf.download(fehlt, period="2y", interval="1d", auto_adjust=True,
                           progress=False, threads=True, group_by="column"))
    for w in konfig.get("werte", []):
        t = w.get("ticker")
        if t:
            INFO.setdefault(t, {"n": w.get("name") or t, "typ": w.get("typ", "Index"), "q": "", "s": "", "f": []})
            if w.get("name"):
                INFO[t]["n"] = w["name"]


def _zahl(x):
    return float(f"{float(x):.6g}")


def datensatz(t):
    d = OHLC[t].iloc[-KERZEN:]
    tage = d.index.normalize()
    dd = [int(x) for x in (tage[1:] - tage[:-1]).days]
    i = INFO.get(t, {})
    return {"t": t, "n": i.get("n", t), "typ": i.get("typ", ""), "q": i.get("q", ""), "s": i.get("s", ""),
            "f": i.get("f", []), "d0": tage[0].strftime("%Y-%m-%d"), "dd": dd,
            "o": [_zahl(x) for x in d["Open"]], "h": [_zahl(x) for x in d["High"]],
            "l": [_zahl(x) for x in d["Low"]], "c": [_zahl(x) for x in d["Close"]]}


def schreiben(ziel):
    """Schreibt ca/<datei>.json je Wert; liefert die Liste [[Ticker, Name, Typ, Datei], ...]."""
    ziel = Path(ziel)
    ziel.mkdir(parents=True, exist_ok=True)
    liste, belegt = [], set()
    for t in sorted(OHLC):
        datei = re.sub(r"[^A-Za-z0-9]", "_", t)
        while datei.lower() in belegt:
            datei += "_"
        belegt.add(datei.lower())
        try:
            (ziel / f"{datei}.json").write_text(json.dumps(datensatz(t), ensure_ascii=False, separators=(",", ":")),
                                                encoding="utf-8")
        except Exception as e:
            print(f"Chartanalyse: {t} übersprungen ({e})")
            continue
        i = INFO.get(t, {})
        liste.append([t, i.get("n", t), i.get("typ", ""), datei])
    print(f"Chartanalyse: {len(liste)} Werte geschrieben.")
    return liste


def html_teil(liste, konfig, include_plotlyjs=False, eingebettet=None):
    schnell = [w["ticker"] for w in konfig.get("werte", []) if w.get("ticker")]
    kopf = ""
    if include_plotlyjs:
        kopf = "<script src='https://cdn.plot.ly/plotly-2.35.2.min.js'></script>"
    return (kopf + TEIL
            .replace("__LISTE__", json.dumps(liste, ensure_ascii=False, separators=(",", ":")))
            .replace("__SCHNELL__", json.dumps(schnell))
            .replace("__REPO__", json.dumps(REPO))
            .replace("__INLINE__", json.dumps(eingebettet or {}, ensure_ascii=False, separators=(",", ":"))))


def teil_fuer_radar(include_plotlyjs=False):
    """Wird von aktien_radar.py aufgerufen, nachdem Kurse und Kennzahlen gesammelt sind."""
    konfig = lade_datei()
    try:
        extras_laden(konfig)
    except Exception as e:
        print(f"Chartanalyse: Zusatzwerte nicht geladen ({e})")
    liste = schreiben(ORDNER / "ca")
    return html_teil(liste, konfig, include_plotlyjs)


TEIL = r"""
<style>
#ca{font-size:14px}
#ca .leiste{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:6px 0}
#ca input,#ca select,#ca textarea{font-size:15px;padding:5px 7px;border:1px solid #bbb;border-radius:6px}
#ca button{font-size:14px;padding:6px 11px;border:1px solid #bbb;border-radius:8px;background:#f7f7f7;cursor:pointer}
#ca button.an{background:#1d6f78;color:#fff;border-color:#1d6f78}
#ca button.claude{background:#d97757;color:#fff;border-color:#c4643f;font-weight:bold}
#ca .chip{border-radius:14px;padding:4px 10px;background:#e3f0f0;border-color:#a9cfd0}
#ca .kopf{font-size:17px;font-weight:bold;margin:8px 0 0}
#ca .kopf span{font-weight:normal;color:#666;font-size:13px}
#ca .gitter{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px;margin-top:8px}
#ca .box{border:1px solid #ddd;border-radius:8px;padding:8px 12px}
#ca .box h3{margin:2px 0 8px;font-size:15px}
#ca .box ul{margin:0;padding-left:18px;line-height:1.5}
#ca table{border-collapse:collapse;width:100%}
#ca td{padding:3px 4px;border-bottom:1px solid #eee}
#ca td.r{text-align:right;white-space:nowrap}
#ca .gruen{color:#1a9e77}#ca .rot{color:#d64545}#ca .grau{color:#777;font-size:12px}
#ca-sync{font-size:12px;padding:4px 8px;border-radius:6px;background:#f3f3f3}
#ca-plot{width:100%;height:600px;overflow:hidden;-webkit-user-select:none;user-select:none}
#ca input,#ca textarea{max-width:100%}
@media (max-width:700px){#ca-plot{height:520px}}
</style>
<div id="ca">
<h2>Chartanalyse</h2>
<div class="leiste">
  <input id="ca-suche" type="search" list="ca-liste" placeholder="Aktie, ETF, Index, ISIN oder WKN suchen …" style="flex:1;min-width:220px" autocomplete="off">
  <datalist id="ca-liste"></datalist>
</div>
<div class="leiste" id="ca-schnell"></div>
<div id="ca-leer" class="grau">Wert suchen oder in einem Screener über „+“ → Chartanalyse öffnen.</div>
<div id="ca-inhalt" style="display:none">
  <div class="kopf" id="ca-titel"></div>
  <div class="leiste">
    <span>Zeitraum:</span><button data-z="60">3 M</button><button data-z="120">6 M</button><button data-z="250">1 J</button>
    <span style="margin-left:8px">Zeichnen:</span><button id="ca-stift">✏️ Linie</button><button id="ca-loeschen">🗑 markierte Linie</button>
    <button class="claude" id="ca-claude" style="margin-left:auto">Claude fragen</button>
  </div>
  <div id="ca-plot"></div>
  <div class="gitter">
    <div class="box"><h3>Erkannte Signale</h3><ul id="ca-signale"></ul>
      <div class="grau" style="margin-top:6px">Anzeigen:
        <label><input type="checkbox" data-aus="niveaus" checked> Niveaus</label>
        <label><input type="checkbox" data-aus="muster" checked> Doppelboden/-top</label>
        <label><input type="checkbox" data-aus="trend" checked> Trendlinien</label>
        <label><input type="checkbox" data-aus="div" checked> Divergenz</label>
        <label><input type="checkbox" data-aus="gd" checked> GD</label></div></div>
    <div class="box"><h3>Kennzahlen</h3><table id="ca-kennzahlen"></table></div>
    <div class="box"><h3>Meine Analyse</h3>
      <div class="leiste"><input id="ca-lpreis" placeholder="Preis" inputmode="decimal" style="width:90px">
        <input id="ca-ltext" placeholder="Bezeichnung" style="flex:1;min-width:110px"><button id="ca-ladd">+ Linie</button></div>
      <div id="ca-linien"></div>
      <textarea id="ca-notiz" rows="5" style="width:100%;box-sizing:border-box;margin-top:6px" placeholder="Eigene Einschätzung, Szenarien, Marken …"></textarea>
      <div id="ca-sync" style="margin-top:6px"></div>
    </div>
  </div>
  <p class="grau">Automatische Mustererkennung nach festen Regeln; „Claude fragen“ öffnet Claude mit allen Daten dieses Charts
  und bittet um eine neutrale Einschätzung. Mit Apple Pencil zeichnest du direkt, der Finger verschiebt. Keine Anlageberatung.</p>
</div>
</div>
<script>
(function () {
var LISTE = __LISTE__, SCHNELL = __SCHNELL__, REPO = __REPO__, INLINE = __INLINE__;
var API = 'https://api.github.com/repos/' + REPO + '/contents/analysen.json', TKEY = 'radar_gh_token', AKEY = 'ca_analysen';
var GRUEN = '#1a9e77', ROT = '#d64545', GDF = [[20, '#f2a900'], [50, '#3a86ff'], [200, '#e76f51']];
var NACH = {}; LISTE.forEach(function (z) { NACH[z[0]] = z; });
var A = { werte: {} }, SHA = null, TIMER = null, AKT = null, SICHT = 120, E = null, AUS = {}, STIFT = false, GELADEN = false;
function $(id) { return document.getElementById(id); }
function esc(s) { var d = document.createElement('span'); d.textContent = s == null ? '' : s; return d.innerHTML; }
function f(x, n) { if (x == null || !isFinite(x)) return '–'; n = n == null ? (Math.abs(x) >= 1000 ? 0 : 2) : n;
  return x.toLocaleString('de-DE', { minimumFractionDigits: n, maximumFractionDigits: n }); }
function fp(x) { return x >= 1000 ? f(x, 0) : x >= 10 ? f(x, 2) : f(x, 3); }
function zahl(s) { var v = parseFloat(String(s || '').replace(/\s/g, '').replace(/\.(?=\d{3}(\D|$))/g, '').replace(',', '.')); return isFinite(v) ? v : null; }

// ---------- Rechnen ----------
function sma(a, n) { var r = [], s = 0; for (var i = 0; i < a.length; i++) { s += a[i]; if (i >= n) s -= a[i - n]; r.push(i >= n - 1 ? s / n : null); } return r; }
function ema(a, n) { var k = 2 / (n + 1), r = [], e = a[0]; for (var i = 0; i < a.length; i++) { e = i ? a[i] * k + e * (1 - k) : a[0]; r.push(e); } return r; }
function pivots(a, n, hoch) { var p = []; for (var i = n; i < a.length - n; i++) { var ok = true;
  for (var j = i - n; j <= i + n; j++) if (hoch ? a[j] > a[i] : a[j] < a[i]) { ok = false; break; } if (ok) p.push(i); } return p; }
function niveaus(h, l, ph, pl, schluss) {
  var pts = ph.map(function (i) { return h[i]; }).concat(pl.map(function (i) { return l[i]; })).sort(function (a, b) { return a - b; });
  var g = []; pts.forEach(function (p) { var last = g[g.length - 1]; if (last && p <= last[last.length - 1] * 1.006) last.push(p); else g.push([p]); });
  var st = g.filter(function (x) { return x.length >= 2; }).map(function (x) { return [x.reduce(function (a, b) { return a + b; }, 0) / x.length, x.length]; });
  return { ueber: st.filter(function (s) { return s[0] > schluss; }).sort(function (a, b) { return a[0] - b[0]; }).slice(0, 3),
           unter: st.filter(function (s) { return s[0] <= schluss; }).sort(function (a, b) { return b[0] - a[0]; }).slice(0, 3) };
}
function doppel(D, piv, boden) {
  var sp = boden ? D.l : D.h, ge = boden ? D.h : D.l, n = sp.length, schluss = D.c[n - 1];
  var bs = piv.slice().sort(function (a, b) { return b - a; });
  for (var x = 0; x < bs.length; x++) { var b = bs[x]; if (b < n - 40) break;
    var as = piv.filter(function (p) { return p <= b - 8; }).sort(function (a, b) { return b - a; });
    for (var y = 0; y < as.length; y++) { var a = as[y], pa = sp[a], pb = sp[b];
      if (Math.abs(pa - pb) / pa > 0.015) continue;
      var zs = sp.slice(a + 1, b), zg = ge.slice(a + 1, b); if (!zg.length) continue;
      if (boden) { var hals = Math.max.apply(null, zg);
        if (hals < Math.max(pa, pb) * 1.03 || Math.min.apply(null, zs) < Math.min(pa, pb) * 0.99) continue;
        return { a: a, b: b, pa: pa, pb: pb, hals: hals, grenze: Math.min(pa, pb), ok: schluss > hals }; }
      var hals2 = Math.min.apply(null, zg);
      if (hals2 > Math.min(pa, pb) * 0.97 || Math.max.apply(null, zs) > Math.max(pa, pb) * 1.01) continue;
      return { a: a, b: b, pa: pa, pb: pb, hals: hals2, grenze: Math.max(pa, pb), ok: schluss < hals2 }; } }
  return null;
}
function trend(D, piv, fallend) {
  var w = fallend ? D.h : D.l, n = w.length; if (piv.length < 2) return null;
  var a = piv[0]; piv.forEach(function (i) { if (fallend ? w[i] > w[a] : w[i] < w[a]) a = i; });
  var sp = piv.filter(function (i) { return i >= a + 10; }); if (!sp.length) return null;
  var best = null; sp.forEach(function (i) { var m = (w[i] - w[a]) / (i - a); if (best === null || (fallend ? m > best : m < best)) best = m; });
  if ((fallend && best >= 0) || (!fallend && best <= 0) || Math.abs(best) / w[a] < 0.0003) return null;
  var jetzt = w[a] + best * (n - 1 - a), s = D.c[n - 1];
  return { a: a, start: w[a], jetzt: jetzt, durch: fallend ? s > jetzt : s < jetzt };
}
function divergenz(D, macd, piv, bull) {
  var sp = bull ? D.l : D.h, n = sp.length; piv = piv.filter(function (p) { return p >= n - 80; });
  if (piv.length < 2) return null; var b = piv[piv.length - 1];
  for (var j = piv.length - 2; j >= 0; j--) { var a = piv[j]; if (b - a < 10) continue;
    if (bull && sp[b] <= sp[a] * 1.01 && macd[b] > macd[a]) return { a: a, b: b };
    if (!bull && sp[b] >= sp[a] * 0.99 && macd[b] < macd[a]) return { a: a, b: b }; }
  return null;
}
function daten(R) {   // Rohdaten -> Arrays mit Datum
  var t = new Date(R.d0 + 'T12:00:00Z'), d = [t];
  R.dd.forEach(function (x) { t = new Date(t.getTime() + x * 864e5); d.push(t); });
  return { d: d, o: R.o, h: R.h, l: R.l, c: R.c };
}
function analysiere(R, sicht) {
  var V = daten(R), N = V.c.length, gd = {};
  GDF.forEach(function (g) { gd[g[0]] = sma(V.c, g[0]); });
  var e12 = ema(V.c, 12), e26 = ema(V.c, 26), macd = e12.map(function (v, i) { return v - e26[i]; }), sig = ema(macd, 9);
  var s0 = Math.max(0, N - sicht), cut = function (a) { return a.slice(s0); };
  var D = { d: cut(V.d), o: cut(V.o), h: cut(V.h), l: cut(V.l), c: cut(V.c), macd: cut(macd), sig: cut(sig), gd: {}, voll: V };
  GDF.forEach(function (g) { D.gd[g[0]] = cut(gd[g[0]]); });
  D.hist = D.macd.map(function (v, i) { return v - D.sig[i]; });
  var n = D.c.length, ph = pivots(D.h, 3, true), pl = pivots(D.l, 3, false), s = D.c[n - 1];
  var nv = niveaus(D.h, D.l, ph, pl, s);
  D.e = { schluss: s, ueber: nv.ueber, unter: nv.unter, boden: doppel(D, pl, true), top: doppel(D, ph, false),
          fallend: trend(D, ph, true), steigend: trend(D, pl, false),
          bull: divergenz(D, D.macd, pl, true), bear: divergenz(D, D.macd, ph, false) };
  return D;
}
function rend(V, tage) { var n = V.c.length; return n > tage ? (V.c[n - 1] / V.c[n - 1 - tage] - 1) * 100 : null; }
function datum(d) { return ('0' + d.getUTCDate()).slice(-2) + '.' + ('0' + (d.getUTCMonth() + 1)).slice(-2) + '.' + String(d.getUTCFullYear()).slice(-2); }
function iso(d) { return d.toISOString().slice(0, 10); }

function signale(D) {
  var e = D.e, s = [], n = D.c.length;
  if (e.boden) s.push('<b>Doppelboden</b> ' + fp(e.boden.pa) + ' / ' + fp(e.boden.pb) + ', Nackenlinie ' + fp(e.boden.hals) + ' – ' +
    (e.boden.ok ? '<span class="gruen">bestätigt</span>' : 'noch nicht bestätigt') + '; ungültig unter ' + fp(e.boden.grenze * 0.99));
  if (e.top) s.push('<b>Doppeltop</b> ' + fp(e.top.pa) + ' / ' + fp(e.top.pb) + ', Nackenlinie ' + fp(e.top.hals) + ' – ' +
    (e.top.ok ? '<span class="rot">bestätigt</span>' : 'noch nicht bestätigt'));
  if (e.fallend) s.push('<b>Fallende Trendlinie</b> bei ' + fp(e.fallend.jetzt) + ' – ' + (e.fallend.durch ? '<span class="gruen">nach oben durchbrochen</span>' : 'wirkt als Deckel'));
  if (e.steigend) s.push('<b>Steigende Trendlinie</b> bei ' + fp(e.steigend.jetzt) + ' – ' + (e.steigend.durch ? '<span class="rot">nach unten durchbrochen</span>' : 'hält'));
  if (e.bull) s.push('<b>Bullische Divergenz</b>: Kurs mit gleichem/tieferem Tief, MACD mit höherem');
  if (e.bear) s.push('<b>Bärische Divergenz</b>: Kurs mit gleichem/höherem Hoch, MACD mit tieferem');
  if (e.ueber.length) s.push('Widerstände: ' + e.ueber.map(function (x) { return fp(x[0]) + ' (' + x[1] + '×)'; }).join(', '));
  if (e.unter.length) s.push('Unterstützungen: ' + e.unter.map(function (x) { return fp(x[0]) + ' (' + x[1] + '×)'; }).join(', '));
  var lage = GDF.filter(function (g) { return D.gd[g[0]][n - 1] != null; }).map(function (g) { return (e.schluss > D.gd[g[0]][n - 1] ? 'über' : 'unter') + ' GD ' + g[0]; });
  if (lage.length) s.push('Kurs ' + lage.join(', '));
  var h = D.hist; s.push('MACD ' + (D.macd[n - 1] >= D.sig[n - 1] ? 'über' : 'unter') + ' Signallinie, Histogramm ' + (h[n - 1] >= h[n - 2] ? 'steigend' : 'fallend'));
  return s;
}

// ---------- Eigene Analysen (GitHub) ----------
function token() { try { return localStorage.getItem(TKEY) || ''; } catch (e) { return ''; } }
function kopf() { var h = { 'Accept': 'application/vnd.github+json' }, t = token(); if (t) h.Authorization = 'Bearer ' + t; return h; }
function b64(s) { return btoa(unescape(encodeURIComponent(s))); }
function unb64(s) { return decodeURIComponent(escape(atob(s.replace(/\n/g, '')))); }
function sync(text, art) { var s = $('ca-sync'); s.style.background = art === 'gut' ? '#e8f5e9' : art === 'warn' ? '#fff6d6' : '#fdecea'; s.innerHTML = text; }
function lokal() { try { var v = JSON.parse(localStorage.getItem(AKEY) || 'null'); if (v && v.werte) A = v; } catch (e) {} }
function merkeLokal() { try { localStorage.setItem(AKEY, JSON.stringify(A)); } catch (e) {} }
function W(t) { return A.werte[t] || (A.werte[t] = { linien: [], zeichnungen: [], notiz: '', aus: [] }); }
function holen() {
  fetch(API + '?ref=main&t=' + Date.now(), { headers: kopf(), cache: 'no-store' }).then(function (r) {
    if (r.status === 404) return null; if (!r.ok) throw new Error('HTTP ' + r.status); return r.json();
  }).then(function (j) {
    if (j) { SHA = j.sha; try { var v = JSON.parse(unb64(j.content)); if (v && v.werte) A = v; } catch (e) {} merkeLokal(); }
    GELADEN = true;
    sync(token() ? '✓ Analysen auf GitHub (analysen.json) – auf allen Geräten gleich.'
                 : 'Nur in diesem Browser. Für alle Geräte den GitHub-Schlüssel unter „Musterdepots“ eintragen.', token() ? 'gut' : 'warn');
    if (AKT && DATEN[AKT]) zeichnen();
  }).catch(function (e) { GELADEN = true; sync('GitHub nicht erreichbar (' + esc(e.message) + ') – Analysen bleiben vorerst in diesem Browser.', 'schlecht'); });
}
function hochladen() {
  if (!token()) return;
  var body = { message: 'Analysen aktualisiert [skip ci]', content: b64(JSON.stringify(A, null, 1)), branch: 'main' };
  if (SHA) body.sha = SHA;
  sync('Speichere auf GitHub …', 'warn');
  fetch(API, { method: 'PUT', headers: Object.assign(kopf(), { 'Content-Type': 'application/json' }), body: JSON.stringify(body) })
    .then(function (r) { return r.json().then(function (j) { return { r: r, j: j }; }); })
    .then(function (x) {
      if (x.r.ok) { SHA = x.j.content.sha; sync('✓ Analysen auf GitHub gespeichert – auf allen Geräten gleich.', 'gut'); }
      else if (x.r.status === 409 || x.r.status === 422) {   // anderes Gerät war schneller: aktuellen Wert behalten, Rest übernehmen
        var meins = A.werte[AKT];
        fetch(API + '?ref=main&t=' + Date.now(), { headers: kopf(), cache: 'no-store' }).then(function (r) { return r.json(); }).then(function (j) {
          SHA = j.sha; try { A = JSON.parse(unb64(j.content)); } catch (e) {} if (AKT && meins) A.werte[AKT] = meins; merkeLokal(); hochladen(); });
      } else sync('Speichern fehlgeschlagen (HTTP ' + x.r.status + '). Schlüssel braucht „Contents: Read and write“.', 'schlecht');
    }).catch(function (e) { sync('Speichern fehlgeschlagen (' + esc(e.message) + ').', 'schlecht'); });
}
function speichern() { merkeLokal(); if (token()) { clearTimeout(TIMER); TIMER = setTimeout(hochladen, 900); } }

// ---------- Zeichnen ----------
function zeichnen() {
  var R = DATEN[AKT]; if (!R) return;
  var D = E = analysiere(R, SICHT), e = D.e, n = D.c.length, x = D.d.map(datum), sh = [], an = [], tr = [];
  var eig = W(AKT); AUS = {}; (eig.aus || []).forEach(function (k) { AUS[k] = 1; });
  document.querySelectorAll('#ca [data-aus]').forEach(function (c) { c.checked = !AUS[c.dataset.aus]; });
  tr.push({ type: 'candlestick', x: x, open: D.o, high: D.h, low: D.l, close: D.c, name: R.n, showlegend: false,
            increasing: { line: { color: GRUEN }, fillcolor: GRUEN }, decreasing: { line: { color: ROT }, fillcolor: ROT }, xaxis: 'x', yaxis: 'y' });
  if (!AUS.gd) GDF.forEach(function (g) { tr.push({ type: 'scatter', mode: 'lines', x: x, y: D.gd[g[0]], name: 'GD ' + g[0], line: { color: g[1], width: 1.3 }, hoverinfo: 'skip' }); });
  function hl(p, text, farbe, strich, von) {
    sh.push({ type: 'line', xref: 'x', yref: 'y', x0: von || 0, x1: n - 1, y0: p, y1: p, editable: false, line: { color: farbe, width: 1, dash: strich || 'solid' } });
    an.push({ x: n - 1, y: p, xref: 'x', yref: 'y', text: text + ' ' + fp(p), showarrow: false, xanchor: 'right', yanchor: 'bottom', font: { size: 10, color: farbe } });
  }
  if (!AUS.niveaus) { e.ueber.forEach(function (s) { hl(s[0], 'Widerstand', ROT, 'dot'); }); e.unter.forEach(function (s) { hl(s[0], 'Unterstützung', GRUEN, 'dot'); }); }
  if (!AUS.muster) [[e.boden, GRUEN, 'Doppelboden', 'top'], [e.top, ROT, 'Doppeltop', 'bottom']].forEach(function (m) {
    var b = m[0]; if (!b) return;
    tr.push({ type: 'scatter', mode: 'markers', x: [x[b.a], x[b.b]], y: [b.pa, b.pb], name: m[2], hoverinfo: 'skip',
              marker: { size: 18, color: 'rgba(0,0,0,0)', line: { color: m[1], width: 2 } } });
    sh.push({ type: 'line', x0: b.a, x1: n - 1, y0: b.hals, y1: b.hals, editable: false, line: { color: m[1], width: 1.5 } });
    sh.push({ type: 'line', x0: b.a, x1: n - 1, y0: b.grenze, y1: b.grenze, editable: false, line: { color: m[1], width: 1, dash: 'dash' } });
    an.push({ x: b.a, y: b.hals, text: 'Nackenlinie ' + fp(b.hals), showarrow: false, xanchor: 'left', yanchor: 'bottom', font: { size: 10, color: m[1] } });
    an.push({ x: Math.round((b.a + b.b) / 2), y: b.grenze, text: '<b>' + m[2] + '</b>', showarrow: false, yanchor: m[3], yshift: m[3] === 'top' ? -6 : 6,
              bgcolor: m[1], font: { color: '#fff', size: 12 } });
  });
  if (!AUS.trend) [['fallend', '#e07a1f'], ['steigend', '#2a7fbf']].forEach(function (k) {
    var t = e[k[0]]; if (t) tr.push({ type: 'scatter', mode: 'lines', x: [x[t.a], x[n - 1]], y: [t.start, t.jetzt], name: (k[0] === 'fallend' ? 'Fallende' : 'Steigende') + ' Trendlinie', line: { color: k[1], width: 2 }, hoverinfo: 'skip' });
  });
  var farben = D.hist.map(function (h, i) { var st = i > 0 && h >= D.hist[i - 1]; return h >= 0 ? (st ? GRUEN : '#8fd3bd') : (st ? '#f1a3a3' : ROT); });
  tr.push({ type: 'bar', x: x, y: D.hist, marker: { color: farben }, name: 'Histogramm', showlegend: false, xaxis: 'x', yaxis: 'y2' });
  tr.push({ type: 'scatter', mode: 'lines', x: x, y: D.macd, line: { color: '#2a6fdb', width: 1.3 }, name: 'MACD', showlegend: false, xaxis: 'x', yaxis: 'y2' });
  tr.push({ type: 'scatter', mode: 'lines', x: x, y: D.sig, line: { color: '#f08c00', width: 1.3 }, name: 'Signal', showlegend: false, xaxis: 'x', yaxis: 'y2' });
  if (!AUS.div) [['bull', GRUEN], ['bear', ROT]].forEach(function (k) {
    var d = e[k[0]]; if (d) tr.push({ type: 'scatter', mode: 'lines+markers', x: [x[d.a], x[d.b]], y: [D.macd[d.a], D.macd[d.b]], line: { color: k[1], width: 2.5 }, showlegend: false, hoverinfo: 'skip', xaxis: 'x', yaxis: 'y2' });
  });
  (eig.linien || []).forEach(function (l) { hl(l.preis, l.text || 'Eigene', '#7b2cbf', 'dash'); });
  var pos = {}; D.d.forEach(function (d, i) { pos[iso(d)] = i; });
  (eig.zeichnungen || []).forEach(function (z) {
    var i0 = pos[z.d0], i1 = pos[z.d1]; if (i0 == null && i1 == null) return;
    sh.push({ type: 'line', name: 'eigen', x0: (i0 == null ? 0 : i0) + (z.o0 || 0), x1: (i1 == null ? n - 1 : i1) + (z.o1 || 0),
              y0: z.y0, y1: z.y1, line: { color: '#7b2cbf', width: 2 } });
  });
  var lo = Math.min.apply(null, D.l), hi = Math.max.apply(null, D.h), sp = hi - lo;
  var ticks = [], step = Math.max(1, Math.round(n / 7)); for (var i = 0; i < n; i += step) ticks.push(i);
  var ver = (e.schluss / D.c[n - 2] - 1) * 100;
  $('ca-titel').innerHTML = esc(R.n) + ' · ' + fp(e.schluss) + ' <span class="' + (ver >= 0 ? 'gruen' : 'rot') + '" style="font-size:15px">(' + (ver >= 0 ? '+' : '') + f(ver, 2) + ' %)</span>' +
    ' <span>' + esc(R.t) + (R.typ ? ' · ' + esc(R.typ) : '') + ' · Stand ' + datum(D.d[n - 1]) + '</span>';
  Plotly.react($('ca-plot'), tr, {
    template: 'plotly_white', autosize: true, width: $('ca-plot').clientWidth || undefined, margin: { l: 6, r: 50, t: 26, b: 26 }, separators: ',.', hovermode: 'x unified',
    dragmode: STIFT ? 'drawline' : 'pan', showlegend: true,
    legend: { orientation: 'h', x: 1, xanchor: 'right', y: 1.0, yanchor: 'bottom', font: { size: 10 } },
    newshape: { line: { color: '#7b2cbf', width: 2 }, name: 'eigen' },
    xaxis: { type: 'category', tickmode: 'array', tickvals: ticks.map(function (i) { return x[i]; }), ticktext: ticks.map(function (i) { return x[i]; }),
             rangeslider: { visible: false }, anchor: 'y2', showspikes: true },
    yaxis: { domain: [0.3, 1], side: 'right', range: [lo - sp * 0.06, hi + sp * 0.05], fixedrange: true },
    yaxis2: { domain: [0, 0.25], side: 'right', title: { text: 'MACD', font: { size: 10 } }, fixedrange: true },
    shapes: sh, annotations: an
  }, { displayModeBar: false, scrollZoom: false, responsive: true, edits: { shapePosition: true } });
  $('ca-signale').innerHTML = signale(D).map(function (s) { return '<li>' + s + '</li>'; }).join('');
  $('ca-kennzahlen').innerHTML = (R.q ? '<tr><td>Radar-Quadrant</td><td class="r">' + esc(R.q) + '</td></tr>' : '') +
    [['1 Monat', rend(D.voll, 21)], ['3 Monate', rend(D.voll, 63)], ['1 Jahr', rend(D.voll, 250)]].filter(function (r) { return r[1] != null; })
      .map(function (r) { return '<tr><td>Kurs ' + r[0] + '</td><td class="r ' + (r[1] >= 0 ? 'gruen' : 'rot') + '">' + (r[1] >= 0 ? '+' : '') + f(r[1], 1) + ' %</td></tr>'; }).join('') +
    (R.f || []).map(function (k) { return '<tr><td>' + esc(k[0]) + '</td><td class="r">' + f(k[1], k[2]) + '</td></tr>'; }).join('') +
    (R.s ? '<tr><td colspan="2" class="grau">' + esc(R.s) + '</td></tr>' : '');
  $('ca-linien').innerHTML = (eig.linien || []).map(function (l, i) {
    return '<div>— ' + fp(l.preis) + ' ' + esc(l.text || '') + ' <button data-weg="' + i + '" style="padding:0 6px">✕</button></div>'; }).join('') +
    ((eig.zeichnungen || []).length ? '<div class="grau">' + eig.zeichnungen.length + ' gezeichnete Linie(n)</div>' : '');
  $('ca-linien').querySelectorAll('[data-weg]').forEach(function (b) { b.onclick = function () { eig.linien.splice(+b.dataset.weg, 1); speichern(); zeichnen(); }; });
  if (document.activeElement !== $('ca-notiz')) $('ca-notiz').value = eig.notiz || '';
}
function zeichnungenUebernehmen() {   // nach Zeichnen/Verschieben: eigene Linien aus dem Plot lesen
  var gd = $('ca-plot'), n = E.c.length, eig = W(AKT);
  function punkt(xv) { var i = Math.max(0, Math.min(n - 1, Math.round(xv))); return [iso(E.d[i]), xv - i]; }
  eig.zeichnungen = ((gd.layout && gd.layout.shapes) || []).filter(function (s) { return s.name === 'eigen'; }).map(function (s) {
    var a = punkt(+s.x0), b = punkt(+s.x1); return { d0: a[0], o0: a[1], y0: +s.y0, d1: b[0], o1: b[1], y1: +s.y1 }; });
  speichern(); zeichnen();
}

// ---------- Claude ----------
function nameT(n, t) { return n.indexOf(t) >= 0 ? n : n + ' (' + t + ')'; }
function prompt() {
  var R = DATEN[AKT], D = E, e = D.e, n = D.c.length, eig = W(AKT), V = D.voll, w = [];
  for (var i = V.c.length - 1; i >= 0 && w.length < 26; i -= 5) w.unshift(fp(V.c[i]));
  var z = [];
  z.push('Bitte gib mir deine Einschätzung zu diesem Wert – ausdrücklich keine Anlageberatung und keine Kauf- oder Verkaufsempfehlung, '
       + 'sondern eine neutrale Einordnung: Wie liest du das Chartbild und die Kennzahlen, was spricht eher dafür, was dagegen, '
       + 'welche Marken sind entscheidend und was würde das Bild kippen? Prüfe auch meine eigene Analyse kritisch. Kurz und klar.');
  z.push('');
  z.push('Wert: ' + nameT(R.n, R.t) + (R.typ ? ', ' + R.typ : '') + ', Tageskerzen, Stand ' + datum(D.d[n - 1]));
  z.push('Schluss: ' + fp(e.schluss) + '; Veränderung 1 M ' + f(rend(V, 21), 1) + ' %, 3 M ' + f(rend(V, 63), 1) + ' %, 1 J ' + f(rend(V, 250), 1) + ' %');
  z.push('Spanne sichtbarer Zeitraum (' + n + ' Tage): ' + fp(Math.min.apply(null, D.l)) + ' – ' + fp(Math.max.apply(null, D.h)));
  z.push('GD 20/50/200: ' + GDF.map(function (g) { return fp(D.gd[g[0]][n - 1]); }).join(' / '));
  z.push('MACD ' + f(D.macd[n - 1], 2) + ', Signal ' + f(D.sig[n - 1], 2) + ', Histogramm ' + f(D.hist[n - 1], 2));
  z.push('Automatisch erkannt:');
  signale(D).forEach(function (s) { z.push('- ' + s.replace(/<[^>]+>/g, '')); });
  if ((R.f || []).length || R.q) {
    z.push('Kennzahlen:' + (R.q ? ' Radar-Quadrant ' + R.q + ';' : '') + ' ' + (R.f || []).map(function (k) { return k[0] + ' ' + f(k[1], k[2]); }).join('; '));
  }
  if (R.s) z.push('Info: ' + R.s);
  if ((eig.linien || []).length) z.push('Meine Linien: ' + eig.linien.map(function (l) { return fp(l.preis) + ' ' + (l.text || ''); }).join('; '));
  if ((eig.zeichnungen || []).length) z.push('Meine gezeichneten Linien: ' + eig.zeichnungen.map(function (l) {
    return l.d0 + ' ' + fp(l.y0) + ' → ' + l.d1 + ' ' + fp(l.y1); }).join('; '));
  if (eig.notiz) z.push('Meine Analyse: ' + eig.notiz);
  z.push('Wochenschlusskurse (alt → neu): ' + w.join(', '));
  return z.join('\n');
}
function claudeFragen() {
  var p = prompt();
  try { navigator.clipboard.writeText(p); } catch (e) {}
  window.open('https://claude.ai/new?q=' + encodeURIComponent(p), '_blank');
}

// ---------- Laden und Bedienung ----------
var DATEN = {};
function oeffnen(t) {
  var z = NACH[t]; if (!z) { alert('Für ' + t + ' liegen keine Chartdaten vor.'); return; }
  AKT = t; $('ca-leer').style.display = 'none'; $('ca-inhalt').style.display = '';
  $('ca-suche').value = nameT(z[1], t);
  try { var zl = JSON.parse(localStorage.getItem('ca_zuletzt') || '[]').filter(function (x) { return x !== t; }); zl.unshift(t);
        localStorage.setItem('ca_zuletzt', JSON.stringify(zl.slice(0, 8))); localStorage.setItem('ca_aktiv', t); } catch (e) {}
  chips();
  if (DATEN[t]) { zeichnen(); return; }
  if (INLINE[z[3]]) { DATEN[t] = INLINE[z[3]]; zeichnen(); return; }
  $('ca-titel').textContent = 'Lade ' + z[1] + ' …';
  fetch('ca/' + z[3] + '.json').then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
    .then(function (j) { DATEN[t] = j; if (AKT === t) zeichnen(); })
    .catch(function (e) { $('ca-titel').textContent = 'Daten für ' + t + ' nicht ladbar (' + e.message + ')'; });
}
window.chartanalyseOeffnen = function (t) { if (window.radarTab) radarTab('analyse'); oeffnen(t); };
function chips() {
  var zl = []; try { zl = JSON.parse(localStorage.getItem('ca_zuletzt') || '[]'); } catch (e) {}
  var alle = SCHNELL.concat(zl.filter(function (t) { return SCHNELL.indexOf(t) < 0; })).filter(function (t) { return NACH[t]; });
  $('ca-schnell').innerHTML = alle.map(function (t) { return '<button class="chip' + (t === AKT ? ' an' : '') + '" data-t="' + esc(t) + '">' + esc(NACH[t][1]) + '</button>'; }).join('');
  $('ca-schnell').querySelectorAll('button').forEach(function (b) { b.onclick = function () { oeffnen(b.dataset.t); }; });
}
$('ca-liste').innerHTML = LISTE.map(function (z) { return '<option value="' + esc(nameT(z[1], z[0])) + '">'; }).join('');
$('ca-suche').onchange = function () {
  var v = this.value.trim(), m = /\(([^()]+)\)\s*$/.exec(v), t = m ? m[1] : v.toUpperCase();
  if (NACH[t]) { oeffnen(t); return; }
  var ii = LISTE.filter(function (z) { return radarIsinPasst(v, z[0]); }); if (ii.length) { oeffnen(ii[0][0]); return; }
  var q = v.toLowerCase(), treffer = LISTE.filter(function (z) { return z[1].toLowerCase().indexOf(q) >= 0 || z[0].toLowerCase() === q; });
  if (treffer.length) oeffnen(treffer[0][0]);
};
document.querySelectorAll('#ca [data-z]').forEach(function (b) {
  b.onclick = function () { SICHT = +b.dataset.z; try { localStorage.setItem('ca_sicht', SICHT); } catch (e) {}
    document.querySelectorAll('#ca [data-z]').forEach(function (x) { x.classList.toggle('an', x === b); }); zeichnen(); };
});
document.querySelectorAll('#ca [data-aus]').forEach(function (c) {
  c.onchange = function () { var eig = W(AKT), k = c.dataset.aus; eig.aus = (eig.aus || []).filter(function (x) { return x !== k; });
    if (!c.checked) eig.aus.push(k); speichern(); zeichnen(); };
});
$('ca-stift').onclick = function () { STIFT = !STIFT; this.classList.toggle('an', STIFT); Plotly.relayout($('ca-plot'), { dragmode: STIFT ? 'drawline' : 'pan' }); };
$('ca-loeschen').onclick = function () {
  var gd = $('ca-plot'), ix = gd._fullLayout && gd._fullLayout._activeShapeIndex;
  var sh = (gd.layout.shapes || []);
  if (ix == null || !sh[ix] || sh[ix].name !== 'eigen') {
    var eig = W(AKT); if ((eig.zeichnungen || []).length && confirm('Keine Linie markiert. Alle gezeichneten Linien dieses Werts löschen?')) { eig.zeichnungen = []; speichern(); zeichnen(); }
    return;
  }
  sh = sh.slice(); sh.splice(ix, 1); Plotly.relayout(gd, { shapes: sh });
};
$('ca-ladd').onclick = function () {
  var p = zahl($('ca-lpreis').value); if (p == null) { alert('Bitte einen Preis eingeben.'); return; }
  W(AKT).linien.push({ preis: p, text: $('ca-ltext').value.trim() }); $('ca-lpreis').value = ''; $('ca-ltext').value = ''; speichern(); zeichnen();
};
$('ca-notiz').oninput = function () { W(AKT).notiz = this.value; speichern(); };
$('ca-claude').onclick = claudeFragen;
// Apple Pencil (oder anderer Stift): zeichnet immer, der Finger verschiebt nur
var STIFTDRUCK = false;
function modus(m) { var gd = $('ca-plot'); if (gd._fullLayout) { gd._fullLayout.dragmode = m; gd.layout.dragmode = m; } }
$('ca-plot').addEventListener('pointerdown', function (ev) {
  if (ev.pointerType !== 'pen' || STIFT) return; STIFTDRUCK = true; modus('drawline');
}, true);
document.addEventListener('pointerup', function () {
  if (!STIFTDRUCK) return; STIFTDRUCK = false; setTimeout(function () { if (!STIFT) modus('pan'); }, 60);
}, true);
document.addEventListener('pointercancel', function () { if (STIFTDRUCK) { STIFTDRUCK = false; if (!STIFT) modus('pan'); } }, true);
var BEREIT = false;
window.analyseZeigen = function () {
  if (!BEREIT) {
    BEREIT = true; lokal(); holen();
    try { SICHT = +localStorage.getItem('ca_sicht') || 120; } catch (e) {}
    document.querySelectorAll('#ca [data-z]').forEach(function (x) { x.classList.toggle('an', +x.dataset.z === SICHT); });
    var start = null; try { start = localStorage.getItem('ca_aktiv'); } catch (e) {}
    chips(); var erst = NACH[start] ? start : SCHNELL.filter(function (t) { return NACH[t]; })[0];
    if (erst) oeffnen(erst);
    var gd = $('ca-plot');
    var bind = function () { if (gd.on) gd.on('plotly_relayout', function (ev) {
      if (Object.keys(ev || {}).some(function (k) { return k.indexOf('shapes') === 0; })) zeichnungenUebernehmen(); }); else setTimeout(bind, 300); };
    bind();
  } else if (AKT && window.Plotly) Plotly.Plots.resize($('ca-plot'));
};
})();
</script>
"""


if __name__ == "__main__":
    import yfinance as yf
    konfig = lade_datei()
    if len(sys.argv) > 1:
        konfig = {"werte": [{"ticker": t} for t in sys.argv[1:]]}
    extras_laden(konfig)
    inline = {}
    for t in OHLC:
        inline[re.sub(r"[^A-Za-z0-9]", "_", t)] = datensatz(t)
    liste = [[t, INFO.get(t, {}).get("n", t), INFO.get(t, {}).get("typ", ""), re.sub(r"[^A-Za-z0-9]", "_", t)] for t in OHLC]
    seite = ("<!DOCTYPE html><html lang='de'><head><meta charset='utf-8'><title>Chartanalyse</title>"
             "<meta name='viewport' content='width=device-width,initial-scale=1'></head>"
             "<body style='font-family:Arial,sans-serif;max-width:1180px;margin:20px auto'>"
             + html_teil(liste, konfig, include_plotlyjs=True, eingebettet=inline)
             + "<script>analyseZeigen()</script></body></html>")
    (ORDNER / "chartanalyse.html").write_text(seite, encoding="utf-8")
    print("Fertig: chartanalyse.html")
