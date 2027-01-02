# -*- coding: utf-8 -*-
"""
Screener für das Aktien-Radar: Fundamentaldaten von Yahoo (mit Cache) und die
Screener-Seite mit einstellbaren Parametern (Filter laufen im Browser).

Standard-Parameter und Vorlagen: screener_parameter.json (gilt auf allen Geräten).
Eigene Parametersätze speichert die Seite zusätzlich pro Gerät.
"""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import pandas as pd

import bewertung
import ranking

ORDNER = Path(__file__).resolve().parent
CACHE = ORDNER / "fundamental_cache.json"
PARAMETER = ORDNER / "screener_parameter.json"

FUND_MAX_ALTER_TAGE = 7   # Fundamentaldaten höchstens so alt, sonst neu laden
FUND_VERSION = 5         # erhöhen, wenn neue Felder dazukommen: Cache wird dann einmal neu geladen
FUND_THREADS = 2          # parallele Abrufe bei Yahoo (höher = schneller, aber Sperrgefahr)

# Yahoo-Feld -> (eigener Name, Faktor)
FELDER = {
    "trailingPE": ("KGV", 1),
    "forwardPE": ("KGV_erw", 1),
    "priceToBook": ("KBV", 1),
    "priceToSalesTrailing12Months": ("KUV", 1),
    "trailingAnnualDividendYield": ("Div_Rendite", 100),
    "returnOnEquity": ("EK_Rendite", 100),
    "profitMargins": ("Nettomarge", 100),
    "debtToEquity": ("Verschuldung", 1),        # Fremd-/Eigenkapital in %
    "earningsGrowth": ("Gewinnwachstum", 100),
    "revenueGrowth": ("Umsatzwachstum", 100),
}


def _abruf(ticker):
    import yfinance as yf
    for versuch in range(3):
        try:
            tk = yf.Ticker(ticker)
            info = tk.info or {}
            if not info or len(info) < 5:
                raise ValueError("leer")
            d = {name: (round(float(info[feld]) * f, 2) if isinstance(info.get(feld), (int, float)) else None)
                 for feld, (name, f) in FELDER.items()}
            d["Aktien_Anzahl"] = info.get("sharesOutstanding") or info.get("impliedSharesOutstanding")
            d["Sektor"] = info.get("sector") or ""
            try:
                h = tk.history(start=bewertung.KURSE_AB, interval="1d", auto_adjust=False)
            except Exception:
                h = None
            try:                                # Zusatzdaten fürs Ranking; dürfen den Screener nicht stören
                d["_rk"] = ranking.rohdaten(tk, info, h)
            except Exception:
                d["_rk"] = None
            d["_bw"] = None                     # Geschäftsjahre für den Reiter „Bewertung“
            for versuch_bw in (0, 1):           # zweiter Versuch nimmt auch Zahlen ohne Schätzungen
                try:
                    d["_bw"] = bewertung.abruf(ticker, yf.Ticker(ticker) if versuch_bw else tk, info, h, streng=not versuch_bw)
                    if versuch_bw and d["_bw"] and not bewertung.luecke(d["_bw"], info):
                        d.pop("_bw_fehler", None)
                    break
                except Exception as e:
                    d["_bw_fehler"] = f"{type(e).__name__}: {e}"[:120]   # nächster Lauf versucht es erneut
                    time.sleep(0 if versuch_bw else 4)
            d["_v"] = FUND_VERSION
            d["_stand"] = datetime.now().strftime("%Y-%m-%d")
            return ticker, d
        except Exception:
            time.sleep(5 + 10 * versuch)       # Yahoo bremst bei vielen Abrufen: länger warten
    return ticker, None


def pence_rendite(ticker, wert, roh=None):
    """London/Johannesburg: Yahoo teilt Pfund-Dividende durch Pence-Kurs, die Rendite ist um Faktor 100 zu klein.
    Bevorzugt die Rendite aus den tatsächlichen Zahlungen der letzten 12 Monate."""
    if not ticker.endswith((".L", ".JO")) or not wert or wert >= 0.2:
        return wert
    ttm = ((roh or {}).get("hist") or {}).get("ttm")
    return round(ttm, 2) if ttm and 0.1 < ttm < 20 else round(wert * 100, 2)


