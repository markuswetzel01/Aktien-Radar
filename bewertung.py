# -*- coding: utf-8 -*-
"""
Reiter „Bewertung“: Gewinn, KGV, Umsatz und KUV je Geschäftsjahr, dazu heutiger Stand und Analystenschätzungen.

abruf() holt die Zahlen bei Yahoo (gespeichert im Fundamentaldaten-Cache, Schlüssel „_bw“), daten() ergänzt den
Kurs des laufenden Laufs und schreibt bewertung.json. Yahoo liefert die letzten vier Geschäftsjahre,
ältere Jahre von US-Firmen kommen aus den Pflichtberichten an die SEC (sec.py).
Fehlende Jahre und Werte bleiben leer, es wird nichts geschätzt oder aufgefüllt.
Alle Beträge stehen in der Bilanzwährung; Kurse werden mit dem Devisenkurs des jeweiligen Tages umgerechnet.
"""
import json
import math
import threading
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

import sec

ORDNER = Path(__file__).resolve().parent
DATEI = ORDNER / "bewertung.json"
KLEIN = {"GBp": ("GBP", 100), "GBX": ("GBP", 100), "ZAc": ("ZAR", 100), "ILA": ("ILS", 100)}
KURSE_AB = "2007-06-01"         # Beginn der Tageskurse, reicht für die ältesten SEC-Jahre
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
            h = yf.Ticker(f"EUR{w}=X").history(start=KURSE_AB, interval="1d")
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


def splits_trennen(h):
    """Yahoo führt Abspaltungen als krumme „Splits“ (z. B. 1,253). Liefert echte Splits und Abspaltungen getrennt."""
    if h is None or h.empty or "Stock Splits" not in h:
        return None, None
    s = h["Stock Splits"]
    s = _ohne_zone(s[s > 0])

    def echt(f):
        f = max(f, 1 / f)
        return any(abs(f - round(f * q) / q) < 0.0005 for q in (1, 2, 3, 4, 5, 10, 20)) and f > 1.04
    maske = s.map(echt).astype(bool) if len(s) else s.astype(bool)
    return s[maske], s[~maske]


def ohne_abspaltungen(kurse, abspaltungen):
    """Kurse wie damals gehandelt (nur um echte Splits bereinigt), passend zum damals berichteten Gewinn."""
    kurse = kurse.copy()
    for tag, f in (abspaltungen.items() if abspaltungen is not None else ()):
        kurse[kurse.index < tag] *= f
    return kurse


def _kurse_zum(kurse, ende):
    """(Schlusskurs am Ende des Geschäftsjahres, Durchschnitt des Geschäftsjahres)"""
    if kurse is None or not len(kurse):
        return None, None
    zehn = pd.Timedelta(days=10)
    letzte = kurse[(kurse.index <= ende) & (kurse.index > ende - zehn)]
    beginn, schnitt = ende - pd.DateOffset(years=1), None
    if kurse.index[0] <= beginn + zehn and kurse.index[-1] >= ende - zehn:
        schnitt = float(kurse[(kurse.index > beginn) & (kurse.index <= ende)].mean())
    return (float(letzte.iloc[-1]) if len(letzte) else None), schnitt


def _zeile(ende, eps, gewinn, umsatz, stueck, kurse):
    k_ende, k_schnitt = _kurse_zum(kurse, ende)
    return [_jahr(ende), ende.strftime("%Y-%m-%d"), _g(eps), _g(None if gewinn is None else gewinn / 1e6),
            _g(None if umsatz is None else umsatz / 1e6), _g(umsatz / stueck if umsatz and stueck else None), _g(k_ende), _g(k_schnitt)]


