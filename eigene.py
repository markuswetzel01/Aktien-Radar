# -*- coding: utf-8 -*-
"""Eigene Werte: in den Screenern per WKN oder ISIN eingeben, gespeichert wird direkt aus dem Browser.

Aktien stehen in aktien_eigene.csv (isin,wkn,name), ETFs in etf_eigene.csv. Die Seite schreibt beide Dateien mit dem
GitHub-Schlüssel, der auch die Musterdepots speichert; das Speichern startet den Neubau. Hier wird die ISIN einem
Yahoo-Kürzel zugeordnet. Für die Seite entstehen werte.json (Verzeichnis der Deutschen Börse: WKN -> ISIN, Name, Art)
und eigene.json (Ergebnis je eigenem Wert).
"""
import csv
import json
import time
from pathlib import Path

import pandas as pd
import yfinance as yf

import isin as isin_modul

ORDNER = Path(__file__).resolve().parent
AKTIEN = ORDNER / "aktien_eigene.csv"
CACHE = ORDNER / "eigene_cache.csv"            # isin,kuerzel,name,waehrung (Ergebnis der Yahoo-Suche)
VERZEICHNIS = ORDNER / "verzeichnis_cache.csv"  # letzter Stand der Xetra-Liste, falls sie einmal nicht abrufbar ist
PROFILE = ORDNER / "etf_profil_cache.csv"      # Angaben von justETF, je ETF nur einmal geholt
REPO = "markuswetzel01/Aktien-Radar"
STATUS = {}   # ISIN -> [Kürzel oder None, Name, Grund falls nicht aufgenommen]

# Land der ISIN -> (Region im Radar, bevorzugte Börsenendungen bei Yahoo)
LAENDER = {
    "DE": ("Deutschland", ["DE"]), "US": ("USA", [""]), "GB": ("Europa", ["L"]), "FR": ("Europa", ["PA"]),
    "NL": ("Europa", ["AS"]), "CH": ("Europa", ["SW"]), "IT": ("Europa", ["MI"]), "ES": ("Europa", ["MC"]),
    "SE": ("Europa", ["ST"]), "DK": ("Europa", ["CO"]), "NO": ("Europa", ["OL"]), "FI": ("Europa", ["HE"]),
    "BE": ("Europa", ["BR"]), "AT": ("Europa", ["VI"]), "PT": ("Europa", ["LS"]), "IE": ("Europa", ["", "IR", "L"]),
    "LU": ("Europa", ["", "PA", "AS"]), "CA": ("Kanada", ["", "TO"]), "JP": ("Asien-Pazifik", ["T"]), "HK": ("Asien-Pazifik", ["HK"]),
    "KR": ("Asien-Pazifik", ["KS", "KQ"]), "TW": ("Asien-Pazifik", ["TW"]), "IN": ("Asien-Pazifik", ["NS", "BO"]), "SG": ("Asien-Pazifik", ["SI"]),
    "AU": ("Asien-Pazifik", ["AX"]), "KY": ("Asien-Pazifik", ["", "HK"]), "CN": ("Asien-Pazifik", ["HK", "SS", "SZ"]),
}
OTC = {"PNK", "OTC", "OQB", "OQX", "OEM", "OID"}   # US-Freiverkehr: nur, wenn es nichts Besseres gibt


def _endung(t):
    return t.rsplit(".", 1)[1] if "." in t else ""


def waehle(isin, quotes, mnemonic, endungen):
    """Passendstes Yahoo-Kürzel: Heimatbörse, dann USA, Xetra, Frankfurt, sonst eine Börse mit bekannter Währung."""
    k = [(q["symbol"], q.get("exchange", "")) for q in quotes
         if q.get("symbol") and q.get("quoteType") in ("EQUITY", None)]
    gut = [s for s, x in k if x not in OTC]
    for e in LAENDER.get(isin[:2], ("", [""]))[1] + [""]:
        t = next((s for s in gut if _endung(s) == e), None)
        if t:
            return t
    if mnemonic:
        return mnemonic + ".DE"
    for e in ["DE", "F"]:
        t = next((s for s in gut if _endung(s) == e), None)
        if t:
            return t
    return next((s for s in gut if _endung(s) in endungen), None) or next((s for s, _ in k if _endung(s) == ""), None)


