# -*- coding: utf-8 -*-
"""
Musterdepots für das Aktien-Radar: 8 Depots mit je 200.000 € Startkapital.
Kauf direkt aus den Screenern ("+"). Gespeichert in musterdepots.json im Repository
(die Seite schreibt dorthin mit einem persönlichen GitHub-Schlüssel, der nur im Browser liegt).
Der wöchentliche Lauf liest die Datei nur: holt Kurse aller gehaltenen Werte und
rekonstruiert den Wertverlauf jedes Depots aus Käufen und Verkäufen.
"""
import json
import os
from datetime import datetime
from pathlib import Path

import pandas as pd
import yfinance as yf

ORDNER = Path(__file__).resolve().parent
DATEI = ORDNER / "musterdepots.json"
REPO = os.environ.get("GITHUB_REPOSITORY", "markuswetzel01/Aktien-Radar")


def lade_datei():
    try:
        return json.loads(DATEI.read_text(encoding="utf-8"))
    except Exception:
        return None


def _tickers(md):
    t = set()
    for d in md.get("depots", []):
        t |= {p["t"] for p in d.get("pos", []) if p.get("t")}
        t |= {x["t"] for x in d.get("tx", []) if x.get("t")}
        if d.get("bench"):
            t.add(d["bench"])
    return sorted(t)


def auswerten(md, kurse, waehrung_von, eur_kurse):
    """Ergänzt kurse um gehaltene Werte ohne Kurs; liefert Wertverlauf je Depot."""
    if not md or not md.get("depots"):
        return {}
    tickers = _tickers(md)
    if not tickers:
        return {}
    starts = [d.get("startIso") for d in md["depots"] if d.get("startIso")]
    beginn = min(starts) if starts else None
    try:
        daten = yf.download(tickers, start=beginn, period=None if beginn else "1y", interval="1d",
                            auto_adjust=True, progress=False, threads=True, group_by="column")
        kurs = daten["Close"] if isinstance(daten.columns, pd.MultiIndex) else daten[["Close"]].set_axis(tickers, axis=1)
    except Exception as e:
        print(f"Musterdepots: Kurse nicht abrufbar ({e})")
        return {}
    fx = eur_kurse({waehrung_von(t) for t in tickers})
    def eur(t):
        w = waehrung_von(t)
        if t not in kurs.columns or w not in fx:
            return None
        return kurs[t].dropna() / fx[w]
    reihen = {t: eur(t) for t in tickers}
    neu = 0
    for t, r in reihen.items():
        if t not in kurse and r is not None and len(r):
            name = next((p.get("n") for d in md["depots"] for p in d.get("pos", []) + d.get("tx", []) if p.get("t") == t and p.get("n")), t)
            kurse[t] = {"n": name, "k": round(float(r.iloc[-1]), 4), "t": "Depot"}
            neu += 1
    verlauf = {}
    heute = pd.Timestamp(datetime.now().date())
    for i, d in enumerate(md["depots"]):
        if not d.get("startIso"):
            continue
        start = pd.Timestamp(d["startIso"])
        tage = list(pd.date_range(start, heute, freq="W-FRI"))
        tage = [start] + [x for x in tage if x > start] + ([heute] if heute > start else [])
        tx = sorted(d.get("tx", []), key=lambda x: x.get("d", ""))
        punkte, bench = [], []
        b_reihe = reihen.get(d.get("bench")) if d.get("bench") else None
        b0 = None
        for tag in tage:
            cash, best = d.get("startCash", 200000), {}
            for x in tx:
                if pd.Timestamp(x["d"]) > tag:
                    break
                betrag = x["anz"] * x["kurs"]
                if x["a"] == "k":
                    cash -= betrag + x.get("g", 0)
                    best[x["t"]] = best.get(x["t"], 0) + x["anz"]
                else:
                    cash += betrag - x.get("g", 0)
                    best[x["t"]] = best.get(x["t"], 0) - x["anz"]
            wert, ok = cash, True
            for t, anz in best.items():
                if anz <= 1e-9:
                    continue
                r = reihen.get(t)
                stand = r[r.index.tz_localize(None) <= tag] if r is not None else None
                if stand is None or not len(stand):
                    # vor dem ersten Kurs: mit Kaufkurs bewerten
                    k = next((x["kurs"] for x in tx if x["t"] == t), None)
                    if k is None:
                        ok = False
                        break
                    wert += anz * k
                else:
                    wert += anz * float(stand.iloc[-1])
            if ok:
                punkte.append([tag.strftime("%Y-%m-%d"), round(wert, 2)])
            if b_reihe is not None and len(b_reihe):
                bs = b_reihe[b_reihe.index.tz_localize(None) <= tag]
                if len(bs):
                    b0 = b0 or float(bs.iloc[-1])
                    bench.append([tag.strftime("%Y-%m-%d"), round(d.get("startCash", 200000) * float(bs.iloc[-1]) / b0, 2)])
        verlauf[i] = {"start": d["startIso"], "w": punkte, "b": bench}
    print(f"Musterdepots: {len(md['depots'])} Depots, {len(tickers)} Werte, {neu} Kurse ergänzt.")
    return verlauf