def dividenden(h, abspaltungen, von, nach, zeilen, heute=None):
    """Dividende je Aktie nach Geschäftsjahr (Ex-Tag) in Bilanzwährung: ({Jahr: Summe}, Summe der letzten 12 Monate)."""
    if h is None or h.empty or "Dividends" not in h:
        return {}, None
    alle = umrechnen(ohne_abspaltungen(_ohne_zone(h["Dividends"]), abspaltungen), von, nach)
    heute, aus = pd.Timestamp(heute or datetime.now().date()), {}
    for z in zeilen:
        ende = pd.Timestamp(z[1])
        beginn = ende - pd.DateOffset(years=1)
        if alle.index[0] <= beginn + pd.Timedelta(days=10) and alle.index[-1] >= ende - pd.Timedelta(days=10):
            aus[z[0]] = float(alle[(alle.index > beginn) & (alle.index <= ende)].sum())
    letzte = float(alle[alle.index > heute - pd.Timedelta(days=360)].sum())
    werte = [w for _, w in sorted(aus.items())] + [letzte]
    # Sprung um mehr als Faktor 20: Einheitenfehler bei Yahoo (Pence/Pfund), nicht verwenden
    if any(a > 0 and b > 0 and not 1 / 20 < b / a < 20 for a, b in zip(werte, werte[1:])):
        return {}, None
    return aus, letzte


def _reihe(tabelle, *namen):
    """Erste vorhandene Zeile als {Geschäftsjahr: Wert}."""
    for n in namen:
        if tabelle is not None and n in tabelle.index and tabelle.loc[n].notna().any():
            return {_jahr(s): float(v) for s, v in tabelle.loc[n].dropna().items()}
    return {}


def aeltere(ticker, waehrung, bilanz, liste, kurse, splits, faktor, mehr):
    """Zeilen wie jahre() für die Jahre vor Yahoo, mit „sec“ als neuntem Feld, und das Verhältnis aus sec.jahre()."""
    def reihe(*namen):
        return _reihe(bilanz, *namen)
    basis = {"umsatz": {z[0]: z[4] * 1e6 for z in liste if z[4] is not None}, "gewinn": {z[0]: z[3] * 1e6 for z in liste if z[3] is not None},
             "eps": {z[0]: z[2] for z in liste if z[2] is not None},
             "stueck": {j: v * faktor for j, v in reihe("Diluted Average Shares").items()}, **{k: mehr[k] for k in ("cfo", "capex", "schuld", "cash")}}
    aus = []
    gefunden, verhaeltnis = sec.jahre(ticker, waehrung, basis, _jahr, splits, {z[0]: z[1] for z in liste})
    for j, w in sorted(gefunden.items()):
        eps, gewinn, stueck = w.get("eps"), w.get("gewinn"), w.get("stueck")
        if stueck and eps and gewinn and not 0.4 < gewinn / stueck / eps < 2.5:
            stueck = None                           # Einheitenfehler im Bericht (z. B. Stückzahl in Tausend)
        if stueck is None and gewinn and eps and abs(eps) >= 0.5 and gewinn / eps > 0:
            stueck = gewinn / eps               # Aktienzahl nur je Gattung gemeldet; ab 0,50 stört die Rundung kaum
        if eps is None and gewinn is not None and stueck:
            eps = gewinn / stueck
        aus.append(_zeile(pd.Timestamp(w["ende"]), eps, gewinn, w.get("umsatz"), stueck, kurse) + ["sec"])
        for k in ("cfo", "capex", "schuld", "cash"):
            if w.get(k) is not None:
                mehr[k][j] = w[k]
        if stueck:
            mehr["stueck"][j] = stueck
    return aus, verhaeltnis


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
        aus.append(_zeile(ende, None if eps is None else eps / faktor, gewinn, umsatz, stueck * faktor if stueck else None, kurse))
    return aus


def split_faktor(splits, letztes_ende, heute_stueck, bilanz_stueck):
    """Split nach dem letzten Bilanzstichtag: Sind die Zahlen je Aktie bei Yahoo schon angepasst? Sonst der Faktor."""
    if splits is None or not len(splits) or not heute_stueck or not bilanz_stueck:
        return 1
    f = float(splits[lambda s: s.index > pd.Timestamp(letztes_ende)].prod() or 1)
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
    return d.get("sf") or d["t"][0] is None and d["t"][1] is None or not d["s"] and _z(info.get("forwardPE")) is not None


