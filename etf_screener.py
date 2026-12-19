# -*- coding: utf-8 -*-
"""ETF-Screener: feste Liste aus etf_liste.csv (siehe etf_recherche.py), Kurse und Trend von Yahoo."""
from pathlib import Path

import pandas as pd
import yfinance as yf

import screener

ORDNER = Path(__file__).resolve().parent
LISTE = ORDNER / "etf_liste.csv"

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


def etf_html(rsl_tage=130, momentum_tage=20):
    if not LISTE.exists():
        print("ETF-Screener: etf_liste.csv fehlt (Recherche noch nicht gelaufen).")
        return ""
    liste = pd.read_csv(LISTE, dtype={"ticker": str, "isin": str})
    liste = liste[liste["ticker"].notna()]
    tickers = sorted(liste["ticker"].unique())
    daten = yf.download(tickers, period="4y", interval="1d", auto_adjust=True,
                        progress=False, threads=True, group_by="column")
    kurs, vol = daten["Close"], daten["Volume"]
    zeilen, fehlt = [], []
    for _, z in liste.iterrows():
        t = z["ticker"]
        k = kurs[t].dropna() if t in kurs.columns else pd.Series(dtype=float)
        if len(k) < rsl_tage:
            fehlt.append(t)
            continue
        letzter = float(k.iloc[-1])
        rsl = letzter / float(k.iloc[-rsl_tage:].mean())
        mom = letzter / float(k.iloc[-1 - momentum_tage])
        q = ("Aufwärtstrend" if rsl >= 1 and mom >= 1 else "Erholung" if mom >= 1
             else "Rücksetzer" if rsl >= 1 else "Abwärtstrend")
        u = (kurs[t] * vol[t]).dropna().iloc[-20:] if t in vol.columns else pd.Series(dtype=float)
        rep = REPLIKATION.get(str(z.get("replikation", "")).strip().lower(), str(z.get("replikation", "") or ""))
        info = ", ".join(x for x in [str(z.get("ausschuettung") or ""), rep] if x and x != "nan")
        zeilen.append({
            "Ticker": t, "Name": z["name"], "Region": z["bereich"], "Sektor": info,
            "Indizes": [z["thema"]], "Quadrant": q, "Liquide": True,
            "RSL": rsl, "Momentum": mom,
            "Abstand_200T": (letzter / float(k.iloc[-200:].mean()) - 1) * 100 if len(k) >= 200 else None,
            "Abstand_52W_Hoch": (letzter / float(k.iloc[-250:].max()) - 1) * 100,
            "R6M": _rendite(k, months=6), "R1J": _rendite(k, years=1), "R3J": _rendite(k, years=3),
            "TER": z.get("ter"), "Groesse": z.get("groesse_mio"),
            "Umsatz_Mio_EUR": float(u.median()) / 1e6 if len(u) else None,   # Xetra-Kurse sind in EUR
        })
    print(f"ETF-Screener: {len(zeilen)} ETFs ausgewertet" + (f", ohne Kurse: {', '.join(fehlt)}" if fehlt else "."))
    if not zeilen:
        return ""
    df = pd.DataFrame(zeilen)
    themen = list(dict.fromkeys(liste["thema"]))   # Reihenfolge wie in der Recherche
    return screener.screener_html(
        df, themen, spalten=SPALTEN, parameter=PARAMETER, p="etf", titel="ETF-Screener",
        anker="etf-screener", legende="Themen", ixkopf="Thema", textkopf="Ausschüttung, Replikation",
        liquide=False, sterne=False)
