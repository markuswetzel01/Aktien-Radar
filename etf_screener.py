# -*- coding: utf-8 -*-
"""ETF-Screener: feste Liste aus etf_liste.csv (siehe etf_recherche.py), Kurse und Trend von Yahoo."""
import re
from pathlib import Path

import pandas as pd
import yfinance as yf

import achsen
import chartanalyse
import eigene as eigene_werte
import ranking
import startseite
import screener
import topflop

ORDNER = Path(__file__).resolve().parent
LISTE = ORDNER / "etf_liste.csv"
EIGENE = ORDNER / "etf_eigene.csv"   # eigene ETFs: nur ISIN nötig, Rest optional
EIGENE_THEMA = "Eigene ETFs"
WELT = []      # Kursverlauf des Welt-ETF für die Startseite: [[ISO-Datum, Kurs], ...]
TOPFLOP = []   # [Ticker, Name, Woche, 3M, seit Start] für "Top & Flop"
ISIN = {}   # Ticker -> ISIN (für Analyse-Links)
RANKING = []  # Ergebnisse für den Reiter "Ranking"
CHART = []  # Zeilen für den Chart "ETFs einzeln"
SPUREN = {}  # Ticker -> [[RSL, Momentum, Kurs EUR], ...] wöchentlich, alt -> neu
SPUR_WOCHEN = 8


def kurzname(name):
    """Für Chart-Beschriftung: alles ab „UCITS ETF“ bzw. „ETF“ weglassen."""
    n = re.split(r"\s+UCITS\b|\s+ETF\b", str(name))[0].strip()
    return n or str(name)
KURSE = {}   # Ticker -> {"n": Name, "k": Kurs EUR, "t": "ETF"} für den Rechner

SPALTEN = [
    ("rsl", "RSL", "RSL", 3), ("mom", "Momentum", "Momentum 4W", 3),
    ("a200", "Abstand_200T", "vs. 200-Tage-Linie %", 1), ("h52", "Abstand_52W_Hoch", "vs. 52W-Hoch %", 1),
    ("r6m", "R6M", "Rendite 6M %", 1), ("r1j", "R1J", "Rendite 1J %", 1), ("r3j", "R3J", "Rendite 3J %", 1),
    ("ter", "TER", "Kosten TER %", 2), ("gr", "Groesse", "Fondsgröße Mio. €", 0),
    ("u", "Umsatz_Mio_EUR", "Umsatz Mio. €/Tag", 2),
]

PARAMETER = {
    "standard": "Alle",
    "vorlagen": {
        "Alle": {"indizes": [], "filter": {}},
        "Im Aufwärtstrend": {"indizes": [], "filter": {"rsl": {"min": 1.0}, "mom": {"min": 1.0}, "a200": {"min": 0}}},
        "Günstig und groß": {"indizes": [], "filter": {"ter": {"max": 0.3}, "gr": {"min": 500}}},
        "3 Jahre stark, Trend intakt": {"indizes": [], "luecken": True,
                                         "filter": {"r3j": {"min": 50}, "a200": {"min": 0}}},
    },
}

REPLIKATION = {"full replication": "physisch (voll)", "optimized sampling": "physisch (optimiert)",
               "optimised sampling": "physisch (optimiert)", "unfunded swap": "synthetisch",
               "funded swap": "synthetisch", "swap-based": "synthetisch",
               "physically backed": "physisch hinterlegt", "synthetic": "synthetisch"}


def _rendite(k, **versatz):
    ende = k.index[-1]
    start = k[k.index <= ende - pd.DateOffset(**versatz)]
    if start.empty or (ende - pd.DateOffset(**versatz) - start.index[-1]).days > 10:
        return None
    return (float(k.iloc[-1]) / float(start.iloc[-1]) - 1) * 100