def abruf(ticker, tk, info, h, streng=False):
    """h: Tageskurse ab KURSE_AB (nicht um Dividenden, aber um Splits bereinigt) aus tk.history(auto_adjust=False).
    streng: bei Lücken durch einen gestörten Abruf abbrechen, statt sie wegzulassen."""
    bilanz = tk.income_stmt
    fw, hw = info.get("financialCurrency"), info.get("currency")
    if bilanz is None or bilanz.empty or not fw:
        if streng:
            raise ValueError("keine Geschäftszahlen")
        return None
    splits, abspaltungen = splits_trennen(h)
    try:
        kurse = umrechnen(ohne_abspaltungen(_ohne_zone(h["Close"]), abspaltungen), hw, fw) if h is not None and not h.empty else None
    except ValueError:
        kurse = None
    stueck = _z(info.get("impliedSharesOutstanding")) or _z(info.get("sharesOutstanding"))
    b_stueck = None
    if "Diluted Average Shares" in bilanz.index:
        reihe = bilanz.loc["Diluted Average Shares"].dropna().sort_index()
        b_stueck = float(reihe.iloc[-1]) if len(reihe) else None
    f = split_faktor(splits, max(bilanz.columns), stueck, b_stueck)
    liste = jahre(bilanz, kurse, f)
    if not liste:
        return None
    # Stückzahl der Bilanz passt nicht zur gehandelten Aktie (z. B. Hinterlegungsscheine): keine Werte je Aktie
    verhaeltnis = stueck / (b_stueck * f) if stueck and b_stueck else None
    passt = verhaeltnis is None or 0.6 < verhaeltnis < 1.67
    sec_fehlt, finanz = False, info.get("sector") == FINANZ
    # weitere Kennzahlen; bei Banken und Versicherern sagen Cashflow und Schulden etwas anderes aus
    fluss, bestand = (None, None) if finanz else (tk.cashflow, tk.balance_sheet)
    if streng and not finanz and (fluss is None or fluss.empty or bestand is None or bestand.empty):
        raise ValueError("Cashflow oder Bilanz fehlt")
    mehr = {"cfo": _reihe(fluss, "Operating Cash Flow"), "capex": {j: abs(v) for j, v in _reihe(fluss, "Capital Expenditure").items()},
            "schuld": _reihe(bestand, "Total Debt"), "cash": _reihe(bestand, "Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"),
            "stueck": {j: v * f for j, v in _reihe(bilanz, "Diluted Average Shares").items()}}
    if "." not in ticker:                           # US-Börse
        try:
            alt, verhaeltnis = aeltere(ticker, fw, bilanz, liste, kurse, splits, f, mehr)
        except Exception:
            if streng:
                raise
            alt, verhaeltnis, sec_fehlt = [], None, True    # Yahoo-Jahre trotzdem zeigen, nächster Lauf holt den Rest
        liste = alt + liste
        # Split und Abspaltung am selben Tag: Yahoo nennt nur das Produkt, Kurs und Gewinn je Aktie passen nicht zusammen
        neu = abspaltungen is not None and (abspaltungen.index > max(bilanz.columns)).any()
        if neu and verhaeltnis and not 0.8 < verhaeltnis < 1.25:
            for z in liste:
                z[6] = z[7] = None
    try:
        div, div_heute = dividenden(h, abspaltungen, hw, fw, liste)
    except ValueError:                              # kein Devisenkurs
        div, div_heute = {}, None
    gewinn, umsatz = _z(info.get("netIncomeToCommon")), _z(info.get("totalRevenue"))
    eps = _z(info.get("trailingEps"))               # steht in der Handelswährung
    if KLEIN.get(hw, (hw,))[0] != fw:
        eps = gewinn / stueck if gewinn is not None and stueck else None
    if finanz:
        umsatz = None
    e, u = _schaetzung(tk, "earnings_estimate", "yearAgoEps"), _schaetzung(tk, "revenue_estimate", "yearAgoRevenue")
    def mio(v):
        return None if v is None else _g(v / 1e6)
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
            "d": datetime.now().strftime("%Y-%m-%d"),
            # je Geschäftsjahr wie „y“: freier Cashflow, Schulden, flüssige Mittel (Mio.), Dividende je Aktie, Aktien (Mio.)
            "m": [[mio(mehr["cfo"][j] - mehr["capex"][j]) if j in mehr["cfo"] and j in mehr["capex"] else None, mio(mehr["schuld"].get(j)),
                   mio(mehr["cash"].get(j)), _g(div.get(j)), mio(mehr["stueck"].get(j)) if passt else None] for j in (z[0] for z in liste)],
            "mt": [None if finanz else mio(_z(info.get("totalDebt"))), None if finanz else mio(_z(info.get("totalCash"))), _g(div_heute)]}
    if sec_fehlt:
        d["sf"] = 1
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