def depots_html(stand, stand_iso, verlauf=None, eingebettet=None):
    return (DEPOT_TEIL.replace("__STAND__", json.dumps(stand)).replace("__STANDISO__", json.dumps(stand_iso))
            .replace("__REPO__", json.dumps(REPO)).replace("__VERLAUF__", json.dumps(verlauf or {}, separators=(",", ":")))
            .replace("__EINGEBETTET__", json.dumps(eingebettet, ensure_ascii=False, separators=(",", ":"))))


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
#radar-plusmenue div:hover{background:#e3f0f0}
#radar-plusmenue .titel{color:#666;font-size:12px;cursor:default}
#radar-plusmenue .titel:hover{background:none}
</style>
<div id="md">
<h2 id="musterdepots">Musterdepots</h2>
<p class="hinweis">Zum Testen von Strategien ohne echtes Geld. Kaufen über „+“ in den Screenern; Kurse aus dem letzten
Lauf (Stand siehe unten), keine Echtzeitkurse. Klick auf einen Namen öffnet die Analyse-Seite (oben rechts wählbar).</p>
<div class="leiste" id="md-sync" style="padding:6px 8px;border-radius:6px"></div>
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
<fieldset><legend>Speichern auf GitHub</legend>
<p class="hinweis">Mit einem persönlichen GitHub-Schlüssel (Fine-grained Token, nur für dieses Repository, Recht „Contents: Read and write“)
werden die Depots in <code>musterdepots.json</code> gespeichert: gleiche Depots auf allen Geräten, und der wöchentliche Lauf
bewertet sie und zeichnet den Verlauf. Der Schlüssel bleibt nur in diesem Browser.</p>
<div class="leiste"><input id="md-token" type="password" placeholder="github_pat_…" style="width:300px;text-align:left" autocomplete="off">
<button id="md-token-ok">Schlüssel speichern</button> <button id="md-token-weg">Schlüssel entfernen</button></div>
</fieldset>
<p class="hinweis" id="md-stand"></p>
</div>
<script>
(function () {
var STAND = __STAND__, STANDISO = __STANDISO__, REPO = __REPO__, SERVER = __VERLAUF__, EINGEBETTET = __EINGEBETTET__;
var ANZAHL = 8, KEY = 'musterdepots_v1', TKEY = 'radar_gh_token', START = 200000, MEM = null, SHA = null, ZUSTAND = 'lokal', TIMER = null;
var API = 'https://api.github.com/repos/' + REPO + '/contents/musterdepots.json';
function K() { return window.RADAR_KURSE || {}; }
function el(id) { return document.getElementById('md-' + id); }
function esc(s) { var d = document.createElement('span'); d.textContent = s == null ? '' : s; return d.innerHTML; }
function pr(v, n) { return (v == null || !isFinite(v)) ? '–' : v.toLocaleString('de-DE', { minimumFractionDigits: n || 0, maximumFractionDigits: n || 0 }); }
function proz(v) { return (v == null || !isFinite(v)) ? '–' : '<span class="' + (v >= 0 ? 'plus' : 'minus') + '">' + (v >= 0 ? '+' : '') + pr(v, 1) + ' %</span>'; }
function geld(v) { return (v == null || !isFinite(v)) ? '–' : '<span class="' + (v >= 0 ? 'plus' : 'minus') + '">' + (v >= 0 ? '+' : '') + pr(v) + '</span>'; }
function zahl(s) { var v = parseFloat(String(s || '').replace(/\./g, '').replace(',', '.')); return isFinite(v) ? v : null; }
function iso(s) { var m = /(\d{2})\.(\d{2})\.(\d{4})/.exec(s || ''); return m ? m[3] + '-' + m[2] + '-' + m[1] : STANDISO; }
function token() { try { return localStorage.getItem(TKEY) || ''; } catch (e) { return ''; } }
function neuesDepot(i) { return { name: 'Depot ' + (i + 1), start: STAND, startIso: STANDISO, startCash: START, cash: START, pos: [], verk: [], tx: [], verlauf: [], bench: '', benchStart: null }; }
function leer() { return { aktiv: 0, gebuehr: 0, depots: Array.from({ length: ANZAHL }, function (_, i) { return neuesDepot(i); }) }; }
function pruefen(z) {   // ältere Stände ergänzen (Protokoll, ISO-Datum, weitere Depots)
  while (z.depots.length < ANZAHL) z.depots.push(neuesDepot(z.depots.length));
  z.depots.forEach(function (d) {
    d.startIso = d.startIso || iso(d.start);
    d.verk = d.verk || []; d.verlauf = d.verlauf || [];
    if (!d.tx) {
      d.tx = [];
      d.pos.forEach(function (p) { d.tx.push({ a: 'k', t: p.t, n: p.n, anz: p.anz, kurs: p.kauf, d: iso(p.datum), g: 0 }); });
      d.verk.forEach(function (v) {
        d.tx.push({ a: 'k', t: v.t, n: v.n, anz: v.anz, kurs: v.kauf, d: d.startIso, g: 0 });
        d.tx.push({ a: 'v', t: v.t, n: v.n, anz: v.anz, kurs: v.verkauf, d: iso(v.datum), g: 0 });
      });
    }
  });
  return z;
}
function lokalLaden() {
  try { var s = JSON.parse(localStorage.getItem(KEY) || 'null'); if (s && s.depots) return pruefen(s); } catch (e) {}
  if (EINGEBETTET && EINGEBETTET.depots) return pruefen(EINGEBETTET);
  return MEM || leer();
}
var Z = lokalLaden();

// ---------- GitHub ----------
function b64(s) { return btoa(unescape(encodeURIComponent(s))); }
function unb64(s) { return decodeURIComponent(escape(atob(s.replace(/\n/g, '')))); }
function kopf() { var h = { 'Accept': 'application/vnd.github+json' }, t = token(); if (t) h.Authorization = 'Bearer ' + t; return h; }
function status(text, farbe) {
  ZUSTAND = text; var s = el('sync');
  s.style.background = farbe === 'gut' ? '#e8f5e9' : farbe === 'warn' ? '#fff6d6' : '#fdecea';
  s.innerHTML = text;
}
function holen(danach) {
  fetch(API + '?ref=main&t=' + Date.now(), { headers: kopf(), cache: 'no-store' }).then(function (r) {
    if (r.status === 404) return null;
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return r.json();
  }).then(function (j) {
    if (j) {
      SHA = j.sha; Z = pruefen(JSON.parse(unb64(j.content)));
      try { localStorage.setItem(KEY, JSON.stringify(Z)); } catch (e) {}
      status(token() ? '✓ Gespeichert auf GitHub (musterdepots.json) – auf allen Geräten gleich.' :
             'Nur lesen: Depots von GitHub geladen. Zum Kaufen/Verkaufen unten den GitHub-Schlüssel eintragen.', token() ? 'gut' : 'warn');
    } else if (token()) {
      status('Noch keine Datei auf GitHub – lege sie mit den Depots aus diesem Browser an …', 'warn'); hochladen();
    } else {
      status('Nur in diesem Browser gespeichert. Für alle Geräte unten den GitHub-Schlüssel eintragen.', 'warn');
    }
    if (danach) danach();
    verlaufPflegen(); zeigen();
  }).catch(function (e) {
    status('GitHub nicht erreichbar (' + esc(e.message) + ') – Änderungen bleiben vorerst in diesem Browser.', 'schlecht');
  });
}
function hochladen() {
  var t = token(); if (!t) return;
  var body = { message: 'Musterdepots aktualisiert [skip ci]', content: b64(JSON.stringify(Z, null, 1)), branch: 'main' };
  if (SHA) body.sha = SHA;
  status('Speichere auf GitHub …', 'warn');
  fetch(API, { method: 'PUT', headers: Object.assign(kopf(), { 'Content-Type': 'application/json' }), body: JSON.stringify(body) })
    .then(function (r) { return r.json().then(function (j) { return { r: r, j: j }; }); })
    .then(function (x) {
      if (x.r.ok) { SHA = x.j.content.sha; status('✓ Gespeichert auf GitHub (musterdepots.json) – auf allen Geräten gleich.', 'gut'); }
      else if (x.r.status === 409 || x.r.status === 422) {
        alert('Die Depots wurden inzwischen auf einem anderen Gerät geändert. Ich lade den aktuellen Stand – bitte die letzte Aktion wiederholen.');
        holen();
      } else if (x.r.status === 401 || x.r.status === 403) {
        status('GitHub lehnt den Schlüssel ab (' + x.r.status + '). Bitte Schlüssel und Recht „Contents: Read and write“ für ' + esc(REPO) + ' prüfen.', 'schlecht');
      } else status('Speichern fehlgeschlagen (HTTP ' + x.r.status + ') – Stand bleibt in diesem Browser.', 'schlecht');
    }).catch(function (e) { status('Speichern fehlgeschlagen (' + esc(e.message) + ') – Stand bleibt in diesem Browser.', 'schlecht'); });
}
function speichern() {
  MEM = Z; try { localStorage.setItem(KEY, JSON.stringify(Z)); } catch (e) {}
  if (token()) { clearTimeout(TIMER); TIMER = setTimeout(hochladen, 800); }
}

// ---------- Bewertung ----------
function kurs(p) {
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
function verlaufPflegen() {   // Ersatz, solange der wöchentliche Lauf noch keinen Verlauf geliefert hat
  Z.depots.forEach(function (d) {
    var b = bewerten(d), l = d.verlauf[d.verlauf.length - 1], bk = d.bench && K()[d.bench] ? K()[d.bench].k : null;
    if (l && l.s === STAND) { l.w = b.gesamt; l.b = bk; } else d.verlauf.push({ s: STAND, w: b.gesamt, b: bk });
  });
}

// ---------- Kaufen / Verkaufen ----------
function darfAendern() {
  if (token() || ZUSTAND.indexOf('Nur lesen') < 0) return true;
  return confirm('Auf diesem Gerät ist kein GitHub-Schlüssel eingetragen. Die Änderung wird nur in diesem Browser gespeichert und beim nächsten Laden von GitHub überschrieben.\n\nTrotzdem fortfahren?');
}
function kaufen(i, ticker) {
  var k = K()[ticker], d = Z.depots[i];
  if (!k) { alert('Für ' + ticker + ' ist kein Kurs vorhanden.'); return; }
  if (!darfAendern()) return;
  var max = Math.floor((d.cash - (Z.gebuehr || 0)) / k.k);
  var e = prompt(k.n + '\nKurs ' + pr(k.k, 2) + ' € (Stand ' + STAND + ')\nVerfügbar in „' + d.name + '“: ' + pr(d.cash) +
                 ' € (max. ' + pr(max) + ' Stück)\n\nStückzahl kaufen:', '');
  if (e === null) return;
  var anz = zahl(e); if (!anz || anz <= 0) return;
  var g = Z.gebuehr || 0, kosten = anz * k.k + g;
  if (kosten > d.cash + 0.005) { alert('Nicht genug Cash: ' + pr(kosten) + ' € nötig, ' + pr(d.cash) + ' € verfügbar.'); return; }
  d.cash -= kosten;
  d.cash = Math.round(d.cash * 100) / 100;
  var p = d.pos.filter(function (x) { return x.t === ticker; })[0];
  if (p) { p.kauf = (p.kauf * p.anz + k.k * anz) / (p.anz + anz); p.anz += anz; }
  else d.pos.push({ t: ticker, n: k.n, typ: k.t, anz: anz, kauf: k.k, datum: STAND, letzt: k.k });
  d.tx.push({ a: 'k', t: ticker, n: k.n, anz: anz, kurs: k.k, d: STANDISO, g: g });
  Z.aktiv = i; verlaufPflegen(); speichern(); zeigen();
  if (window.radarTab) radarTab('depots');
}
function verkaufen(j) {
  if (!darfAendern()) return;
  var d = Z.depots[Z.aktiv], p = d.pos[j], k = kurs(p);
  var e = prompt(p.n + '\nKurs ' + pr(k, 2) + ' €' + (p.alt ? ' (kein aktueller Kurs, letzter bekannter)' : '') +
                 '\n\nStückzahl verkaufen (alle: ' + pr(p.anz, p.anz % 1 ? 3 : 0) + '):', String(p.anz).replace('.', ','));
  if (e === null) return;
  var anz = zahl(e); if (!anz || anz <= 0) return;
  anz = Math.min(anz, p.anz);
  var g = Z.gebuehr || 0;
  d.cash += anz * k - g;
  d.cash = Math.round(d.cash * 100) / 100;
  d.verk.push({ t: p.t, n: p.n, anz: anz, kauf: p.kauf, verkauf: k, datum: STAND });
  d.tx.push({ a: 'v', t: p.t, n: p.n, anz: anz, kurs: k, d: STANDISO, g: g });
  p.anz -= anz; if (p.anz <= 1e-9) d.pos.splice(j, 1);
  verlaufPflegen(); speichern(); zeigen();
}

// ---------- "+"-Menü in den Screenern ----------
window.radarPlus = function (ticker, knopf) {
  var alt = document.getElementById('radar-plusmenue'); if (alt) alt.remove();
  var m = document.createElement('div'); m.id = 'radar-plusmenue';
  var h = '<div class="titel">' + esc((K()[ticker] || {}).n || ticker) + '</div><div data-z="r">→ Rechner</div>' + (window.chartanalyseOeffnen ? '<div data-z="c">→ Chartanalyse</div>' : '') + (window.bewertungHat && bewertungHat(ticker) ? '<div data-z="b">→ Historische Bewertung</div>' : '') + ((window.FIN_AKTIEN || {})[ticker] ? '<div data-z="f">→ Aktie bewerten</div>' : '');
  Z.depots.forEach(function (d, i) { h += '<div data-z="' + i + '">→ ' + esc(d.name) + ' <span class="hinweis">(' + pr(d.cash) + ' € Cash)</span></div>'; });
  m.innerHTML = h; document.body.appendChild(m);
  var r = knopf.getBoundingClientRect();
  m.style.left = (window.scrollX + r.left) + 'px'; m.style.top = (window.scrollY + r.bottom + 2) + 'px';
  m.querySelectorAll('div[data-z]').forEach(function (z) {
    z.onclick = function (ev) {
      ev.stopPropagation(); m.remove();
      if (z.dataset.z === 'r') { if (window.rechnerHinzu) rechnerHinzu(ticker); } else if (z.dataset.z === 'c') chartanalyseOeffnen(ticker); else if (z.dataset.z === 'b') bewertungOeffnen(ticker); else if (z.dataset.z === 'f') finAktieBewerten(ticker); else kaufen(+z.dataset.z, ticker);
    };
  });
  setTimeout(function () { document.addEventListener('click', function weg() { m.remove(); document.removeEventListener('click', weg); }); }, 0);
};

// ---------- Anzeige ----------
function name(p) {   // Name als Link zur oben rechts gewählten Analyse-Seite
  return '<a href="' + esc(radarLink(p.t)) + '" target="_blank" rel="noopener" title="Analyse öffnen">' + esc(p.n) + '</a>';
}
function zeigen() {
  var d = Z.depots[Z.aktiv] || Z.depots[0], b = bewerten(d);
  el('wahl').innerHTML = Z.depots.map(function (x, i) { return '<option value="' + i + '"' + (i === Z.aktiv ? ' selected' : '') + '>' + esc(x.name) + '</option>'; }).join('');
  el('gebuehr').value = pr(Z.gebuehr || 0, 2);
  el('bench').value = d.bench || '';
  el('kacheln').innerHTML =
    '<div class="kachel">Gesamtwert<b>' + pr(b.gesamt) + ' €</b></div>' +
    '<div class="kachel">Performance seit ' + esc(d.start) + '<b>' + proz(b.perf) + '</b>' + geld(b.gesamt - d.startCash) + ' €</div>' +
    '<div class="kachel">Positionen<b>' + pr(b.wert) + ' €</b>' + d.pos.length + ' Werte</div>' +
    '<div class="kachel">Cash<b>' + pr(d.cash) + ' €</b>' + pr(b.gesamt ? d.cash / b.gesamt * 100 : 0, 1) + ' %</div>' +
    '<div class="kachel">Realisiert<b>' + geld(b.real) + ' €</b>aus ' + d.verk.length + ' Verkäufen</div>' +
    (d.bench ? '<div class="kachel">Vergleich ' + esc(((K()[d.bench] || {}).n || d.bench).slice(0, 28)) + '<b>' + proz(b.bench) + '</b>seit Auswahl</div>' : '');
  var h = '';
  d.pos.map(function (p, j) { return [p, j]; }).sort(function (a, c) { return c[0].anz * kurs(c[0]) - a[0].anz * kurs(a[0]); }).forEach(function (pj) {
    var p = pj[0], j = pj[1], k = kurs(p), w = p.anz * k;
    h += '<tr><td class="l">' + name(p) + ' <span class="hinweis">' + esc(p.t) + (p.alt ? ' · kein aktueller Kurs' : '') + '</span></td>' +
         '<td>' + pr(p.anz, p.anz % 1 ? 3 : 0) + '</td><td>' + pr(p.kauf, 2) + '</td><td>' + esc(p.datum) + '</td><td>' + pr(k, 2) + '</td>' +
         '<td>' + pr(w) + '</td><td>' + geld((k - p.kauf) * p.anz) + '</td><td>' + proz((k / p.kauf - 1) * 100) + '</td>' +
         '<td>' + pr(b.gesamt ? w / b.gesamt * 100 : 0, 1) + ' %</td><td><button data-j="' + j + '">Verkaufen</button></td></tr>';
  });
  el('pos').innerHTML = h || '<tr><td class="l hinweis" colspan="10">Noch leer – im Aktien- oder ETF-Screener „+“ antippen und dieses Depot wählen.</td></tr>';
  el('pos').querySelectorAll('button[data-j]').forEach(function (bt) { bt.onclick = function () { verkaufen(+bt.dataset.j); }; });
  el('verk').innerHTML = d.verk.slice().reverse().map(function (v) {
    return '<tr><td class="l">' + name(v) + '</td><td>' + pr(v.anz, v.anz % 1 ? 3 : 0) + '</td><td>' + pr(v.kauf, 2) + '</td><td>' + pr(v.verkauf, 2) +
           '</td><td>' + esc(v.datum) + '</td><td>' + geld((v.verkauf - v.kauf) * v.anz) + '</td></tr>';
  }).join('') || '<tr><td class="l hinweis" colspan="6">Keine Verkäufe.</td></tr>';
  el('vergleich').innerHTML = Z.depots.map(function (x, i) {
    var bx = bewerten(x);
    return '<tr' + (i === Z.aktiv ? ' style="font-weight:bold"' : '') + '><td class="l">' + esc(x.name) + '</td><td>' + esc(x.start) + '</td><td>' + pr(bx.gesamt) +
           '</td><td>' + pr(x.cash) + '</td><td>' + proz(bx.perf) + '</td><td>' + (x.bench ? proz(bx.bench) : '–') + '</td><td>' + x.pos.length + '</td></tr>';
  }).join('');
  el('stand').textContent = 'Kursstand: Lauf vom ' + STAND + '. Werte ohne Steuern. Der wöchentliche Lauf holt Kurse für alle Werte in ' +
    'musterdepots.json und berechnet den Verlauf aus Käufen und Verkäufen (Wochenschluss, Fremdwährung zum aktuellen Kurs umgerechnet).';
  if (window.startNeu) startNeu();
  zeichnen(d, b);
}
function zeichnen(d, b) {
  if (!window.Plotly || !document.getElementById('md-chart').offsetParent) return;
  var sv = SERVER[Z.aktiv], x, y, bx = [], by = [];
  if (sv && sv.start === d.startIso && sv.w.length) {
    x = sv.w.map(function (p) { return p[0]; }); y = sv.w.map(function (p) { return p[1]; });
    if (x[x.length - 1] < STANDISO) { x.push(STANDISO); y.push(b.gesamt); } else y[y.length - 1] = b.gesamt;
    sv.b.forEach(function (p) { bx.push(p[0]); by.push(p[1]); });
  } else {
    x = d.verlauf.map(function (v) { return iso(v.s); }); y = d.verlauf.map(function (v) { return v.w; });
  }
  var spuren = [{ x: x, y: y, name: d.name, mode: 'lines+markers', line: { color: '#1d6f78', width: 3 } }];
  if (d.bench && bx.length) spuren.push({ x: bx, y: by, name: 'Vergleich (gleicher Startwert)', mode: 'lines', line: { color: '#888', dash: 'dot' } });
  Plotly.react('md-chart', spuren, { margin: { t: 20, r: 10, b: 50, l: 70 }, yaxis: { title: 'Gesamtwert €', tickformat: ',.0f' },
    xaxis: { type: 'date', tickformat: '%d.%m.%y' }, legend: { orientation: 'h' }, separators: ',.', dragmode: false }, { displayModeBar: false, responsive: true, scrollZoom: false, doubleClick: false });
}

el('wahl').onchange = function () { Z.aktiv = +this.value; speichern(); zeigen(); };
el('umbenennen').onclick = function () {
  var d = Z.depots[Z.aktiv], n = prompt('Neuer Name für „' + d.name + '“:', d.name);
  if (n && n.trim()) { d.name = n.trim().slice(0, 40); speichern(); zeigen(); }
};
el('zuruecksetzen').onclick = function () {
  if (!darfAendern()) return;
  var d = Z.depots[Z.aktiv];
  var e = prompt('„' + d.name + '“ leeren und neu starten. Positionen, Verkäufe und Verlauf werden gelöscht.\n\nStartkapital €:', pr(START));
  if (e === null) return;
  var s = zahl(e) || START, n = neuesDepot(Z.aktiv); n.name = d.name; n.startCash = s; n.cash = s; n.bench = d.bench;
  n.benchStart = d.bench && K()[d.bench] ? K()[d.bench].k : null;
  Z.depots[Z.aktiv] = n; verlaufPflegen(); speichern(); zeigen();
};
el('gebuehr').oninput = function () { Z.gebuehr = zahl(this.value) || 0; speichern(); };
el('bench').onchange = function () {
  var d = Z.depots[Z.aktiv]; d.bench = this.value; d.benchStart = this.value && K()[this.value] ? K()[this.value].k : null;
  speichern(); zeigen();
};
el('token-ok').onclick = function () {
  var t = el('token').value.trim();
  if (!/^(github_pat_|ghp_)/.test(t)) { alert('Das sieht nicht wie ein GitHub-Schlüssel aus (beginnt mit github_pat_).'); return; }
  try { localStorage.setItem(TKEY, t); } catch (e) { alert('Dieser Browser erlaubt kein Speichern.'); return; }
  el('token').value = ''; holen();
};
el('token-weg').onclick = function () {
  try { localStorage.removeItem(TKEY); } catch (e) {}
  status('Schlüssel entfernt. Depots werden nur noch gelesen.', 'warn');
};
window.depotsZeigen = zeigen;
window.depotsStatus = function () { return Z.depots.map(function (d) { return { name: d.name, iso: d.startIso, perf: bewerten(d).perf, aktiv: d.pos.length > 0 || d.tx.length > 0 }; }); };
function start() {
  var opt = '<option value="">– keinem –</option>', k = K();
  Object.keys(k).filter(function (t) { return k[t].t === 'ETF'; }).sort(function (a, c) { return k[a].n.localeCompare(k[c].n); })
    .forEach(function (t) { opt += '<option value="' + esc(t) + '">' + esc(k[t].n) + '</option>'; });
  el('bench').innerHTML = opt;
  status('Lade Depots …', 'warn');
  verlaufPflegen(); zeigen(); holen();
}
if (document.readyState === 'complete') start(); else window.addEventListener('load', start);
})();
</script>
"""