def _csv_lesen(pfad):
    try:
        return {z["isin"]: z for z in pd.read_csv(pfad, dtype=str).fillna("").to_dict("records")}
    except (OSError, ValueError, KeyError):
        return {}


def _csv_schreiben(pfad, karte):
    pd.DataFrame(list(karte.values())).to_csv(pfad, index=False, encoding="utf-8")


def _suche(isin):
    """Treffer der Yahoo-Suche; None, wenn Yahoo nicht antwortet."""
    for versuch in range(3):
        try:
            return yf.Search(isin, max_results=15).quotes
        except Exception:
            time.sleep(3 + 5 * versuch)
    return None


def aktien(endungen):
    """aktien_eigene.csv -> (Tabelle wie tickers.csv, {Kürzel: ISIN}, {Kürzel: WKN}, {Kürzel: Währung})."""
    leer = pd.DataFrame(columns=["ticker", "name", "region", "immer"])
    if not AKTIEN.exists():
        return leer, {}, {}, {}
    eintraege = list(_csv_lesen(AKTIEN).values())
    if not eintraege:
        return leer, {}, {}, {}
    from etf_recherche import xetra_liste
    xetra, cache = xetra_liste(), _csv_lesen(CACHE)
    zeilen, isins, wkns, waehrungen = [], {}, {}, {}
    for e in eintraege:
        i = e["isin"].strip().upper()
        if not isin_modul.gueltig(i):
            STATUS[i] = [None, e.get("name") or i, "Die ISIN ist ungültig."]
            continue
        c = cache.get(i)
        if not c:
            quotes = _suche(i)
            t = waehle(i, quotes or [], xetra.get(i), endungen)
            if not t:
                STATUS[i] = [None, e.get("name") or i, "Yahoo kennt diese ISIN nicht." if quotes is not None
                             else "Yahoo war nicht erreichbar, der nächste Lauf versucht es erneut."]
                continue
            try:
                info = yf.Ticker(t).info or {}
            except Exception:
                info = {}
            c = {"isin": i, "kuerzel": t, "name": info.get("longName") or info.get("shortName") or "",
                 "waehrung": info.get("currency") or ""}
            if quotes is not None and c["name"]:   # nur vollständige Ergebnisse merken
                cache[i] = c
        t, name = c["kuerzel"], c["name"] or e.get("name") or c["kuerzel"]
        zeilen.append({"ticker": t, "name": name, "region": LAENDER.get(i[:2], ("Sonstige", []))[0], "immer": "ja"})
        isins[t] = i
        if e.get("wkn"):
            wkns[t] = e["wkn"].strip().upper()
        if c["waehrung"]:
            waehrungen[t] = c["waehrung"]
        STATUS[i] = [t, name, ""]
    if cache:
        _csv_schreiben(CACHE, cache)
    print(f"Eigene Aktien: {len(zeilen)} von {len(eintraege)} zugeordnet.")
    return pd.DataFrame(zeilen, columns=leer.columns), isins, wkns, waehrungen


def etf_profil(isin):
    """Name, Kosten, Größe usw. von justETF; jede Seite wird nur einmal gelesen."""
    cache = _csv_lesen(PROFILE)
    if isin not in cache:
        from etf_recherche import profil
        try:
            p = {k: "" if v is None else str(v) for k, v in profil(isin).items()}
        except Exception as e:
            print(f"Eigener ETF {isin}: justETF-Profil nicht lesbar ({e})")
            return {}
        if not p.get("ter"):   # keine echte Profilseite
            return {}
        cache[isin] = {"isin": isin, **p}
        _csv_schreiben(PROFILE, cache)
    return cache[isin]


def ohne_kurse(vorhanden, gruende):
    """Zugeordnete Werte, die es trotzdem nicht in den Screener geschafft haben, mit Grund versehen."""
    for s in STATUS.values():
        if s[0] and s[0] not in vorhanden:
            s[2] = "Keine brauchbaren Kurse bei Yahoo" + (f": {gruende[s[0]]}." if s[0] in gruende else ".")