def eigene_dazu(liste):
    """etf_eigene.csv einlesen: Xetra-Kürzel zur ISIN suchen, Thema 'Eigene ETFs' ergänzen."""
    if not EIGENE.exists():
        return liste
    eigene = pd.read_csv(EIGENE, dtype=str).fillna("")
    eigene = eigene[eigene["isin"].str.strip() != ""]
    if eigene.empty:
        return liste
    from etf_recherche import xetra_kuerzel, xetra_liste
    xetra, neu = xetra_liste(), []
    for _, e in eigene.iterrows():
        isin = e["isin"].strip().upper()
        thema = e.get("thema", "").strip()
        treffer = liste.index[liste["isin"] == isin]
        if len(treffer):   # steht schon in der Liste: nur als eigenen ETF markieren
            eigene_werte.STATUS[isin] = [liste.at[treffer[0], "ticker"], liste.at[treffer[0], "name"], ""]
            for i in treffer:
                liste.at[i, "themen"] = list(dict.fromkeys(liste.at[i, "themen"] + [EIGENE_THEMA]))
            continue
        ticker = xetra[isin] + ".DE" if isin in xetra else xetra_kuerzel(isin)
        if not ticker:
            print(f"Eigener ETF {isin}: kein Xetra-Kürzel gefunden, übersprungen.")
            eigene_werte.STATUS[isin] = [None, e.get("name", "").strip() or isin, "Kein Xetra-Kürzel gefunden."]
            continue
        if not e.get("name", "").strip() or not e.get("ter", "").strip():   # nur ISIN eingetragen: Rest von justETF
            e = {**e, **{k: v for k, v in eigene_werte.etf_profil(isin).items() if not e.get(k, "").strip()}}
        name = e.get("name", "").strip()
        if not name:
            try:
                info = yf.Ticker(ticker).info or {}
                name = info.get("longName") or info.get("shortName") or ticker
            except Exception:
                name = ticker
        eigene_werte.STATUS[isin] = [ticker, name, ""]
        neu.append({"bereich": "Eigene", "thema": thema or EIGENE_THEMA, "isin": isin, "ticker": ticker,
                    "name": name, "ter": pd.to_numeric(e.get("ter", ""), errors="coerce"),
                    "groesse_mio": pd.to_numeric(e.get("groesse_mio", ""), errors="coerce"),
                    "ausschuettung": e.get("ausschuettung", ""), "replikation": e.get("replikation", ""),
                    "themen": [EIGENE_THEMA] + ([thema] if thema else [])})
    print(f"Eigene ETFs: {len(eigene)} in etf_eigene.csv, {len(neu)} neu hinzugefügt.")
    return pd.concat([liste, pd.DataFrame(neu)], ignore_index=True) if neu else liste


