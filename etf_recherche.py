# -*- coding: utf-8 -*-
"""
Einmalige Recherche für den ETF-Screener (manuell starten: GitHub > Actions >
"ETF-Liste recherchieren" > Run workflow).

Liest je Thema die Vergleichstabelle der justETF-Ratgeberseite (Name, ISIN, Größe,
Kosten, Ausschüttung, Replikation), sucht das Xetra-Kürzel bei Yahoo, rechnet die
Rendite selbst nach und schreibt pro Thema die besten 5 nach 3-Jahres-Rendite in
etf_liste.csv. Themen mit zu wenig 3-Jahres-Historie werden mit der 1-Jahres-Rendite
aufgefüllt (Spalte "basis").

Kein Dauerbetrieb: Der wöchentliche Radar-Lauf nutzt nur die fertige etf_liste.csv.
"""
import re
import sys
import time
import urllib.request
from pathlib import Path

import pandas as pd
import yfinance as yf

from aktien_radar import _Tabellen
from wkn import normal

ORDNER = Path(__file__).resolve().parent
ZIEL = ORDNER / "etf_liste.csv"
URL = "https://www.justetf.com/en-de/how-to/{}.html"

TOP = 5                  # ETFs je Thema
MIN_GROESSE_MIO = 50     # kleinere Fonds werden nicht berücksichtigt
KANDIDATEN = 20          # je Thema die größten N Fonds prüfen

THEMEN = [  # (Bereich, Thema, justETF-Seite)
    ("Regionen", "Welt", "invest-worldwide"),
    ("Regionen", "USA", "invest-in-us"),
    ("Regionen", "Europa", "invest-in-europe"),
    ("Regionen", "Deutschland", "invest-in-germany"),
    ("Regionen", "Schwellenländer", "invest-in-emerging-markets"),
    ("Regionen", "Japan", "invest-in-japan"),
    ("Regionen", "Asien-Pazifik", "invest-in-asia-pacific"),
    ("Faktoren", "Momentum", "invest-in-momentum-etfs"),
    ("Faktoren", "Value", "invest-in-value-etfs"),
    ("Faktoren", "Quality", "invest-in-quality-etfs"),
    ("Faktoren", "Min. Volatility", "invest-in-low-volatility-etfs"),
    ("Faktoren", "Small Caps", "invest-in-size-factor-etfs"),
    ("Branchen", "Technologie", "invest-in-information-technology"),
    ("Branchen", "Gesundheit", "invest-in-health-care"),
    ("Branchen", "Finanzen", "invest-in-financials"),
    ("Branchen", "Industrie", "invest-in-industrials"),
    ("Branchen", "Energie", "invest-in-energy"),
    ("Branchen", "Basiskonsum", "invest-in-consumer-staples"),
    ("Themen", "Verteidigung", "invest-in-defense"),
    ("Themen", "Medizin/Biotech", "invest-in-biotech"),
    ("Themen", "Saubere Energie", "invest-in-clean-energy"),
    ("Themen", "Wasser", "invest-in-water"),
    ("Themen", "Klimawandel", "invest-in-climate-change"),
    ("Themen", "Halbleiter", "invest-in-semiconductors"),
    ("Themen", "Künstliche Intelligenz", "invest-in-artificial-intelligence"),
    ("Themen", "Robotik", "invest-in-robotics"),
    ("Themen", "Cybersecurity", "invest-in-cyber-security"),
    ("Themen", "Uran", "invest-in-uranium"),
    ("Geldmarkt & Rohstoffe", "Geldmarkt", "invest-in-moneymarket"),
    ("Geldmarkt & Rohstoffe", "Gold", "gold-etfs"),
    ("Geldmarkt & Rohstoffe", "Rohstoffe breit", "invest-in-commodities"),
]

ISIN = re.compile(r"([A-Z]{2}[A-Z0-9]{9}[0-9])\s*$")   # steht am Ende der Namenszelle