def dateien_schreiben():
    """werte.json und eigene.json für die Seite."""
    from etf_recherche import XETRA_WERTE
    werte = list(XETRA_WERTE)
    if werte:
        with VERZEICHNIS.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows(werte)
    elif VERZEICHNIS.exists():
        with VERZEICHNIS.open(encoding="utf-8", newline="") as f:
            werte = list(csv.reader(f))
    (ORDNER / "werte.json").write_text(json.dumps(werte, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (ORDNER / "eigene.json").write_text(json.dumps(STATUS, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Verzeichnis zum Hinzufügen: {len(werte)} Werte, davon {sum(w[3] == 'E' for w in werte)} ETFs/ETCs.")


def einsetzen(screener_teil, art):
    """Feld „Wert hinzufügen“ direkt unter die Überschrift des Screeners setzen."""
    return screener_teil.replace("</h2>", "</h2>" + BOX.replace("__ART__", art), 1)


def skript():
    return (SKRIPT.replace("__REPO__", json.dumps(REPO))
            .replace("__STATUS__", json.dumps(STATUS, ensure_ascii=False).replace("</", "<\\/")))


BOX = r"""
<fieldset class="eig" data-art="__ART__"><legend>Wert hinzufügen</legend>
<form class="leiste" style="margin-top:0"><input class="eig-ein" placeholder="WKN oder ISIN" aria-label="WKN oder ISIN" autocomplete="off" autocapitalize="characters" spellcheck="false" maxlength="20">
<button type="submit">Hinzufügen</button></form>
<form class="leiste eig-key" hidden><label>GitHub-Schlüssel, einmal je Gerät: <input class="eig-token" type="password" placeholder="github_pat_…" autocomplete="off"></label>
<button type="submit">Speichern und hinzufügen</button></form>
<p class="eig-info" role="status" hidden></p>
<div class="eig-liste"></div>
</fieldset>
"""

SKRIPT = r"""
<style>
.eig .eig-ein{width:190px;max-width:100%;box-sizing:border-box}
.eig .eig-token{width:220px;max-width:100%;box-sizing:border-box}
.eig [hidden]{display:none!important}
.eig .eig-info{margin:8px 0;padding:8px 12px;border-radius:8px;background:#e3f0f0}
.eig .eig-info.gut{background:#e8f5e9}.eig .eig-info.schlecht{background:#fdecea}
.eig .eig-liste{display:flex;flex-wrap:wrap;gap:6px;font-size:13px}
.eig .eig-wert{display:inline-flex;align-items:center;gap:6px;border:1px solid #d5dee5;border-radius:8px;padding:3px 4px 3px 10px;max-width:100%;box-sizing:border-box}
.eig .eig-wert.warn{background:#fff6d6;border-color:#ecd08e}
.eig .eig-wert small{color:#52657a}
body section .eig .eig-wert button{border:0!important;background:none!important;padding:2px 8px!important;font-size:16px!important;line-height:1.2}
</style>
<script>
(function () {
var API = 'https://api.github.com/repos/' + __REPO__ + '/contents/', TKEY = 'radar_gh_token', STATUS = __STATUS__;
var DATEI = { aktie: 'aktien_eigene.csv', etf: 'etf_eigene.csv' }, LISTE = { aktie: null, etf: null };
var WERTE = null, KETTE = Promise.resolve(), OFFEN = {}, WEG = {}, TIMER = null, SCHLUESSEL = '';
var boxen = {}; document.querySelectorAll('.eig').forEach(function (b) { boxen[b.dataset.art] = b; });
function $(art, k) { return boxen[art].querySelector('.eig-' + k); }
function token() { try { return localStorage.getItem(TKEY) || SCHLUESSEL; } catch (e) { return SCHLUESSEL; } }
function normal(s) { return String(s || '').replace(/[\s-]/g, '').toUpperCase(); }
function isinOk(s) {   // Aufbau und Prüfziffer
  if (!/^[A-Z]{2}[A-Z0-9]{9}\d$/.test(s)) return false;
  var z = s.slice(0, 11).split('').map(function (c) { return parseInt(c, 36); }).join(''), sum = 0;
  z.split('').reverse().forEach(function (c, i) { var n = +c * (i % 2 ? 1 : 2); sum += n > 9 ? n - 9 : n; });
  return (10 - sum % 10) % 10 === +s[11];
}
function wknForm(s) { return /^[A-Z0-9]{6}$/.test(s) && /\d/.test(s); }
function fehler(text, art) { var e = new Error(text); e.klar = true; e.art = art; return e; }
function info(art, text, farbe, neuLaden) {
  var p = $(art, 'info'); p.hidden = !text; p.className = 'eig-info ' + (farbe || ''); p.textContent = text || '';
  if (neuLaden) { var b = document.createElement('button'); b.type = 'button'; b.textContent = 'Seite neu laden'; b.style.marginLeft = '8px'; b.onclick = function () { location.reload(); }; p.appendChild(b); }
}

// ---------- CSV ----------
function felder(z) {
  var out = [], f = '', q = false;
  for (var i = 0; i < z.length; i++) {
    var c = z[i];
    if (q) { if (c === '"') { if (z[i + 1] === '"') { f += '"'; i++; } else q = false; } else f += c; }
    else if (c === '"') q = true; else if (c === ',') { out.push(f); f = ''; } else f += c;
  }
  out.push(f); return out;
}
function feld(s) { s = String(s == null ? '' : s).replace(/[\r\n]+/g, ' '); return /[",]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; }
function lesen(text) {
  var z = text.replace(/^\uFEFF/, '').split(/\r?\n/).filter(function (x) { return x.trim(); }), kopf = felder(z[0] || '');
  return z.slice(1).map(function (x) { var f = felder(x), o = {}; kopf.forEach(function (k, i) { o[k] = f[i] || ''; }); o.isin = normal(o.isin); return o; }).filter(function (o) { return o.isin; });
}
function zeileDazu(text, w) {
  var kopf = felder(text.replace(/^\uFEFF/, '').split(/\r?\n/)[0]);
  return text.replace(/\s*$/, '\n') + kopf.map(function (k) { return feld(w[k]); }).join(',') + '\n';
}
function zeileWeg(text, isin) { return text.split('\n').filter(function (z, i) { return !i || normal(felder(z.replace(/\r$/, ''))[0]) !== isin; }).join('\n'); }

// ---------- GitHub ----------
function b64(s) { return btoa(unescape(encodeURIComponent(s))); }
function unb64(s) { return decodeURIComponent(escape(atob(s.replace(/\n/g, '')))); }
function kopfzeilen() { var h = { Accept: 'application/vnd.github+json' }, t = token(); if (t) h.Authorization = 'Bearer ' + t; return h; }
function pruefen(r) {
  if (r.ok) return r.json();
  if (r.status === 401 || (r.status === 403 && token()) || (r.status === 404 && token())) { var e = fehler('GitHub lehnt den Schlüssel ab (' + r.status + '). Er ist vielleicht abgelaufen oder darf nicht schreiben (nötig: „Contents: Read and write“).'); e.schluessel = true; throw e; }
  throw fehler('GitHub antwortet nicht wie erwartet (HTTP ' + r.status + '). Es wurde nichts gespeichert.');
}
function holen(art) {
  return fetch(API + DATEI[art] + '?ref=main&t=' + Date.now(), { headers: kopfzeilen(), cache: 'no-store' }).then(pruefen)
    .then(function (j) { var t = unb64(j.content); LISTE[art] = lesen(t); return { text: t, sha: j.sha }; });
}
function aendern(art, fn, meldung, versuch) {   // holen, ändern, schreiben; bei gleichzeitiger Änderung noch einmal
  return holen(art).then(function (d) {
    var neu = fn(d.text); if (neu === null || neu === d.text) return false;
    return fetch(API + DATEI[art], { method: 'PUT', headers: Object.assign(kopfzeilen(), { 'Content-Type': 'application/json' }),
      body: JSON.stringify({ message: meldung, content: b64(neu), sha: d.sha, branch: 'main' }) }).then(function (r) {
      if ((r.status === 409 || r.status === 422) && (versuch || 0) < 3) return new Promise(function (ok) { setTimeout(ok, 700); }).then(function () { return aendern(art, fn, meldung, (versuch || 0) + 1); });
      return pruefen(r).then(function () { LISTE[art] = lesen(neu); return true; });
    });
  });
}
function reihe(fn) { var p = KETTE.then(fn); KETTE = p.catch(function () {}); return p; }

// ---------- Eingabe zuordnen ----------
function verzeichnis() {
  if (!WERTE) WERTE = fetch('werte.json', { cache: 'no-cache' }).then(function (r) { if (!r.ok) throw 0; return r.json(); }).catch(function () { WERTE = null; return []; });
  return WERTE;
}
function zuordnen(v, art) {
  var s = normal(v);
  if (s.length === 12 && !isinOk(s)) return Promise.reject(fehler('Diese ISIN stimmt nicht, die Prüfziffer passt nicht. Bitte auf Tippfehler prüfen.'));
  if (s.length !== 12 && !wknForm(s)) return Promise.reject(fehler('Bitte eine WKN (6 Zeichen) oder ISIN (12 Zeichen) eingeben.'));
  var da = Object.keys(window.RADAR_ISIN || {}).filter(function (t) { return RADAR_ISIN[t] === s || (s.length === 6 && ((window.RADAR_WKN || {})[t] === s || RADAR_ISIN[t].slice(0, 11) === 'DE000' + s)); })[0];
  if (da && !WEG[RADAR_ISIN[da]]) { var k = (window.RADAR_KURSE || {})[da]; return Promise.resolve({ da: da, name: (k && k.n) || (window.RADAR_NAMEN || {})[da] || da, art: k && k.t === 'ETF' ? 'etf' : 'aktie' }); }
  return verzeichnis().then(function (w) {
    var z = w.filter(function (x) { return x[0] === s || x[1] === s; })[0];
    if (z) return { isin: z[0], wkn: z[1], name: z[2], art: z[3] === 'E' ? 'etf' : 'aktie' };
    if (s.length === 6) throw fehler(w.length ? 'Diese WKN steht nicht im Verzeichnis der Deutschen Börse. Bitte stattdessen die ISIN eingeben.' : 'Das WKN-Verzeichnis ist gerade nicht erreichbar. Bitte stattdessen die ISIN eingeben.');
    return { isin: s, wkn: '', name: '', art: art, unbekannt: true };
  });
}
function hinzu(v, art) {
  info(art, 'Suche ' + normal(v) + ' …');
  return zuordnen(v, art).then(function (w) {
    if (w.da) { info(art, w.name + ' ist schon im ' + (w.art === 'etf' ? 'ETF-Screener' : 'Aktien-Screener') + '.', 'gut'); return true; }
    if (!token()) { schluesselZeigen(art, v); info(art, 'Zum Speichern fehlt auf diesem Gerät noch dein GitHub-Schlüssel. Es ist derselbe wie bei den Musterdepots.'); return false; }
    info(art, 'Speichere ' + (w.name || w.isin) + ' …');
    return reihe(function () {
      return aendern(w.art, function (t) { return lesen(t).some(function (o) { return o.isin === w.isin; }) ? null : zeileDazu(t, w.art === 'etf' ? { isin: w.isin } : w); },
        (w.art === 'etf' ? 'ETF ' : 'Aktie ') + w.isin + ' hinzugefügt');
    }).then(function (neu) {
      var n = w.name || w.isin, s = STATUS[w.isin];
      if (!neu) { info(art, n + ' ist schon gespeichert.' + (s && s[2] ? ' ' + s[2] : ''), s && s[2] ? 'schlecht' : 'gut'); zeichnen(w.art); return true; }
      delete STATUS[w.isin]; delete WEG[w.isin]; OFFEN[w.isin] = { name: n, art: art }; zeichnen(w.art);
      info(art, '✓ ' + n + ' ist gespeichert' + (w.art !== art ? ' und kommt in den ' + (w.art === 'etf' ? 'ETF-Screener' : 'Aktien-Screener') : '') +
        '. Die Kurse sind in etwa 3 Minuten da.' + (w.unbekannt ? ' Der Wert steht nicht im Verzeichnis der Deutschen Börse, deshalb wird er bei Yahoo gesucht.' : ''), 'gut');
      warten(Date.now()); return true;
    });
  }).catch(function (e) {
    info(art, e.klar ? e.message : 'Keine Verbindung zu GitHub. Es wurde nichts gespeichert, bitte später noch einmal versuchen.', 'schlecht');
    if (e.schluessel) schluesselZeigen(art, v);
    return false;
  });
}
function entfernen(isin, name, art) {
  if (!token()) { info(art, 'Zum Entfernen fehlt auf diesem Gerät noch dein GitHub-Schlüssel. Du kannst ihn im Reiter „Musterdepots“ eintragen.'); return; }
  if (!confirm(name + ' aus deinen eigenen Werten entfernen?')) return;
  info(art, 'Entferne ' + name + ' …');
  reihe(function () { return aendern(art, function (t) { return zeileWeg(t, isin); }, (art === 'etf' ? 'ETF ' : 'Aktie ') + isin + ' entfernt'); })
    .then(function () { delete OFFEN[isin]; WEG[isin] = 1; zeichnen(art); info(art, name + ' ist entfernt. Nach dem Neubau in etwa 3 Minuten ist der Wert auch aus der Tabelle verschwunden, falls er in keiner anderen Liste steht.', 'gut'); })
    .catch(function (e) { info(art, e.klar ? e.message : 'Keine Verbindung zu GitHub. Es wurde nichts geändert.', 'schlecht'); });
}
function schluesselZeigen(art, v) { var f = $(art, 'key'); f.hidden = false; f.dataset.wert = v; $(art, 'token').focus(); }

// ---------- Auf den Neubau warten ----------
function warten(seit) {
  clearTimeout(TIMER);
  TIMER = setTimeout(function () {
    fetch('eigene.json?t=' + Date.now(), { cache: 'no-store' }).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; }).then(function (s) {
      Object.keys(OFFEN).forEach(function (i) {
        if (!s[i]) return;
        var o = OFFEN[i]; delete OFFEN[i]; STATUS[i] = s[i];
        if (s[i][2]) info(o.art, o.name + ' konnte nicht aufgenommen werden. ' + s[i][2], 'schlecht');
        else info(o.art, '✓ ' + s[i][1] + ' ist jetzt im Screener.', 'gut', true);
      });
      zeichnen('aktie'); zeichnen('etf');
      if (!Object.keys(OFFEN).length) return;
      if (Date.now() - seit < 20 * 60000) warten(seit);
      else Object.keys(OFFEN).forEach(function (i) { info(OFFEN[i].art, 'Gespeichert, aber der Neubau dauert länger als sonst. Bitte die Seite später neu laden.'); });
    });
  }, 20000);
}

// ---------- Liste ----------
function zeichnen(art) {
  if (!boxen[art] || !LISTE[art]) return;
  var l = $(art, 'liste'); l.textContent = '';
  LISTE[art].forEach(function (o) {
    var s = STATUS[o.isin], name = (s && s[1]) || o.name || (OFFEN[o.isin] || {}).name || o.isin;
    var c = document.createElement('span'), m = document.createElement('small'), b = document.createElement('button');
    c.className = 'eig-wert' + (s && s[2] ? ' warn' : ''); c.title = o.isin;
    c.appendChild(document.createTextNode(name));
    m.textContent = s ? s[2] : 'kommt mit dem nächsten Neubau'; if (m.textContent) c.appendChild(m);
    b.type = 'button'; b.textContent = '×'; b.setAttribute('aria-label', name + ' entfernen'); b.onclick = function () { entfernen(o.isin, name, art); };
    c.appendChild(b); l.appendChild(c);
  });
}
Object.keys(boxen).forEach(function (art) {
  var f = boxen[art].querySelectorAll('form');
  f[0].onsubmit = function (ev) { ev.preventDefault(); var i = $(art, 'ein'); hinzu(i.value, art).then(function (ok) { if (ok) i.value = ''; }); };
  f[1].onsubmit = function (ev) {
    ev.preventDefault(); var t = $(art, 'token').value.trim(); if (!t) return;
    SCHLUESSEL = t; try { localStorage.setItem(TKEY, t); } catch (e) {}
    $(art, 'token').value = ''; f[1].hidden = true;
    hinzu(f[1].dataset.wert, art).then(function (ok) { if (ok) $(art, 'ein').value = ''; });
  };
  var o = new IntersectionObserver(function (e) { if (e.some(function (x) { return x.isIntersecting; })) { o.disconnect(); reihe(function () { return holen(art); }).then(function () { zeichnen(art); }).catch(function () {}); } });
  o.observe(boxen[art]);
});
// Suchfeld der Screener: nichts gefunden, sieht aber nach WKN oder ISIN aus
window.eigeneVorschlag = function (tbody, such) {
  var s = normal(such), art = tbody.closest('section').dataset.tab === 'etf' ? 'etf' : 'aktie';
  if (!boxen[art] || !(wknForm(s) || isinOk(s))) return;
  var tr = document.createElement('tr'), td = document.createElement('td'), b = document.createElement('button');
  td.colSpan = 30; td.className = 'l'; td.style.padding = '12px'; td.textContent = 'Noch nicht im Screener. ';
  b.type = 'button'; b.textContent = s + ' hinzufügen'; b.onclick = function () { boxen[art].scrollIntoView({ block: 'center' }); hinzu(s, art); };
  td.appendChild(b); tr.appendChild(td); tbody.appendChild(tr);
};
})();
</script>
"""
