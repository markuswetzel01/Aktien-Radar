# -*- coding: utf-8 -*-
"""
Reiter „Bewertung“: Gewinn, KGV, Umsatz und KUV je Geschäftsjahr, dazu heutiger Stand und Analystenschätzungen.

abruf() holt die Zahlen bei Yahoo (gespeichert im Fundamentaldaten-Cache, Schlüssel „_bw“), daten() ergänzt den
Kurs des laufenden Laufs und schreibt bewertung.json. Yahoo liefert die letzten vier Geschäftsjahre.
Fehlende Jahre und Werte bleiben leer, es wird nichts geschätzt oder aufgefüllt.
Alle Beträge stehen in der Bilanzwährung; Kurse werden mit dem Devisenkurs des jeweiligen Tages umgerechnet.
"""
import json
import math
import threading
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ORDNER = Path(__file__).resolve().parent
DATEI = ORDNER / "bewertung.json"
KLEIN = {"GBp": ("GBP", 100), "GBX": ("GBP", 100), "ZAc": ("ZAR", 100), "ILA": ("ILS", 100)}
FINANZ = "Financial Services"   # Umsatz bei Banken/Versicherern je Quelle anders abgegrenzt

_FX, _FX_SPERRE = {}, threading.Lock()


def _z(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _g(v):
    """Auf 6 gültige Stellen runden, hält die Datei klein."""
    return None if v is None else float(f"{v:.6g}")


def _ohne_zone(reihe):
    reihe = reihe.dropna()
    if reihe.index.tz is not None:
        reihe = reihe.set_axis(reihe.index.tz_localize(None))
    return reihe.set_axis(reihe.index.normalize())


def _eur_reihe(w):
    """Einheiten von w je 1 EUR, Tageskurse; einzelne Ausreißer bei Yahoo glättet der Median über 5 Tage."""
    with _FX_SPERRE:
        if w not in _FX:
            import yfinance as yf
            h = yf.Ticker(f"EUR{w}=X").history(period="11y", interval="1d")
            if h is None or h.empty:
                raise ValueError(f"kein Devisenkurs für {w}")
            _FX[w] = _ohne_zone(h["Close"]).rolling(5, center=True, min_periods=1).median()
        return _FX[w]


def umrechnen(kurse, von, nach):
    """Kursreihe von der Handels- in die Bilanzwährung, tagesgenau."""
    von, teiler = KLEIN.get(von, (von, 1))
    kurse = kurse / teiler
    if von == nach:
        return kurse
    for w, mal in ((von, False), (nach, True)):
        if w != "EUR":
            fx = _eur_reihe(w).reindex(kurse.index, method="ffill")
            kurse = kurse * fx if mal else kurse / fx
    return kurse.dropna()


def _jahr(datum):
    """Geschäftsjahr nach seinem Ende; Enden in den ersten Januartagen zählen zum Vorjahr."""
    return (pd.Timestamp(datum) - pd.Timedelta(days=10)).year


def jahre(bilanz, kurse, faktor=1):
    """Je Geschäftsjahr [Jahr, Ende, Gewinn je Aktie, Gewinn Mio., Umsatz Mio., Umsatz je Aktie, Kurs Ende, Kurs Ø].
    kurse: Tageskurse in Bilanzwährung (um Aktiensplits bereinigt) oder None. faktor: noch nicht bereinigter Split."""
    def wert(name, sp):
        return _z(bilanz.loc[name, sp]) if name in bilanz.index else None
    # „Operating Revenue“ ist oft anders abgegrenzt: nur nehmen, wenn es gar keinen Gesamtumsatz gibt, nie mischen
    gesamt = "Total Revenue" in bilanz.index and bilanz.loc["Total Revenue"].notna().any()
    umsatz_zeile = "Total Revenue" if gesamt else "Operating Revenue"
    aus = []
    for sp in sorted(bilanz.columns):
        umsatz = wert(umsatz_zeile, sp)
        gewinn = wert("Net Income Common Stockholders", sp)
        if gewinn is None:
            gewinn = wert("Net Income", sp)
        eps, stueck = wert("Diluted EPS", sp), wert("Diluted Average Shares", sp)
        if umsatz is None and eps is None:          # Yahoo führt oft ein fünftes, leeres Jahr
            continue
        if eps is None and gewinn is not None and stueck:
            eps = gewinn / stueck
        ende = pd.Timestamp(sp).normalize()
        k_ende = k_schnitt = None
        if kurse is not None and len(kurse):
            letzte = kurse[(kurse.index <= ende) & (kurse.index > ende - pd.Timedelta(days=10))]
            k_ende = float(letzte.iloc[-1]) if len(letzte) else None
            beginn = ende - pd.DateOffset(years=1)
            if kurse.index[0] <= beginn + pd.Timedelta(days=10) and kurse.index[-1] >= ende - pd.Timedelta(days=10):
                k_schnitt = float(kurse[(kurse.index > beginn) & (kurse.index <= ende)].mean())
        aus.append([_jahr(ende), ende.strftime("%Y-%m-%d"), _g(None if eps is None else eps / faktor),
                    _g(None if gewinn is None else gewinn / 1e6), _g(None if umsatz is None else umsatz / 1e6),
                    _g(umsatz / stueck / faktor if umsatz and stueck else None), _g(k_ende), _g(k_schnitt)])
    return aus


def split_faktor(splits, letztes_ende, heute_stueck, bilanz_stueck):
    """Split nach dem letzten Bilanzstichtag: Sind die Zahlen je Aktie bei Yahoo schon angepasst? Sonst der Faktor."""
    if splits is None or not len(splits) or not heute_stueck or not bilanz_stueck:
        return 1
    f = float(_ohne_zone(splits)[lambda s: s.index > pd.Timestamp(letztes_ende)].prod() or 1)
    if 0.8 < f < 1.25:
        return 1
    ist = math.log(heute_stueck / bilanz_stueck)
    return f if abs(ist - math.log(f)) < abs(ist) else 1


def _schaetzung(tk, art, feld):
    """{'0y': (Schätzung, Vorjahr in gleicher Abgrenzung, Analysten, Währung), '+1y': ...}"""
    try:
        t = getattr(tk, art)
    except Exception:
        return {}
    aus = {}
    for p in ("0y", "+1y"):
        if t is not None and len(t) and p in t.index:
            z = t.loc[p]
            if _z(z.get("avg")) is not None:
                aus[p] = (_z(z["avg"]), _z(z.get(feld)), int(_z(z.get("numberOfAnalysts")) or 0), z.get("currency"))
    return aus


def luecke(d, info):
    """Abruf war gestört: keine Zahlen zu den letzten 12 Monaten, oder erwartetes KGV vorhanden, aber keine Schätzungen."""
    return d["t"][0] is None and d["t"][1] is None or not d["s"] and _z(info.get("forwardPE")) is not None


def abruf(tk, info, h, streng=False):
    """h: Tageskurse (nicht um Dividenden, aber um Splits bereinigt) aus tk.history(auto_adjust=False).
    streng: bei Lücken durch einen gestörten Abruf abbrechen, statt sie wegzulassen."""
    bilanz = tk.income_stmt
    fw, hw = info.get("financialCurrency"), info.get("currency")
    if bilanz is None or bilanz.empty or not fw:
        return None
    try:
        kurse = umrechnen(_ohne_zone(h["Close"]), hw, fw) if h is not None and not h.empty else None
    except ValueError:
        kurse = None
    stueck = _z(info.get("impliedSharesOutstanding")) or _z(info.get("sharesOutstanding"))
    b_stueck = None
    if "Diluted Average Shares" in bilanz.index:
        reihe = bilanz.loc["Diluted Average Shares"].dropna().sort_index()
        b_stueck = float(reihe.iloc[-1]) if len(reihe) else None
    splits = h["Stock Splits"][h["Stock Splits"] > 0] if h is not None and "Stock Splits" in h else None
    liste = jahre(bilanz, kurse, split_faktor(splits, max(bilanz.columns), stueck, b_stueck))
    if not liste:
        return None
    # Stückzahl der Bilanz passt nicht zur gehandelten Aktie (z. B. Hinterlegungsscheine): keine Werte je Aktie
    f = split_faktor(splits, max(bilanz.columns), stueck, b_stueck)
    verhaeltnis = stueck / (b_stueck * f) if stueck and b_stueck else None
    passt = verhaeltnis is None or 0.6 < verhaeltnis < 1.67
    finanz = info.get("sector") == FINANZ
    gewinn, umsatz = _z(info.get("netIncomeToCommon")), _z(info.get("totalRevenue"))
    eps = _z(info.get("trailingEps"))               # steht in der Handelswährung
    if KLEIN.get(hw, (hw,))[0] != fw:
        eps = gewinn / stueck if gewinn is not None and stueck else None
    if finanz:
        umsatz = None
    e, u = _schaetzung(tk, "earnings_estimate", "yearAgoEps"), _schaetzung(tk, "revenue_estimate", "yearAgoRevenue")
    naechstes = _z(info.get("nextFiscalYearEnd"))
    sch = []
    if naechstes:
        j0 = _jahr(datetime.fromtimestamp(naechstes, timezone.utc).strftime("%Y-%m-%d"))
        for i, p in enumerate(("0y", "+1y")):
            ep = e.get(p) if e.get(p) and e[p][3] == fw else None
            up = u.get(p) if u.get(p) and u[p][3] == fw and not finanz else None
            if (ep or up) and j0 + i > liste[-1][0]:
                sch.append([j0 + i, _g(ep[0]) if ep else None, _g(ep[1]) if ep else None, ep[2] if ep else 0,
                            _g(up[0] / 1e6) if up else None, _g(up[1] / 1e6) if up and up[1] else None])
    # Umsatzschätzung nur, wenn ihr Vorjahr zur Bilanz passt (sonst andere Abgrenzung)
    if sch and sch[0][4] is not None:
        bezug = next((z[4] for z in liste if z[0] == sch[0][0] - 1), None)
        if not bezug or not sch[0][5] or abs(sch[0][5] / bezug - 1) > 0.1:
            for z in sch:
                z[4] = z[5] = None
    d = {"c": fw, "y": liste, "t": [_g(eps), _g(gewinn / 1e6 if gewinn is not None else None),
                                       _g(umsatz / 1e6 if umsatz else None), _g(umsatz / stueck if umsatz and stueck else None)],
            "s": sch, "a": _g(stueck / 1e6) if stueck else None, "p": int(passt), "b": int(finanz),
            "d": datetime.now().strftime("%Y-%m-%d")}
    if streng and luecke(d, info):
        raise ValueError("Schätzungen oder letzte 12 Monate fehlen")
    return d


def daten(df, roh, fx, waehrung_von):
    """roh: Ticker -> abruf(). Ergänzt „k“ (heutiger Kurs in Bilanzwährung) und „kd“ (Kursdatum)."""
    aus = {}
    for _, z in df.iterrows():
        d, w = roh.get(z["Ticker"]), waehrung_von(z["Ticker"])
        if not d:
            continue
        kurs = _z(z.get("Kurs"))
        k = kurs / fx[w] * fx[d["c"]] if kurs and fx.get(w) and fx.get(d["c"]) else None
        stand = z.get("Stand")
        aus[z["Ticker"]] = {**d, "n": z["Name"], "k": _g(k), "kd": str(stand) if stand is not None and not pd.isna(stand) else ""}
    return aus


def html(werte):
    """Schreibt bewertung.json und liefert den HTML-Abschnitt (nach TABS_TEIL einsetzen)."""
    DATEI.write_text(json.dumps(werte, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    print(f"Bewertung: {len(werte)} Aktien mit Geschäftszahlen.")
    liste = json.dumps([[t, d["n"]] for t, d in sorted(werte.items(), key=lambda x: x[1]["n"].lower())],
                       ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return TEIL.replace("__LISTE__", liste)


TEIL = (ORDNER / "bewertung_teil.html").read_text(encoding="utf-8")