def zahl(text):
    m = re.search(r"-?[\d,]*\.?\d+", (text or "").replace("\u2212", "-"))
    return float(m.group().replace(",", "")) if m else None


def tabelle_lesen(html):
    """Alle Zeilen aus Tabellen mit ISIN-Spalte: dict je ETF."""
    p = _Tabellen()
    p.feed(html)
    etfs = {}
    for tab in p.tabellen:
        if etfs:          # nur die erste (Haupt-)Tabelle; weitere sind verwandte Themen
            break
        z = tab["zeilen"]
        if len(z) < 2:
            continue
        kopf = [c.lower() for c in z[0]]
        if not any("isin" in c for c in kopf) or not any(c.startswith("ter") for c in kopf):
            continue
        def spalte(*worte):
            return next((i for i, c in enumerate(kopf) if any(w in c for w in worte)), None)
        i_name, i_gr, i_ter = spalte("isin"), spalte("fund size"), spalte("ter")
        i_auf, i_aus, i_rep = spalte("inception"), spalte("use of profits"), spalte("replication")
        for r in z[1:]:
            if len(r) != len(kopf):
                continue
            m = ISIN.search(r[i_name])
            if not m:
                continue
            isin = m.group(1)
            etfs[isin] = {
                "isin": isin,
                "name": re.sub(r"\s+", " ", r[i_name][:m.start()]).strip(),
                "groesse_mio": zahl(r[i_gr]) if i_gr is not None else None,
                "ter": zahl(r[i_ter]),
                "auflage": r[i_auf].strip() if i_auf is not None else "",
                "ausschuettung": {"Accumulating": "thesaurierend", "Distributing": "ausschüttend"}.get(
                    r[i_aus].strip(), r[i_aus].strip()) if i_aus is not None else "",
                "replikation": r[i_rep].strip() if i_rep is not None else "",
            }
    return list(etfs.values())


XETRA_CSV = ("https://www.cashmarket.deutsche-boerse.com/resource/blob/1528/"
             "1888af041dd4a52c39a50dce92e32bf6/data/t7-xetr-allTradableInstruments.csv")


XETRA_WKN = {}   # ISIN -> WKN, wird von xetra_liste() gefüllt
XETRA_WERTE = []   # [ISIN, WKN, Name, "A"ktie oder "E"TF/ETC/ETN], wird von xetra_liste() gefüllt


def xetra_liste():
    """ISIN -> Xetra-Kürzel (Mnemonic) aus der offiziellen Instrumentenliste der Deutschen Börse."""
    try:
        req = urllib.request.Request(XETRA_CSV, headers={"User-Agent": "Mozilla/5.0 (Aktien-Radar, privat)"})
        zeilen = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace").splitlines()
        kopf_i = next(i for i, z in enumerate(zeilen) if "ISIN" in z and "Mnemonic" in z)
        kopf = [k.strip() for k in zeilen[kopf_i].split(";")]
        i_isin, i_mn = kopf.index("ISIN"), kopf.index("Mnemonic")
        i_cur = next((i for i, k in enumerate(kopf) if "Currency" in k), None)
        i_wkn = kopf.index("WKN") if "WKN" in kopf else None
        i_name = kopf.index("Instrument") if "Instrument" in kopf else None
        i_typ = kopf.index("Instrument Type") if "Instrument Type" in kopf else None
        karte, werte = {}, {}
        for z in zeilen[kopf_i + 1:]:
            f = z.split(";")
            if len(f) <= max(i_isin, i_mn) or not f[i_mn].strip():
                continue
            if i_wkn is not None and len(f) > i_wkn and f[i_wkn].strip():
                XETRA_WKN[f[i_isin].strip()] = f[i_wkn].strip()
            eur = i_cur is not None and len(f) > i_cur and f[i_cur].strip() == "EUR"
            if f[i_isin] not in karte or eur:
                karte[f[i_isin].strip()] = f[i_mn].strip()
            typ = f[i_typ].strip().upper() if i_typ is not None and len(f) > i_typ else ""
            if typ in ("CS", "ETF", "ETC", "ETN") and i_name is not None:
                i = f[i_isin].strip()
                werte[i] = [i, normal(XETRA_WKN.get(i)), f[i_name].strip(), "A" if typ == "CS" else "E"]
        XETRA_WERTE[:] = werte.values()
        print(f"Xetra-Liste: {len(karte)} Instrumente.")
        return karte
    except Exception as e:
        print(f"Xetra-Liste nicht abrufbar ({e}); suche Kürzel nur über Yahoo.")
        return {}