def etf_html(rsl_tage=130, momentum_tage=20):
    if not LISTE.exists():
        print("ETF-Screener: etf_liste.csv fehlt (Recherche noch nicht gelaufen).")
        return ""
    liste = pd.read_csv(LISTE, dtype={"ticker": str, "isin": str})
    liste = liste[liste["ticker"].notna()]
    liste["themen"] = liste["thema"].apply(lambda t: [t])
    liste = eigene_dazu(liste)
    tickers = sorted(liste["ticker"].unique())
    daten = yf.download(tickers, period="4y", interval="1d", auto_adjust=True,
                        progress=False, threads=True, group_by="column")
    kurs, vol = daten["Close"], daten["Volume"]
    chartanalyse.merken(daten)
    zeilen, fehlt = [], []
    welt = kurs[startseite.WELT].dropna() if startseite.WELT in kurs.columns else None
    for _, z in liste.iterrows():
        t = z["ticker"]
        k = kurs[t].dropna() if t in kurs.columns else pd.Series(dtype=float)
        if len(k) <= momentum_tage:          # junge ETFs: RSL über die vorhandenen Tage, sobald 4 Wochen da sind
            fehlt.append(t + (f" (erst {len(k)} Kurse)" if len(k) else ""))
            continue
        letzter = float(k.iloc[-1])
        rsl = letzter / float(k.iloc[-rsl_tage:].mean())
        mom = letzter / float(k.iloc[-1 - momentum_tage])
        q = ("Aufwärtstrend" if rsl >= 1 and mom >= 1 else "Erholung" if mom >= 1
             else "Rücksetzer" if rsl >= 1 else "Abwärtstrend")
        u = (kurs[t] * vol[t]).dropna().iloc[-20:] if t in vol.columns else pd.Series(dtype=float)
        rep = REPLIKATION.get(str(z.get("replikation", "")).strip().lower(), str(z.get("replikation", "") or ""))
        info = ", ".join(x for x in [str(z.get("ausschuettung") or ""), rep] if x and x != "nan")
        KURSE[t] = {"n": z["name"], "k": round(letzter, 4), "t": "ETF"}
        if isinstance(z.get("isin"), str):
            ISIN[t] = z["isin"]
        if t == startseite.WELT and not WELT:
            WELT.extend([d.strftime("%Y-%m-%d"), round(float(w), 3)] for d, w in k.iloc[-520:].items())
        if not any(x[0] == t for x in TOPFLOP):
            TOPFLOP.append([t, z["name"]] + [None if v is None else round(v, 2) for v in topflop.renditen(k)])
        extra = achsen.tabelle(k, k, welt, rsl_tage)       # Xetra-Kurse sind in EUR
        spur = []
        for zurueck in range(SPUR_WOCHEN * 5, -1, -5):
            kk = k.iloc[:len(k) - zurueck]
            if len(kk) > max(rsl_tage, momentum_tage + 1):
                spur.append([round(float(kk.iloc[-1] / kk.iloc[-rsl_tage:].mean()), 4),
                             round(float(kk.iloc[-1] / kk.iloc[-1 - momentum_tage]), 4), round(float(kk.iloc[-1]), 2)]
                            + achsen.werte(extra, zurueck))
        SPUREN[t] = spur
        if not any(c["Ticker"] == t for c in CHART):
            thema = ", ".join(x for x in z["themen"] if x)
            CHART.append({"Ticker": t, "Name": kurzname(z["name"]), "Region": thema or "ETF",
                          "RSL": round(rsl, 4), "Momentum": round(mom, 4), "Quadrant": q,
                          "Umsatz_Mio_EUR": float(u.median()) / 1e6 if len(u) else None, "Kurs_EUR": round(letzter, 2)})
        vola, maxdd = ranking.risiko(k)
        zeilen.append({
            "Ticker": t, "Name": z["name"], "Region": z["bereich"], "Sektor": info,
            "Indizes": z["themen"], "Quadrant": q, "Liquide": True,
            "RSL": rsl, "Momentum": mom,
            "Abstand_200T": (letzter / float(k.iloc[-200:].mean()) - 1) * 100 if len(k) >= 200 else None,
            "Abstand_52W_Hoch": (letzter / float(k.iloc[-250:].max()) - 1) * 100,
            "R6M": _rendite(k, months=6), "R1J": _rendite(k, years=1), "R3J": _rendite(k, years=3),
            "Vola": vola, "MaxDD": maxdd,
            "TER": z.get("ter"), "Groesse": z.get("groesse_mio"),
            "Umsatz_Mio_EUR": float(u.median()) / 1e6 if len(u) else None,   # Xetra-Kurse sind in EUR
        })
    print(f"ETF-Screener: {len(zeilen)} ETFs ausgewertet" + (f", ohne Kurse: {', '.join(fehlt)}" if fehlt else "."))
    if not zeilen:
        return ""
    try:
        RANKING[:] = ranking.etfs(zeilen, EIGENE_THEMA)
    except Exception as e:   # Ranking darf den Screener nicht verhindern
        print(f"ETF-Ranking übersprungen: {e}")
    df = pd.DataFrame(zeilen)
    chartanalyse.fundamente(df, SPALTEN, typ="ETF")
    themen = list(dict.fromkeys(n for ts in liste["themen"] for n in ts if n != EIGENE_THEMA))
    if any(EIGENE_THEMA in ts for ts in liste["themen"]):
        themen = [EIGENE_THEMA] + themen
    return screener.screener_html(
        df, themen, spalten=SPALTEN, parameter=PARAMETER, p="etf", titel="ETF-Screener",
        anker="etf-screener", legende="Themen", ixkopf="Thema", textkopf="Ausschüttung, Replikation",
        liquide=False, sterne=False)