def fundamentaldaten(tickers):
    """Fundamentaldaten je Ticker; nur Veraltetes wird neu geladen."""
    try:
        cache = json.loads(CACHE.read_text(encoding="utf-8"))
    except Exception:
        cache = {}
    heute = datetime.now()
    neu = [t for t in tickers if t not in cache or cache[t].get("_fehlt") or cache[t].get("_v") != FUND_VERSION or cache[t].get("_bw_fehler") or
           (heute - datetime.strptime(cache[t].get("_stand", "2000-01-01"), "%Y-%m-%d")).days > FUND_MAX_ALTER_TAGE]
    if neu:
        print(f"Fundamentaldaten: lade {len(neu)} von {len(tickers)} neu (Rest aus Cache) ...")
        ok = 0
        with ThreadPoolExecutor(FUND_THREADS) as pool:
            for t, d in pool.map(_abruf, neu):
                if d:
                    if d.get("_bw_fehler"):   # Abruf gescheitert: letzte bekannte Geschäftsjahre behalten
                        alt = (cache.get(t) or {}).get("_bw")
                        if alt and len(alt["y"]) > len((d.get("_bw") or {"y": []})["y"]):
                            d["_bw"] = alt
                    cache[t] = d
                    ok += 1
                    if ok % 100 == 0:         # Zwischenstand: ein abgebrochener Lauf beginnt nicht von vorn
                        CACHE.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
                    if ok % 100 == 0:         # Zwischenstand: ein abgebrochener Lauf beginnt nicht von vorn
                        CACHE.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"Fundamentaldaten: {ok} geladen, {len(neu) - ok} nicht verfügbar (alter Stand bleibt, falls vorhanden).")
        probleme = [f"{t} ({cache[t]['_bw_fehler']})" for t in neu if (cache.get(t) or {}).get("_bw_fehler")]
        if probleme:
            print(f"Bewertung: {len(probleme)} Aktien ohne neue Geschäftszahlen, z. B. " + "; ".join(probleme[:5]))
        CACHE.write_text(json.dumps(cache, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    zeilen = [{"Ticker": t, **{k: v for k, v in cache[t].items() if not k.startswith("_")}}
              for t in tickers if t in cache and not cache[t].get("_fehlt")]   # Fehlende: nächster Lauf
    for z in zeilen:
        z["Div_Rendite"] = pence_rendite(z["Ticker"], z.get("Div_Rendite"), cache[z["Ticker"]].get("_rk"))
    return pd.DataFrame(zeilen)


def fremde_bilanz(df, roh, fx, waehrung_von):
    """Aktien, deren Bilanz in einer anderen Währung steht als der Kurs (z. B. TSM: Kurs in USD, Bilanz in TWD).
    Yahoo teilt dort ohne Umrechnung. KUV: über den Devisenkurs richtiggestellt. KBV und Dividendenrendite: nur ersetzt,
    wenn sie klar von der Nachrechnung abweichen (Börsenwert / Eigenkapital, Zahlungen der letzten 12 Monate).
    Lässt sich der Wert nicht nachrechnen, bleibt er nur in London stehen (dort rechnet Yahoo um). fx: Einheiten je 1 EUR."""
    def zahl(v):
        return float(v) if isinstance(v, (int, float)) and not pd.isna(v) else None
    def pruefen(alt, neu, london):
        if alt is None or not alt:
            return alt
        if neu is None:
            return alt if london else None
        return alt if 1 / 1.6 < alt / neu < 1.6 else round(neu, 2)
    n = 0
    for i, z in df.iterrows():
        t, rk = z["Ticker"], roh.get(z["Ticker"]) or {}
        hw = {"GBp": "GBP", "ZAc": "ZAR"}.get(waehrung_von(t), waehrung_von(t))
        fw, london = rk.get("fw"), t.endswith(".L")
        if not fw or not hw or fw == hw:
            continue
        n += 1
        kuv, mk, de, schuld = (zahl(v) for v in (z.get("KUV"), z.get("Marktkap_Mrd_EUR"), z.get("Verschuldung"), rk.get("schuld")))
        bekannt = fx.get(fw) and fx.get(hw)
        df.at[i, "KUV"] = round(kuv * fx[fw] / fx[hw], 2) if kuv and bekannt else None
        eigen = schuld / (de / 100) if schuld and de and de > 0 else None
        df.at[i, "KBV"] = pruefen(zahl(z.get("KBV")), mk * 1e9 * (rk.get("fa") or 1) * fx[fw] / eigen if mk and eigen and fx.get(fw) else None, london)
        ttm = (rk.get("hist") or {}).get("ttm")
        df.at[i, "Div_Rendite"] = pruefen(zahl(z.get("Div_Rendite")), ttm if ttm and 0.05 < ttm < 20 else None, london)
    print(f"Bilanz in anderer Währung als der Kurs: {n} Aktien, KUV, KBV und Dividendenrendite geprüft.")
    return df


def ranking_rohdaten():
    """Zusatzdaten fürs Ranking aus dem Cache: Ticker -> Dict."""
    try:
        return {t: d.get("_rk") for t, d in json.loads(CACHE.read_text(encoding="utf-8")).items()}
    except Exception:
        return {}


def bewertung_rohdaten():
    """Geschäftsjahre für den Reiter „Bewertung“ aus dem Cache: Ticker -> Dict."""
    try:
        return {t: d.get("_bw") for t, d in json.loads(CACHE.read_text(encoding="utf-8")).items()}
    except Exception:
        return {}


def parameter_laden():
    try:
        return json.loads(PARAMETER.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"screener_parameter.json nicht lesbar ({e}); Screener startet ohne Vorlagen.")
        return {"standard": "Alle", "vorlagen": {"Alle": {}}}


# Spalten der Seite: Schlüssel, Spalte im DataFrame, Überschrift, Nachkommastellen
SPALTEN = [
    ("rsl", "RSL", "RSL", 3), ("mom", "Momentum", "Momentum 4W", 3),
    ("a200", "Abstand_200T", "vs. 200-Tage-Linie %", 1), ("h52", "Abstand_52W_Hoch", "vs. 52W-Hoch %", 1),
    ("mk", "Marktkap_Mrd_EUR", "Marktkap. Mrd. €", 1), ("u", "Umsatz_Mio_EUR", "Umsatz Mio. €/Tag", 1),
    ("kgv", "KGV", "KGV", 1), ("fkgv", "KGV_erw", "KGV erw.", 1), ("kbv", "KBV", "KBV", 2),
    ("kuv", "KUV", "KUV", 2), ("div", "Div_Rendite", "Div.-Rendite %", 2),
    ("roe", "EK_Rendite", "EK-Rendite %", 1), ("marge", "Nettomarge", "Nettomarge %", 1),
    ("de", "Verschuldung", "FK/EK %", 0), ("gw", "Gewinnwachstum", "Gewinnwachst. %", 1),
    ("uw", "Umsatzwachstum", "Umsatzwachst. %", 1),
]


def screener_html(df, indizes, spalten=None, parameter=None, p="scr", titel="Screener",
                  anker="screener", legende="Universum", ixkopf="Index", textkopf=None,
                  liquide=True, sterne=True):
    """HTML-Abschnitt mit Daten, Parametern und Ergebnistabelle (Aktien oder ETFs)."""
    spalten = spalten or SPALTEN
    daten = []
    for _, z in df.iterrows():
        zeile = [z["Ticker"], z["Name"], z["Region"], z.get("Sektor") or "", z["Indizes"], z["Quadrant"]]
        for _, spalte, _, nk in spalten:
            v = z.get(spalte)
            zeile.append(None if v is None or pd.isna(v) else round(float(v), nk + 1))
        zeile.append(1 if z.get("Liquide", True) else 0)
        daten.append(zeile)
    meta = [[k, t, nk] for k, _, t, nk in spalten]
    html = (SCREENER_TEIL
            .replace("__DATEN__", json.dumps(daten, ensure_ascii=False, separators=(",", ":")))
            .replace("__SPALTEN__", json.dumps(meta, ensure_ascii=False))
            .replace("__INDIZES__", json.dumps(indizes, ensure_ascii=False))
            .replace("__PARAMETER__", json.dumps(parameter or parameter_laden(), ensure_ascii=False)))
    if textkopf:   # zusätzliche Textspalte (z. B. Ausschüttung, Kosten-Infos) aus dem Feld "Sektor"
        html = html.replace(
            "'<td class=\"l\" style=\"color:#666\">' + esc(z[4].join(', ')) + '</td>';",
            "'<td class=\"l\" style=\"color:#666\">' + esc(z[4].join(', ')) + '</td><td class=\"l\">' + esc(z[3]) + '</td>';")
        html = html.replace('<th class="l">Index</th>', f'<th class="l">{ixkopf}</th><th class="l">{textkopf}</th>')
    else:
        html = html.replace('<th class="l">Index</th>', f'<th class="l">{ixkopf}</th>')
    if not liquide:
        html = html.replace('<label><input type="checkbox" id="scr-liquide" checked> nur liquide</label>',
                            '<input type="checkbox" id="scr-liquide" style="display:none">')
        html = html.replace("liquide: el('scr-liquide').checked", "liquide: false")
    if not sterne:
        html = html.replace("#scr .stern{", "#scr .stern{display:none;")
        html = html.replace("Klick auf Namen öffnet die Analyse-Seite (oben rechts wählbar), ☆ setzt Favorit, + übernimmt in Rechner oder Musterdepot, Klick auf Überschrift sortiert.",
                            "Klick auf Namen öffnet die Analyse-Seite (oben rechts wählbar), + übernimmt in Rechner oder Musterdepot, Klick auf Überschrift sortiert. Tabelle seitlich scrollbar.")
    if p != "scr":
        html = (html.replace("#scr", "#" + p).replace('id="scr"', f'id="{p}"').replace("scr-", p + "-")
                .replace("screener_aktuell", p + "_aktuell").replace("screener_sets", p + "_sets")
                .replace("window.screenerNeu", f"window.{p}Neu").replace("screener_treffer", p + "_treffer"))
    return html.replace('<h2 id="screener">Screener</h2>', f'<h2 id="{anker}">{titel}</h2>').replace(
        "<legend>Universum</legend>", f"<legend>{legende}</legend>")


SCREENER_TEIL = r"""
<style>
#scr{font-size:14px}
#scr fieldset{border:1px solid #ccc;border-radius:6px;margin:8px 0;padding:6px 10px}
#scr legend{font-weight:bold}
#scr .ix label{display:inline-block;margin:2px 12px 2px 0;white-space:nowrap;cursor:pointer}
#scr .par{display:grid;grid-template-columns:repeat(auto-fill,minmax(285px,1fr));gap:4px 16px}
#scr .par div{display:flex;align-items:center;gap:4px}
#scr .par span{flex:1;min-width:0;font-size:13px}
#scr .par input{width:54px;box-sizing:border-box;font-size:13px;padding:2px}
#scr .leiste{margin:8px 0;display:flex;flex-wrap:wrap;gap:6px;align-items:center}
#scr table{border-collapse:collapse;width:100%;font-size:12.5px}
#scr th{position:sticky;top:0;background:#f3f3f3;cursor:pointer;padding:4px;border-bottom:2px solid #bbb;text-align:right;white-space:nowrap}
#scr th.l,#scr td.l{text-align:left}
#scr td{padding:3px 4px;border-bottom:1px solid #eee;text-align:right;white-space:nowrap}
#scr tr:hover td{background:#eef6f6}
#scr .tab{max-height:75vh;overflow:auto;border:1px solid #ddd}
#scr .stern{cursor:pointer;font-size:16px;color:#bbb;border:0;background:none}
#scr .stern.an{color:#e0a800}
#scr .plus{cursor:pointer;font-size:15px;font-weight:bold;color:#1d6f78;border:1px solid #a9cfd0;background:#e3f0f0;border-radius:4px;padding:0 5px;margin-left:2px}
#scr textarea{width:100%;height:70px;font-size:12px}
#scr .q{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:4px}
#scr .aussen{background:#fff4cf;color:#6b5200;border-radius:9px;padding:1px 7px;font-size:11px;white-space:nowrap}
</style>
<div id="scr">
<h2 id="screener">Screener</h2>
<fieldset><legend>Universum</legend><div class="leiste" style="margin-top:0"><button id="scr-alle">Alle an</button><button id="scr-keine">Alle aus</button><span id="scr-gewaehlt" style="color:#52657a;font-size:13px"></span></div><div class="ix" id="scr-ix"></div></fieldset>
<fieldset><legend>Parameter <span style="font-weight:normal;color:#666">(leer = egal)</span></legend>
<div class="leiste">Vorlage: <select id="scr-vorlage"></select>
<button id="scr-speichern">Als eigene Vorlage speichern</button>
<button id="scr-loeschen">Eigene Vorlage löschen</button>
<button id="scr-reset">Alle Felder leeren</button>
<label><input type="checkbox" id="scr-luecken"> Werte ohne Daten ausschließen</label>
<label><input type="checkbox" id="scr-liquide" checked> nur liquide</label></div>
<div class="par" id="scr-par"></div>
<div class="leiste">Suche: <input id="scr-suche" placeholder="Name, Kürzel, ISIN, Sektor" style="width:230px">
<button id="scr-export">Einstellungen übertragen</button></div>
<div id="scr-transfer" style="display:none">Diesen Text auf dem anderen Gerät hier einfügen und „Übernehmen“ drücken:
<textarea id="scr-text"></textarea><button id="scr-import">Übernehmen</button></div>
</fieldset>
<div class="leiste"><b id="scr-anzahl"></b> <button id="scr-csv">Treffer als CSV</button>
<span style="color:#666">Klick auf Namen öffnet die Analyse-Seite (oben rechts wählbar), ☆ setzt Favorit, + übernimmt in Rechner oder Musterdepot, Klick auf Überschrift sortiert.</span></div>
<div class="tab"><table><thead id="scr-kopf"></thead><tbody id="scr-tab"></tbody></table></div>
</div>
<script>
(function () {
var D = __DATEN__, SP = __SPALTEN__, IX = __INDIZES__, P = __PARAMETER__;
var FARBE = {'Aufwärtstrend':'#1a9850','Erholung':'#4575b4','Rücksetzer':'#f39c12','Abwärtstrend':'#d73027'};
var K_AKT = 'screener_aktuell', K_SETS = 'screener_sets', sortK = 'rsl', sortAuf = false, MEM = {};
function lies(k, d) { try { var v = JSON.parse(localStorage.getItem(k) || 'null'); if (v !== null) return v; } catch (e) {} return k in MEM ? MEM[k] : d; }
function schreib(k, v) { MEM[k] = v; try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }
function el(id) { return document.getElementById(id); }
function esc(s) { var d = document.createElement('span'); d.textContent = s == null ? '' : s; return d.innerHTML; }
function zahl(s) { if (s === '' || s == null) return null; var v = parseFloat(String(s).replace(',', '.')); return isFinite(v) ? v : null; }
function fmt(v, nk) { return v == null ? '–' : v.toFixed(nk).replace('.', ','); }
function eigene() { return lies(K_SETS, {}); }
function alleVorlagen() { var a = {}, k; for (k in P.vorlagen) a[k] = P.vorlagen[k]; var e = eigene(); for (k in e) a['★ ' + k] = e[k]; return a; }

var ixHtml = '';
IX.forEach(function (n) { ixHtml += '<label><input type="checkbox" value="' + esc(n) + '"> ' + esc(n) + '</label>'; });
el('scr-ix').innerHTML = ixHtml;
var parHtml = '';
SP.forEach(function (s) {
  parHtml += '<div><span>' + esc(s[1]) + '</span>min <input data-k="' + s[0] + '" data-m="min" inputmode="decimal"> max <input data-k="' + s[0] + '" data-m="max" inputmode="decimal"></div>';
});
el('scr-par').innerHTML = parHtml;

function lesen() {
  var e = { indizes: [], filter: {}, luecken: el('scr-luecken').checked, liquide: el('scr-liquide').checked };
  el('scr-ix').querySelectorAll('input').forEach(function (i) { if (i.checked) e.indizes.push(i.value); });
  el('scr-par').querySelectorAll('input').forEach(function (i) {
    var v = zahl(i.value); if (v === null) return;
    (e.filter[i.dataset.k] = e.filter[i.dataset.k] || {})[i.dataset.m] = v;
  });
  return e;
}
function setzen(e) {
  e = e || {};
  var ix = e.indizes && e.indizes.length ? e.indizes : IX;
  el('scr-ix').querySelectorAll('input').forEach(function (i) { i.checked = ix.indexOf(i.value) >= 0; });
  el('scr-par').querySelectorAll('input').forEach(function (i) {
    var f = (e.filter || {})[i.dataset.k], v = f ? f[i.dataset.m] : null;
    i.value = v == null ? '' : String(v).replace('.', ',');
  });
  el('scr-luecken').checked = !!e.luecken;
  el('scr-liquide').checked = e.liquide !== false;
}
function vorlagenListe(wahl) {
  var a = alleVorlagen(), h = '<option value="">– eigene Einstellung –</option>';
  Object.keys(a).forEach(function (k) { h += '<option' + (k === wahl ? ' selected' : '') + '>' + esc(k) + '</option>'; });
  el('scr-vorlage').innerHTML = h;
}

function filtern() {
  el('scr-gewaehlt').textContent = el('scr-ix').querySelectorAll('input:checked').length + ' von ' + IX.length + ' gewählt';
  var e = lesen(), such = el('scr-suche').value.trim().toLowerCase(), raus = [];
  schreib(K_AKT, e);
  var idx = {}; SP.forEach(function (s, i) { idx[s[0]] = 6 + i; });
  function passt(z) {
    if (!z[4].some(function (n) { return e.indizes.indexOf(n) >= 0; })) return false;
    if (e.liquide && z[6 + SP.length] === 0) return false;
    for (var k in e.filter) {
      var v = z[idx[k]], f = e.filter[k];
      if (v == null) { if (e.luecken) return false; continue; }
      if (f.min != null && v < f.min) return false;
      if (f.max != null && v > f.max) return false;
    }
    return true;
  }
  AUSSEN = {};
  D.forEach(function (z) {
    // Name, Kürzel oder ISIN (ab 2 Zeichen) finden immer, auch gegen die Filter; reine Sektor-Treffer bleiben gefiltert.
    var direkt = such.length > 1 && ((z[0] + ' ' + z[1]).toLowerCase().indexOf(such) >= 0 || radarIsinPasst(such, z[0]));
    if (such && !direkt && (z[0] + ' ' + z[1] + ' ' + z[3]).toLowerCase().indexOf(such) < 0) return;
    if (!passt(z)) { if (!direkt) return; AUSSEN[z[0]] = 1; }
    raus.push(z);
  });
  var si = sortK === 'name' ? 1 : idx[sortK];
  raus.sort(function (a, b) {
    var x = a[si], y = b[si];
    if (x == null) return 1; if (y == null) return -1;
    var r = typeof x === 'string' ? x.localeCompare(y) : x - y;
    return sortAuf ? r : -r;
  });
  return raus;
}
function kopf() {
  var h = '<tr><th class="l"></th><th class="l" data-s="name">Name</th><th class="l">Index</th>';
  SP.forEach(function (s) { h += '<th data-s="' + s[0] + '">' + esc(s[1]) + (sortK === s[0] ? (sortAuf ? ' ▲' : ' ▼') : '') + '</th>'; });
  el('scr-kopf').innerHTML = h + '</tr>';
  el('scr-kopf').querySelectorAll('th[data-s]').forEach(function (th) {
    th.onclick = function () { var k = th.dataset.s; if (sortK === k) sortAuf = !sortAuf; else { sortK = k; sortAuf = k === 'name'; } zeigen(); };
  });
}
var LETZTE = [], AUSSEN = {};
function zeigen() {
  kopf();
  var r = LETZTE = filtern(), favs = (typeof radarFavs === 'function') ? radarFavs() : [], h = '';
  r.forEach(function (z) {
    var an = favs.indexOf(z[0]) >= 0;
    h += '<tr><td class="l"><button class="stern' + (an ? ' an' : '') + '" data-t="' + esc(z[0]) + '">' + (an ? '★' : '☆') + '</button><button class="plus" data-t="' + esc(z[0]) + '" title="In Rechner oder Musterdepot übernehmen">+</button></td>' +
         '<td class="l"><span class="q" style="background:' + (FARBE[z[5]] || '#999') + '" title="' + esc(z[5]) + '"></span>' +
         '<a href="' + radarLink(z[0]) + '" target="_blank" title="' + esc(z[3]) + '">' + esc(z[1]) + '</a> <span style="color:#888">' + esc(z[0]) + '</span>' + (AUSSEN[z[0]] ? ' <span class="aussen">außerhalb der Filter</span>' : '') + '</td>' +
         '<td class="l" style="color:#666">' + esc(z[4].join(', ')) + '</td>';
    SP.forEach(function (s, i) { h += '<td>' + fmt(z[6 + i], s[2]) + '</td>'; });
    h += '</tr>';
  });
  el('scr-tab').innerHTML = h;
  if (!r.length && window.eigeneVorschlag) eigeneVorschlag(el('scr-tab'), el('scr-suche').value);
  el('scr-anzahl').textContent = r.length + ' Treffer von ' + D.length + (Object.keys(AUSSEN).length ? ' (' + Object.keys(AUSSEN).length + ' außerhalb der Filter)' : '');
  el('scr-tab').querySelectorAll('.plus').forEach(function (b) {
    b.onclick = function (ev) { ev.stopPropagation(); if (window.radarPlus) radarPlus(b.dataset.t, b); else if (window.rechnerHinzu) rechnerHinzu(b.dataset.t); };
  });
  el('scr-tab').querySelectorAll('.stern').forEach(function (b) {
    b.onclick = function () { if (typeof radarUmschalten === 'function') radarUmschalten(b.dataset.t); zeigen(); };
  });
}
function geaendert() { el('scr-vorlage').value = ''; zeigen(); }

el('scr-ix').onchange = geaendert;
function alleSetzen(an) { el('scr-ix').querySelectorAll('input').forEach(function (i) { i.checked = an; }); geaendert(); }
el('scr-alle').onclick = function () { alleSetzen(true); };
el('scr-keine').onclick = function () { alleSetzen(false); };
el('scr-par').oninput = geaendert;
el('scr-luecken').onchange = geaendert;
el('scr-liquide').onchange = geaendert;
el('scr-suche').oninput = zeigen;
el('scr-vorlage').onchange = function () { var a = alleVorlagen()[this.value]; if (a) { setzen(a); zeigen(); } };
el('scr-reset').onclick = function () { setzen({ indizes: lesen().indizes, liquide: true }); geaendert(); };
el('scr-speichern').onclick = function () {
  var n = prompt('Name der Vorlage:'); if (!n) return;
  var e = eigene(); e[n] = lesen(); schreib(K_SETS, e); vorlagenListe('★ ' + n);
};
el('scr-loeschen').onclick = function () {
  var v = el('scr-vorlage').value; if (v.indexOf('★ ') !== 0) { alert('Bitte erst eine eigene Vorlage (★) auswählen.'); return; }
  var e = eigene(); delete e[v.slice(2)]; schreib(K_SETS, e); vorlagenListe('');
};
el('scr-export').onclick = function () {
  var t = el('scr-transfer'); t.style.display = t.style.display === 'none' ? '' : 'none';
  el('scr-text').value = JSON.stringify({ aktuell: lesen(), eigene: eigene() });
};
el('scr-import').onclick = function () {
  try { var o = JSON.parse(el('scr-text').value); } catch (e) { alert('Text nicht lesbar.'); return; }
  if (o.eigene) { var e = eigene(); for (var k in o.eigene) e[k] = o.eigene[k]; schreib(K_SETS, e); }
  if (o.aktuell) setzen(o.aktuell);
  vorlagenListe(''); zeigen(); el('scr-transfer').style.display = 'none';
};
el('scr-csv').onclick = function () {
  var z = ['Ticker;Name;Region;Sektor;Indizes;Quadrant;' + SP.map(function (s) { return s[1]; }).join(';')];
  LETZTE.forEach(function (r) {
    z.push([r[0], r[1], r[2], r[3], r[4].join(', '), r[5]].concat(SP.map(function (s, i) { return fmt(r[6 + i], s[2]).replace('–', ''); }))
      .map(function (c) { return '"' + String(c).replace(/"/g, '""') + '"'; }).join(';'));
  });
  var a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob(['\ufeff' + z.join('\r\n')], { type: 'text/csv' }));
  a.download = 'screener_treffer.csv'; document.body.appendChild(a); a.click(); a.remove();
};

var start = lies(K_AKT, null);
if (start) { setzen(start); vorlagenListe(''); }
else { setzen(P.vorlagen[P.standard]); vorlagenListe(P.standard); }
zeigen();
window.screenerNeu = zeigen;   // Favoritenleiste aktualisiert die Sterne
})();
</script>
"""