def xetra_kuerzel(isin):
    """Yahoo-Kürzel an Xetra (.DE) zur ISIN über die Yahoo-Suche, sonst None."""
    for versuch in range(3):
        try:
            quotes = yf.Search(isin, max_results=15).quotes
            de = [q["symbol"] for q in quotes if q.get("symbol", "").endswith(".DE")]
            return de[0] if de else None
        except Exception:
            time.sleep(5 + 10 * versuch)
    return None


def renditen(tickers):
    daten = yf.download(tickers, period="4y", interval="1d", auto_adjust=True,
                        progress=False, threads=True, group_by="column")
    kurs = daten["Close"] if isinstance(daten.columns, pd.MultiIndex) else daten[["Close"]].set_axis(tickers, axis=1)
    out = {}
    for t in tickers:
        k = kurs[t].dropna() if t in kurs.columns else pd.Series(dtype=float)
        if len(k) < 200:
            continue
        ende = k.index[-1]
        def r(jahre):
            start = k[k.index <= ende - pd.DateOffset(years=jahre)]
            # Historie muss wirklich so weit zurückreichen (max. 10 Tage Lücke)
            if start.empty or (ende - pd.DateOffset(years=jahre) - start.index[-1]).days > 10:
                return None
            return (float(k.iloc[-1]) / float(start.iloc[-1]) - 1) * 100
        out[t] = (r(3), r(1))
    return out


EIGENE = ORDNER / "etf_eigene.csv"
EIGENE_SPALTEN = ["isin", "thema", "name", "ter", "groesse_mio", "ausschuettung", "replikation"]
PROFIL = "https://www.justetf.com/en-de/etf-profile.html?isin={}"


def lesen(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Accept-Language": "en-US,en;q=0.9"})
    return urllib.request.urlopen(req, timeout=40).read().decode("utf-8")


def profil(isin):
    """Name, TER, Größe, Ausschüttung, Replikation von der justETF-Profilseite."""
    html = lesen(PROFIL.format(isin))
    p = _Tabellen()
    p.feed(html)
    daten = {}
    for tab in p.tabellen:
        for r in tab["zeilen"]:
            if len(r) == 2:
                daten.setdefault(r[0].strip().lower(), r[1].strip())
    titel = re.search(r"<title>\s*([^|<]+?)\s*\|", html)
    rep = daten.get("replication", "")
    rep = re.search(r"\(([^)]+)\)", rep).group(1) if "(" in rep else rep
    aus = daten.get("distribution policy", "")
    return {
        "name": titel.group(1).strip() if titel else "",
        "ter": zahl(daten.get("total expense ratio")),
        "groesse_mio": zahl(daten.get("fund size")),
        "ausschuettung": {"Accumulating": "thesaurierend", "Distributing": "ausschüttend"}.get(aus, aus),
        "replikation": rep,
    }


def eigene_ergaenzen():
    """Fehlende Angaben in etf_eigene.csv von justETF nachtragen; eigene Einträge bleiben."""
    if not EIGENE.exists():
        return
    df = pd.read_csv(EIGENE, dtype=str).fillna("")
    for s in EIGENE_SPALTEN:
        if s not in df.columns:
            df[s] = ""
    geaendert = 0
    for i, z in df.iterrows():
        isin = z["isin"].strip().upper()
        luecken = [s for s in ["name", "ter", "groesse_mio", "ausschuettung", "replikation"] if not z[s].strip()]
        if not isin or not luecken:
            continue
        try:
            werte = profil(isin)
        except Exception as e:
            print(f"Eigener ETF {isin}: justETF-Profil nicht lesbar ({e})")
            continue
        for s in luecken:
            if werte.get(s) not in (None, ""):
                df.at[i, s] = str(werte[s])
                geaendert += 1
        print(f"Eigener ETF {isin}: ergänzt {', '.join(s for s in luecken if df.at[i, s])}")
        time.sleep(1)
    df[EIGENE_SPALTEN + [c for c in df.columns if c not in EIGENE_SPALTEN]].to_csv(EIGENE, index=False, encoding="utf-8")
    print(f"Eigene ETFs: {geaendert} Angaben ergänzt.")


def kern(name):
    """Name ohne Anteilsklasse, um Acc/Dist desselben Fonds nicht doppelt zu nehmen."""
    weg = r"\b(acc|dist|accumulating|distributing|inc|income|1c|1d|2c|a|d|c|usd|eur|gbp|unhedged|hedged|dr|ucits|etf)\b"
    return re.sub(r"[\s()\-]+", " ", re.sub(weg, " ", name.lower())).strip()


def main():
    eigene_ergaenzen()
    if "--nur-eigene" in sys.argv:
        return
    zeilen = []
    xetra = xetra_liste()
    for bereich, thema, seite in THEMEN:
        try:
            etfs = tabelle_lesen(lesen(URL.format(seite)))
        except Exception as e:
            print(f"{thema}: Seite nicht lesbar ({e})")
            continue
        gross = sorted([e for e in etfs if (e["groesse_mio"] or 0) >= MIN_GROESSE_MIO],
                       key=lambda e: -e["groesse_mio"])[:KANDIDATEN]
        for e in gross:
            if e["isin"] in xetra:
                e["ticker"] = xetra[e["isin"]] + ".DE"
            else:
                e["ticker"] = xetra_kuerzel(e["isin"])
                time.sleep(0.5)
        mit = [e for e in gross if e["ticker"]]
        rend = renditen([e["ticker"] for e in mit]) if mit else {}
        for e in mit:
            e["r3j"], e["r1j"] = rend.get(e["ticker"], (None, None))
        drei = sorted([e for e in mit if e["r3j"] is not None], key=lambda e: -e["r3j"])
        eins = sorted([e for e in mit if e["r3j"] is None and e["r1j"] is not None], key=lambda e: -e["r1j"])
        gewaehlt, kerne = [], set()
        for e, basis in [(e, "3 Jahre") for e in drei] + [(e, "1 Jahr") for e in eins]:
            if len(gewaehlt) >= TOP or kern(e["name"]) in kerne:
                continue
            kerne.add(kern(e["name"]))
            gewaehlt.append({**e, "bereich": bereich, "thema": thema, "basis": basis})
        print(f"{thema}: {len(etfs)} ETFs auf der Seite, {len(gross)} ab {MIN_GROESSE_MIO} Mio. €, "
              f"{len(mit)} an Xetra, {len(drei)} mit 3 Jahren Historie -> {len(gewaehlt)} gewählt")
        zeilen += gewaehlt
    if not zeilen:
        sys.exit("Keine ETFs gefunden.")
    df = pd.DataFrame(zeilen)[["bereich", "thema", "isin", "ticker", "name", "ter", "groesse_mio",
                               "ausschuettung", "replikation", "auflage", "r3j", "r1j", "basis"]]
    df["r3j"] = df["r3j"].round(1)
    df["r1j"] = df["r1j"].round(1)
    df.to_csv(ZIEL, index=False, encoding="utf-8")
    print("===ETF_LISTE_ANFANG===")
    print(ZIEL.read_text(encoding="utf-8"))
    print("===ETF_LISTE_ENDE===")


if __name__ == "__main__":
    main()
