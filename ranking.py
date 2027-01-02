# -*- coding: utf-8 -*-
"""Ranking: Dividendenaktien, günstig bewertete Aktien und ETFs mit je 100 Punkten.

Jeder Bereich besteht aus Teilpunkten. Fehlt ein Wert, zählt er nicht als 0, sondern fällt heraus:
Die Punkte werden auf die vorhandenen Daten hochgerechnet und die Abdeckung wird angezeigt.
Unter MIN_ABDECKUNG gibt es keinen Rang.
"""
import json
import math
from datetime import datetime

import pandas as pd

MIN_ABDECKUNG = 70        # % der Punkte, für die Daten vorliegen müssen
RENDITE_WARNUNG = 7.0     # Dividendenrendite, ab der gewarnt statt belohnt wird
MIN_RENDITE = 1.0         # darunter gilt eine Aktie nicht als Dividendenwert

AKTIEN_BEREICHE = [("st", "Dividendenstärke", 20), ("wa", "Dividendenwachstum", 20), ("si", "Sicherheit", 25),
                    ("qu", "Qualität", 20), ("be", "Bewertung", 15)]
GUENSTIG_BEREICHE = [("pr", "Preis", 50), ("fi", "Firma", 30), ("ku", "Kursverlauf", 20)]
MIN_PREIS = 25            # Preis-Punkte (von 50), ab denen eine Aktie als günstig bewertet gilt
ETF_BEREICHE = [("ko", "Kosten", 25), ("re", "Rendite 3 Jahre", 25), ("sc", "Schwankung", 25),
                ("gr", "Größe & Handel", 15), ("tr", "Trend", 10)]
FINANZ = ("bank", "insurance", "capital markets", "mortgage", "financial conglomerates")


# ---------- Rohdaten je Aktie (wird von screener._abruf mitgecacht) ----------
def rohdaten(tk, info, h):
    """Zusatzfelder aus Yahoo-info plus Dividenden je Jahr und Renditehistorie. h: Tageskurse über 11 Jahre."""
    def z(feld):
        v = info.get(feld)
        return float(v) if isinstance(v, (int, float)) and math.isfinite(v) else None
    d = {"fcf": z("freeCashflow"), "schuld": z("totalDebt"), "cash": z("totalCash"), "ebitda": z("ebitda"),
         "opm": z("operatingMargins"), "aq": z("payoutRatio"), "fw": info.get("financialCurrency") or "",
         "br": info.get("industry") or ""}
    a, alle = z("sharesOutstanding"), z("impliedSharesOutstanding")   # mehrere Aktiengattungen: Börsenwert der ganzen Firma
    d["fa"] = round(alle / a, 4) if a and alle and 1 < alle / a < 20 else 1
    if z("trailingAnnualDividendYield") or z("dividendYield"):
        d["hist"] = historie(None if h is None or h.empty else h[h.index >= h.index[-1] - pd.DateOffset(years=11)])
    return d


def historie(h, heute=None):
    """h: Tageskurse mit Spalten Close und Dividends. Liefert Jahressummen und Renditen."""
    heute = pd.Timestamp(heute or datetime.now().date())
    if h is None or h.empty or "Dividends" not in h:
        return None
    h = h[h["Close"].notna()]
    if h.empty:
        return None
    h = h.set_axis(h.index.tz_localize(None))
    div = h["Dividends"][h["Dividends"] > 0]
    if div.empty:
        return None
    # volle Kalenderjahre; das laufende erst im Dezember
    letztes = heute.year if heute.month == 12 else heute.year - 1
    erstes = h.index[0].year + (0 if h.index[0].dayofyear <= 10 else 1)
    jahre = list(range(erstes, letztes + 1))
    summe = {j: float(div[div.index.year == j].sum()) for j in jahre}
    zahl = {j: int((div.index.year == j).sum()) for j in jahre}
    # verschobene Quartalszahlungen (3 oder 5 statt 4 im Jahr) sind keine Kürzung oder Erhöhung
    ueblich = pd.Series([n for n in zahl.values() if n]).mode()
    if len(ueblich) and ueblich.iloc[0] >= 3:
        u = int(ueblich.iloc[0])
        for j in jahre:
            if zahl[j] and abs(zahl[j] - u) == 1:
                summe[j] = summe[j] / zahl[j] * u
    werte = [summe[j] for j in jahre]
    # Sprung um mehr als Faktor 20: Einheitenfehler bei Yahoo (Pence/Pfund), Historie nicht verwenden
    if any(a > 0 and b > 0 and not 1 / 20 < b / a < 20 for a, b in zip(werte, werte[1:])):
        return None
    ttm = float(div[div.index > heute - pd.DateOffset(days=360)].sum())
    schnitt = [summe[j] / float(h["Close"][h.index.year == j].mean()) * 100 for j in jahre]
    return {"j": jahre, "d": [round(w, 5) for w in werte], "r": [round(s, 3) for s in schnitt],
            "ttm": round(ttm / float(h["Close"].iloc[-1]) * 100, 3)}


# ---------- Punkte ----------
def linear(v, null, voll, punkte):
    """v = null -> 0 Punkte, v = voll -> volle Punkte, dazwischen linear (auch absteigend)."""
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return None
    return round(max(0.0, min(1.0, (v - null) / (voll - null))) * punkte, 1)


def _zahl(v):
    return None if v is None or pd.isna(v) else float(v)


def _pa(alt, neu, jahre):
    return ((neu / alt) ** (1 / jahre) - 1) * 100 if alt and alt > 0 and neu is not None and neu > 0 else None


def fmt(v, nk=1, einheit=""):
    return "keine Daten" if v is None else f"{v:.{nk}f}".replace(".", ",") + einheit


def zusammen(teile, bereiche):
    """teile: [(Bereich, Text, Wert, Punkte oder None, max)] -> Gesamt, Bereichspunkte, Abdeckung."""
    da = sum(m for *_, p, m in teile if p is not None)
    alle = sum(m for *_, m in teile)
    gesamt = round(sum(p for *_, p, _ in teile if p is not None) / da * 100, 1) if da else None
    je = []
    for k, _, voll in bereiche:
        t = [(p, m) for b, _, _, p, m in teile if b == k and p is not None]
        je.append(round(sum(p for p, _ in t) / sum(m for _, m in t) * voll, 1) if t else None)
    return gesamt, je, round(da / alle * 100)


def aktie(z, roh, kgv_sektor, fx):
    """z: Zeile des Radars, roh: Zusatzdaten. Liefert Ergebnis oder None (kein Dividendenwert)."""
    roh = roh or {}
    h, warn = roh.get("hist"), []
    info_r = _zahl(z.get("Div_Rendite"))
    rendite = h["ttm"] if h and h["ttm"] else info_r
    if h and info_r and rendite and not 0.1 < rendite / info_r < 10:
        # Einheitenfehler bei Yahoo: In London (Pence) ist meist der Info-Wert um Faktor 100 zu klein
        if not (rendite / info_r >= 10 and 0.1 < rendite < 20):
            h, rendite = None, info_r
    elif not h and info_r and str(z["Ticker"]).endswith((".L", ".JO")) and info_r < 0.2:
        rendite = info_r * 100
    if rendite is None or rendite < MIN_RENDITE:
        return None
    T = []

    # Dividendenstärke
    hoch = rendite > RENDITE_WARNUNG
    T.append(("st", "Dividendenrendite", fmt(rendite, 2, " %"),
              linear(rendite, 12, RENDITE_WARNUNG, 14) if hoch else linear(rendite, 1, 5, 14), 14))
    if hoch:
        warn.append(f"Rendite über {RENDITE_WARNUNG:.0f} %: oft Folge eines Kurssturzes oder einer Sonderzahlung")
    schnitt = None
    if h:
        r = [x for x in h["r"] if x > 0]
        schnitt = sum(r) / len(r) if len(r) >= 5 else None
    v = rendite / schnitt if schnitt else None
    T.append(("st", "Rendite ggü. eigenem Schnitt", "keine Daten" if v is None else f"{fmt(v, 2)}-fach ({fmt(schnitt, 2, ' %')})",
              0.0 if v is not None and hoch else linear(v, 0.8, 1.3, 6), 6))

    # Dividendenwachstum
    d = h["d"] if h else []
    n5 = _pa(d[-6], d[-1], 5) if len(d) >= 6 else None
    n10 = _pa(d[-11], d[-1], 10) if len(d) >= 11 else (_pa(d[-10], d[-1], 9) if len(d) == 10 else None)
    if len(d) >= 6 and d[-6] > 0 and d[-1] == 0:
        n5 = -100.0
    T.append(("wa", "Wachstum 5 Jahre p. a.", fmt(n5, 1, " %"), linear(n5, 0, 10, 8), 8))
    T.append(("wa", "Wachstum ca. 10 Jahre p. a.", fmt(n10, 1, " %"), linear(n10, 0, 10, 6), 6))
    if len(d) >= 6:
        paare = [(a, b) for a, b in zip(d[-11:], d[-10:] if len(d) >= 11 else d[1:]) if a > 0]
        rauf, runter = sum(b > a * 1.01 for a, b in paare), sum(b < a * 0.97 for a, b in paare)
        T.append(("wa", "Erhöhungen minus Kürzungen", f"{rauf} rauf, {runter} runter in {len(paare)} Jahren",
                  linear((rauf - runter) / len(paare), 0, 0.9, 6) if paare else None, 6))
        if len(d) >= 4 and any(b < a * 0.97 for a, b in zip(d[-4:], d[-3:])):
            warn.append("Dividende in den letzten 3 Jahren gesunken (auch nach Sonderzahlungen möglich)")
    else:
        T.append(("wa", "Erhöhungen minus Kürzungen", "keine Daten", None, 6))

    # Sicherheit
    finanz = any(x in (roh.get("br") or "").lower() for x in FINANZ)
    kgv = _zahl(z.get("KGV"))
    aq = roh.get("aq")
    aq = aq * 100 if aq else (rendite * kgv if kgv and kgv > 0 else None)
    if finanz:
        T.append(("si", "Ausschüttung vom Gewinn (Finanzwert)", fmt(aq, 0, " %"), linear(aq, 95, 50, 13), 13))
        ek = _zahl(z.get("EK_Rendite"))
        T.append(("si", "Eigenkapitalrendite (Finanzwert)", fmt(ek, 1, " %"), linear(ek, 5, 15, 12), 12))
    else:
        quote, mk, kurs = None, _zahl(z.get("Marktkap_Mrd_EUR")), fx.get(roh.get("fw"))
        fcf = roh.get("fcf")
        if fcf is not None and mk and kurs:
            quote = 999.0 if fcf <= 0 else rendite / 100 * mk * 1e9 / (fcf / kurs) * 100
        text = "Cashflow negativ" if quote == 999.0 else fmt(quote, 0, " %")
        T.append(("si", "Dividende / freier Cashflow", text, linear(quote, 100, 40, 12), 12))
        if quote is not None and quote > 100:
            warn.append("Dividende ist nicht durch den freien Cashflow gedeckt")
        nd = None
        if roh.get("schuld") is not None and roh.get("cash") is not None and roh.get("ebitda") is not None:
            nd = (roh["schuld"] - roh["cash"]) / roh["ebitda"] if roh["ebitda"] > 0 else 99.0
        T.append(("si", "Nettoschulden / EBITDA", "EBITDA negativ" if nd == 99.0 else fmt(nd, 1), linear(nd, 4, 1, 13), 13))
    if aq and aq > 100:
        warn.append("Ausschüttung höher als der Gewinn")

    # Qualität
    uw, gw = _zahl(z.get("Umsatzwachstum")), _zahl(z.get("Gewinnwachstum"))
    om = roh.get("opm") * 100 if roh.get("opm") is not None else None
    T.append(("qu", "Umsatzwachstum (letztes Quartal)", fmt(uw, 1, " %"), linear(uw, 0, 10, 6), 6))
    T.append(("qu", "Gewinnwachstum (letztes Quartal)", fmt(gw, 1, " %"), linear(gw, 0, 15, 8), 8))
    T.append(("qu", "Operative Marge", fmt(om, 1, " %"), linear(om, 5, 25, 6), 6))

    # Bewertung
    fk = _zahl(z.get("KGV_erw"))
    T.append(("be", "Erwartetes KGV", fmt(fk), 0.0 if fk is not None and fk <= 0 else linear(fk, 25, 10, 10), 10))
    vs = kgv / kgv_sektor if kgv and kgv > 0 and kgv_sektor else None
    T.append(("be", "KGV ggü. Branche", "keine Daten" if vs is None else f"{fmt(vs, 2)}-fach", linear(vs, 1.3, 0.7, 5), 5))

    gesamt, je, ab = zusammen(T, AKTIEN_BEREICHE)
    return {"t": z["Ticker"], "n": z["Name"], "g": z.get("Sektor") or "ohne Branche", "ix": list(z["Indizes"]),
            "p": gesamt, "b": je, "ab": ab, "r": round(rendite, 2), "w": warn, "d": [list(x) for x in T]}


def aktien(df, roh, fx):
    df = df[df["Liquide"].astype(bool)]
    kgv = pd.to_numeric(df["KGV"], errors="coerce")
    med = kgv[kgv > 0].groupby(df["Sektor"].fillna("")).agg(["median", "count"])
    med = {s: m["median"] for s, m in med.iterrows() if m["count"] >= 5 and s}
    aus = [aktie(z, roh.get(z["Ticker"]), med.get(z.get("Sektor")), fx) for _, z in df.iterrows()]
    return [a for a in aus if a]


# ---------- Günstig bewertet ----------
def _finanz(roh):
    return any(x in ((roh or {}).get("br") or "").lower() for x in FINANZ)


def _kennzahlen(z, roh, fx):
    """Firmenwert/EBITDA und freier Cashflow in % des Börsenwerts, alles in Euro."""
    roh = roh or {}
    mk, kurs = _zahl(z.get("Marktkap_Mrd_EUR")), fx.get(roh.get("fw"))
    if not mk or not kurs:
        return None, None
    mk = mk * 1e9 * (roh.get("fa") or 1)
    ev = None
    if None not in (roh.get("schuld"), roh.get("cash"), roh.get("ebitda")):
        ev = (mk + (roh["schuld"] - roh["cash"]) / kurs) / (roh["ebitda"] / kurs) if roh["ebitda"] > 0 else -1.0
    return ev, (roh["fcf"] / kurs / mk * 100 if roh.get("fcf") is not None else None)


def guenstig_aktie(z, roh, kgv_branche, fx):
    roh, warn, T = roh or {}, [], []
    fk, kgv, kbv, roe = (_zahl(z.get(f)) for f in ("KGV_erw", "KGV", "KBV", "EK_Rendite"))
    uw, gw = _zahl(z.get("Umsatzwachstum")), _zahl(z.get("Gewinnwachstum"))
    om = roh["opm"] * 100 if roh.get("opm") is not None else None
    vs = fk / kgv_branche if fk and fk > 0 and kgv_branche else None
    ev, fcf = _kennzahlen(z, roh, fx)
    if fcf is not None and fcf > 25 and not _finanz(roh):   # unplausibel, z. B. Autobanken oder Einmaleffekte: nicht werten
        fcf = None
        warn.append("Cashflow-Wert von Yahoo unplausibel hoch, nicht gewertet")
    if fk is not None and 0 < fk < 4:
        warn.append("ungewöhnlich niedriges KGV: Schätzung oder Daten prüfen")
    verlust = fk is not None and fk <= 0
    kt = "Verlust erwartet" if verlust else fmt(fk)
    vt = "keine Daten" if vs is None else f"{fmt(vs, 2)}-fach"
    if _finanz(roh):
        T.append(("pr", "Erwartetes KGV", kt, 0.0 if verlust else linear(fk, 16, 6, 17), 17))
        T.append(("pr", "Erwartetes KGV ggü. Branche", vt, 0.0 if verlust else linear(vs, 1.2, 0.6, 13), 13))
        q = kbv / (roe / 10) if kbv and kbv > 0 and roe and roe > 0 else None   # KBV je 10 % Eigenkapitalrendite
        T.append(("pr", "KBV je 10 % Eigenkapitalrendite", fmt(q, 2), linear(q, 1.5, 0.7, 20), 20))
        T.append(("fi", "Eigenkapitalrendite", fmt(roe, 1, " %"), linear(roe, 5, 16, 18), 18))
    else:
        T.append(("pr", "Erwartetes KGV", kt, 0.0 if verlust else linear(fk, 22, 8, 12), 12))
        T.append(("pr", "Erwartetes KGV ggü. Branche", vt, 0.0 if verlust else linear(vs, 1.2, 0.6, 13), 13))
        T.append(("pr", "Freier Cashflow / Börsenwert", fmt(fcf, 1, " %"), linear(fcf, 1, 9, 13), 13))
        T.append(("pr", "Firmenwert / EBITDA", "EBITDA negativ" if ev is not None and ev <= 0 else fmt(ev, 1),
                  0.0 if ev is not None and ev <= 0 else linear(ev, 18, 6, 12), 12))
        nd = None
        if None not in (roh.get("schuld"), roh.get("cash"), roh.get("ebitda")):
            nd = (roh["schuld"] - roh["cash"]) / roh["ebitda"] if roh["ebitda"] > 0 else 99.0
        T.append(("fi", "Eigenkapitalrendite", fmt(roe, 1, " %"), linear(roe, 5, 20, 8), 8))
        T.append(("fi", "Operative Marge", fmt(om, 1, " %"), linear(om, 3, 20, 7), 7))
        T.append(("fi", "Nettoschulden / EBITDA", "EBITDA negativ" if nd == 99.0 else fmt(nd, 1), linear(nd, 4, 1, 8), 8))
        if nd is not None and nd > 4:
            warn.append("hohe Schulden")
        if fcf is not None and fcf < 0:
            warn.append("freier Cashflow negativ")
    T.append(("fi", "Umsatzwachstum (letztes Quartal)", fmt(uw, 1, " %"), linear(uw, -5, 8, 12 if _finanz(roh) else 7), 12 if _finanz(roh) else 7))
    rsl, a200 = _zahl(z.get("RSL")), _zahl(z.get("Abstand_200T"))
    T.append(("ku", "RSL", fmt(rsl, 2), linear(rsl, 0.9, 1.05, 10), 10))
    T.append(("ku", "Abstand zur 200-Tage-Linie", fmt(a200, 1, " %"), linear(a200, -10, 5, 10), 10))
    if gw is not None and gw < -15:
        warn.append("Gewinn zuletzt deutlich gefallen")
    if kgv and kgv > 0 and fk and 0 < fk < kgv * 0.5:
        warn.append("KGV beruht auf stark steigenden Gewinnerwartungen")
    if gw is not None and gw > 80:
        warn.append("Gewinn zuletzt sprunghaft gestiegen: bei zyklischen Firmen wirkt die Aktie dann oft zu günstig")
    if rsl is not None and rsl < 0.9:
        warn.append("Kurs fällt noch deutlich")
    gesamt, je, ab = zusammen(T, GUENSTIG_BEREICHE)
    return {"t": z["Ticker"], "n": z["Name"], "g": z.get("Sektor") or "ohne Branche", "ix": list(z["Indizes"]),
            "p": gesamt, "b": je, "ab": ab, "r": None if fk is None or fk <= 0 else round(fk, 1), "w": warn, "d": [list(x) for x in T]}


def guenstig(df, roh, fx, isin=None):
    """Nur Aktien, die beim Preis mindestens die Hälfte der Punkte holen; je Firma nur ein Eintrag."""
    df = df[df["Liquide"].astype(bool)]
    fk = pd.to_numeric(df["KGV_erw"], errors="coerce")
    med = fk[fk > 0].groupby(df["Sektor"].fillna("")).agg(["median", "count"])
    med = {s: m["median"] for s, m in med.iterrows() if m["count"] >= 5 and s}
    aus, namen = [], set()
    for z in (z for _, z in df.sort_values("Umsatz_Mio_EUR", ascending=False).iterrows()):
        a = guenstig_aktie(z, roh.get(z["Ticker"]), med.get(z.get("Sektor")), fx)
        firma = {z["Name"], (isin or {}).get(z["Ticker"]) or z["Name"]}   # gleicher Name oder gleiche ISIN = gleiche Firma
        if a["p"] is None or a["b"][0] is None or a["b"][0] < MIN_PREIS or firma & namen:
            continue
        namen |= firma
        aus.append(a)
    return aus


# ---------- ETFs ----------
def risiko(k):
    """k: Tagesschlusskurse. Schwankung p. a. und größter Rückgang über 3 Jahre (nur bei voller Historie)."""
    ab = k.index[-1] - pd.DateOffset(years=3)
    if k.index[0] > ab + pd.Timedelta(days=10):
        return None, None
    k = k[k.index >= ab]
    return float(k.pct_change().dropna().std() * math.sqrt(252) * 100), float((k / k.cummax() - 1).min() * 100)


def etfs(zeilen, eigene="Eigene ETFs"):
    """zeilen: Dicts aus etf_screener. Rendite und Schwankung zählen relativ zum Median des Themas."""
    def thema(z):
        return next((x for x in z["Indizes"] if x and x != eigene), eigene)
    gruppen = {}
    for z in zeilen:
        gruppen.setdefault(thema(z), []).append(z)
    aus = []
    for th, zs in gruppen.items():
        def med(f):
            w = [x for x in (_zahl(z.get(f)) for z in zs) if x is not None]
            return float(pd.Series(w).median()) if len(w) >= 3 and th != eigene else None
        m_r, m_v, m_d = med("R3J"), med("Vola"), med("MaxDD")
        pa = lambda r: None if r is None or r <= -100 else ((1 + r / 100) ** (1 / 3) - 1) * 100
        for z in zs:
            ter, r, v, dd = (_zahl(z.get(f)) for f in ("TER", "R3J", "Vola", "MaxDD"))
            gr, u, rsl = (_zahl(z.get(f)) for f in ("Groesse", "Umsatz_Mio_EUR", "RSL"))
            diff = pa(r) - pa(m_r) if r is not None and m_r is not None else None
            lg = lambda x: math.log10(max(x, 1e-6)) if x is not None else None
            zum = lambda x, m: x / m if x is not None and m else None
            T = [("ko", "Kosten im Jahr (TER)", fmt(ter, 2, " %"), linear(ter, 0.8, 0.1, 25), 25),
                 ("re", "Rendite p. a. ggü. Thema", "keine Daten" if diff is None else f"{fmt(pa(r), 1, ' %')} ({'+' if diff >= 0 else ''}{fmt(diff, 1)} Punkte)",
                  linear(diff, -5, 5, 25), 25),
                 ("sc", "Schwankung p. a. ggü. Thema", fmt(v, 1, " %"), linear(zum(v, m_v), 1.25, 0.75, 12), 12),
                 ("sc", "Größter Rückgang ggü. Thema", fmt(dd, 1, " %"), linear(zum(dd, m_d), 1.25, 0.75, 13), 13),
                 ("gr", "Fondsgröße", fmt(gr, 0, " Mio. €"), linear(lg(gr), 2, 3, 9), 9),
                 ("gr", "Umsatz am Tag (Xetra)", fmt(u, 2, " Mio. €"), linear(lg(u), -1, 0.7, 6), 6),
                 ("tr", "Trend (RSL)", fmt(rsl, 2), linear(rsl, 0.95, 1.1, 10), 10)]
            warn = []
            if gr is not None and gr < 100:
                warn.append("Fonds unter 100 Mio. €: höheres Risiko einer Schließung")
            if r is None:
                warn.append("weniger als 3 Jahre Historie")
            elif m_r is None:
                warn.append("zu wenige vergleichbare ETFs im Thema")
            gesamt, je, ab = zusammen(T, ETF_BEREICHE)
            aus.append({"t": z["Ticker"], "n": z["Name"], "g": th, "ix": list(z["Indizes"]), "p": gesamt, "b": je,
                        "ab": ab, "r": None if r is None else round(r, 1), "w": warn, "d": [list(x) for x in T]})
    return aus


# ---------- Seite ----------
def html(aktien_liste, guenstig_liste, etf_liste, stand):
    def paket(x):
        return json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return (TEIL.replace("__AKTIEN__", paket(aktien_liste)).replace("__ETFS__", paket(etf_liste)).replace("__GUENSTIG__", paket(guenstig_liste)).replace("__BG__", paket(GUENSTIG_BEREICHE)).replace("__MINPREIS__", str(MIN_PREIS))
            .replace("__BA__", paket(AKTIEN_BEREICHE)).replace("__BE__", paket(ETF_BEREICHE))
            .replace("__MIN__", str(MIN_ABDECKUNG)).replace("__STAND__", paket(stand)))


TEIL = r"""
<style>
#rk{font-size:14px}
#rk .wahl button{font-size:14px;padding:6px 12px;margin-right:4px;border:1px solid #bbb;background:#f6f6f6;border-radius:4px;cursor:pointer}
#rk .wahl button.an{font-weight:bold;background:#1d6f78;color:#fff;border-color:#1d6f78}
#rk .leiste{margin:10px 0;display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center}
#rk select,#rk input[type=search],#rk input[type=text]{font-size:14px;padding:4px;max-width:240px}
#rk .karten{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin:10px 0}
#rk .karte{border:1px solid #ddd;border-top:4px solid var(--f);border-radius:6px;padding:6px 10px}
#rk .karte b{font-size:22px;display:block}
#rk .hinweis{color:#666;font-size:12.5px}
#rk .tab{overflow:auto;border:1px solid #ddd}
#rk table.haupt{border-collapse:collapse;width:100%;font-size:13px}
#rk .haupt>thead th{background:#f3f3f3;padding:5px 6px;border-bottom:2px solid #bbb;text-align:right;white-space:nowrap;cursor:pointer}
#rk .haupt>tbody>tr>td{padding:5px 6px;border-bottom:1px solid #eee;text-align:right;white-space:nowrap}
#rk .haupt .l{text-align:left}
#rk .haupt tr.z{cursor:pointer}#rk .haupt tr.z:hover td{background:#eef6f6}
#rk .name{max-width:300px;overflow:hidden;text-overflow:ellipsis;display:inline-block;vertical-align:bottom}
#rk .bal{display:inline-flex;width:130px;height:12px;background:#eee;border-radius:3px;overflow:hidden;vertical-align:middle;margin-left:6px}
#rk .bal i{display:block;height:100%}
#rk .warn{color:#a65b00;font-weight:bold}
#rk .thema{font-size:11.5px;background:#eef1f5;border-radius:8px;padding:1px 7px;color:#444}
#rk .auf{border:0;background:none;cursor:pointer;font-size:13px;padding:2px 4px}
#rk .kn{cursor:pointer;font-size:14px;font-weight:bold;color:#1d6f78;border:1px solid #a9cfd0;background:#e3f0f0;border-radius:4px;padding:0 6px}
#rk .detail{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px;white-space:normal;text-align:left;padding:4px 2px 8px}
#rk .detail>div{border-top:3px solid var(--f);padding-top:4px}
#rk .detail p{margin:3px 0}
@media(max-width:600px){#rk .name{max-width:125px}#rk td.l>.hinweis{display:none}#rk .bal{width:60px}#rk td .detail{width:calc(100vw - 50px);grid-template-columns:1fr}}
</style>
<div id="rk">
<h2>Ranking</h2>
<div class="wahl"><button data-a="a">Dividendenaktien</button><button data-a="g">Günstig bewertet</button><button data-a="e">ETFs</button></div>
<div class="karten" id="rk-karten"></div>
<div class="leiste"><label><span id="rk-glabel"></span> <select id="rk-gruppe"></select></label>
<label id="rk-ixl">Index <select id="rk-index"></select></label>
<input type="search" id="rk-suche" placeholder="Name, Kürzel, ISIN oder WKN" aria-label="Suche">
<label><input type="checkbox" id="rk-sauber"> ohne Warnhinweise</label></div>
<p class="hinweis" id="rk-info"></p>
<div class="tab"><table class="haupt"><thead id="rk-kopf"></thead><tbody id="rk-tab"></tbody></table></div>
<p><button id="rk-mehr" class="kn" style="padding:4px 12px">Mehr anzeigen</button></p>
<details><summary><b>So werden die Punkte vergeben</b></summary><div class="hinweis" id="rk-regeln"></div></details>
</div>
<script>
(function () {
var D = { a: __AKTIEN__, e: __ETFS__, g: __GUENSTIG__ }, B = { a: __BA__, e: __BE__, g: __BG__ }, MIN = __MIN__, STAND = __STAND__;
var F = ['#1f77b4', '#1a9850', '#b8960c', '#7b5ea7', '#d9483b'], ART = 'a', SORT = -1, AUF = false, ZAHL = 100, OFFEN = {};
var LETZTE = { a: ['Div.-Rendite', ' %'], e: ['Rendite 3 J.', ' %'], g: ['KGV erw.', ''] };
var REGELN = {
  g: '<p>Aufgenommen sind liquide Aktien, die beim Preis mindestens __MINPREIS__ von 50 Punkten holen. „Günstig bewertet“ heißt nicht „kaufen“: Viele Aktien sind aus gutem Grund billig und bleiben es lange.</p><ul>' +
     '<li><b>Preis:</b> erwartetes KGV 12 P. (8 = voll, 22 = 0), erwartetes KGV ggü. Median der Branche 13 P., freier Cashflow zum Börsenwert 13 P. (9 % = voll, 1 % = 0), Firmenwert / EBITDA 12 P. (6 = voll, 18 = 0)</li>' +
     '<li><b>Firma:</b> Eigenkapitalrendite 8 P., operative Marge 7 P., Nettoschulden / EBITDA 8 P., Umsatzwachstum 7 P.</li>' +
     '<li><b>Kursverlauf:</b> RSL 10 P. (0,90 = 0, 1,05 = voll), Abstand zur 200-Tage-Linie 10 P. Fallende Kurse kosten Punkte, weil billige Aktien oft noch billiger werden.</li>' +
     '<li><b>Banken und Versicherer:</b> erwartetes KGV 17 P., ggü. Branche 13 P., Kurs-Buchwert je 10 % Eigenkapitalrendite 20 P., Eigenkapitalrendite 18 P., Umsatzwachstum 12 P.</li></ul>' +
     '<p>Das erwartete KGV beruht auf Schätzungen von Analysten. Bei zyklischen Firmen (Rohstoffe, Autos, Chemie, Halbleiter) wirkt es gerade in guten Jahren oft zu günstig.</p>',
  a: '<p>Aufgenommen sind liquide Aktien ab 1 % Dividendenrendite.</p><ul>' +
     '<li><b>Dividendenstärke:</b> Rendite 14 P. (1 % = 0, 5 % = voll, über 7 % wieder weniger), Rendite ggü. eigenem Schnitt der letzten Jahre 6 P.</li>' +
     '<li><b>Dividendenwachstum:</b> 5 Jahre 8 P., ca. 10 Jahre 6 P. (je 10 % pro Jahr = voll), Erhöhungen minus Kürzungen 6 P.</li>' +
     '<li><b>Sicherheit:</b> Dividende / freier Cashflow 12 P. (40 % = voll, 100 % = 0), Nettoschulden / EBITDA 13 P. (1 = voll, 4 = 0). Banken und Versicherer: Ausschüttungsquote 13 P. und Eigenkapitalrendite 12 P.</li>' +
     '<li><b>Qualität:</b> Umsatzwachstum 6 P., Gewinnwachstum 8 P. (jeweils letztes Quartal ggü. Vorjahr), operative Marge 6 P.</li>' +
     '<li><b>Bewertung:</b> erwartetes KGV 10 P. (10 = voll, 25 = 0), KGV ggü. Median der Branche 5 P.</li></ul>' +
     '<p>Versorger und Immobilienwerte haben von Natur aus höhere Schulden und schneiden bei der Sicherheit schlechter ab.</p>',
  e: '<p>Rendite und Schwankung werden mit dem eigenen Thema verglichen, auch in der Ansicht „Alle Themen“. Ein hoher Rang heißt dort: stark im eigenen Thema, nicht höchste Rendite von allen. Die ETF-Liste enthält je Thema vor allem die Besten der letzten 3 Jahre, sie ist also schon vorausgewählt.</p><ul>' +
     '<li><b>Kosten:</b> TER 25 P. (0,1 % = voll, 0,8 % = 0)</li>' +
     '<li><b>Rendite 3 Jahre:</b> 25 P., Abstand zum Median des Themas (+5 Punkte pro Jahr = voll, −5 = 0)</li>' +
     '<li><b>Schwankung:</b> Schwankung 12 P. und größter Rückgang 13 P., jeweils ggü. Median des Themas</li>' +
     '<li><b>Größe & Handel:</b> Fondsgröße 9 P. (100 Mio. € = 0, 1 Mrd. € = voll), Tagesumsatz 6 P.</li>' +
     '<li><b>Trend:</b> RSL 10 P. (0,95 = 0, 1,10 = voll)</li></ul>'
};
function el(id) { return document.getElementById('rk-' + id); }
function esc(s) { var d = document.createElement('span'); d.textContent = s == null ? '' : s; return d.innerHTML.replace(/"/g, '&quot;'); }
function pr(v, n) { return v == null ? '–' : v.toLocaleString('de-DE', { minimumFractionDigits: n, maximumFractionDigits: n }); }
function gruppen(feld) { var s = {}; D[ART].forEach(function (z) { [].concat(z[feld]).forEach(function (x) { if (x) s[x] = 1; }); }); return Object.keys(s); }
function auswahl(sel, werte, alle) {
  sel.innerHTML = (alle ? '<option value="">' + alle + '</option>' : '') + werte.map(function (w) { return '<option value="' + esc(w) + '">' + esc(w) + '</option>'; }).join('');
}
function wechseln(a) {
  ART = a; SORT = -1; AUF = false; ZAHL = 100; OFFEN = {};
  document.querySelectorAll('#rk .wahl button').forEach(function (b) { b.classList.toggle('an', b.dataset.a === a); });
  el('karten').innerHTML = B[a].map(function (b, i) { return '<div class="karte" style="--f:' + F[i] + '"><b>' + b[2] + '</b>' + esc(b[1]) + '</div>'; }).join('');
  el('glabel').textContent = a !== 'e' ? 'Branche' : 'Thema';
  el('ixl').style.display = a !== 'e' ? '' : 'none';
  if (a !== 'e') { auswahl(el('gruppe'), gruppen('g').sort(), 'Alle'); auswahl(el('index'), gruppen('ix').sort(), 'Alle'); }
  else auswahl(el('gruppe'), gruppen('ix'), 'Alle Themen');
  el('regeln').innerHTML = REGELN[a] + '<p>Fehlen Werte, wird auf die vorhandenen Punkte hochgerechnet. Unter ' + MIN + ' % Datenabdeckung gibt es keinen Rang.</p>';
  zeigen();
}
function wert(z) { return SORT === -1 ? z.p : SORT === -2 ? z.r : z.b[SORT]; }
function zeile(z, rang) {
  var bal = z.b.map(function (p, i) { return p ? '<i style="width:' + p + '%;background:' + F[i] + '"></i>' : ''; }).join('');
  var h = '<tr class="z" data-t="' + esc(z.t + '|' + z.g) + '"><td>' + (rang || '–') + '</td><td class="l"><button class="auf" aria-expanded="' + !!OFFEN[z.t + '|' + z.g] + '" aria-label="Teilpunkte zu ' + esc(z.n) + '">' + (OFFEN[z.t + '|' + z.g] ? '▾' : '▸') + '</button>' +
    '<a class="name" href="' + radarLink(z.t) + '" target="_blank" title="' + esc(z.n) + '">' + esc(z.n) + '</a> <span class="hinweis">' + esc(z.t) + '</span>' + (ART === 'e' && !el('gruppe').value ? ' <span class="thema">' + esc(z.g) + '</span>' : '') +
    (z.w.length ? ' <span class="warn" title="' + esc(z.w.join('\n')) + '">⚠</span>' : '') + '</td>' +
    '<td><button class="kn plus" data-t="' + esc(z.t) + '" title="In Rechner oder Musterdepot" aria-label="' + esc(z.n) + ' übernehmen">+</button></td>' +
    '<td class="l"><b>' + pr(z.p, 0) + '</b><span class="bal">' + bal + '</span></td>';
  z.b.forEach(function (p) { h += '<td>' + pr(p, 0) + '</td>'; });
  h += '<td>' + pr(z.r, 1) + LETZTE[ART][1] + '</td><td>' + z.ab + ' %</td></tr>';
  if (OFFEN[z.t + '|' + z.g]) {
    h += '<tr><td colspan="' + (6 + z.b.length) + '"><div class="detail">' + B[ART].map(function (b, i) {
      return '<div style="--f:' + F[i] + '"><b>' + esc(b[1]) + '</b>' + z.d.filter(function (d) { return d[0] === b[0]; }).map(function (d) {
        return '<p>' + esc(d[1]) + ': ' + esc(d[2]) + '<br><b>' + (d[3] == null ? 'nicht gewertet' : pr(d[3], 1) + ' von ' + d[4] + ' P.') + '</b></p>'; }).join('') + '</div>';
    }).join('') + '</div>' + z.w.map(function (w) { return '<p class="l warn" style="margin:2px 0;white-space:normal">⚠ ' + esc(w) + '</p>'; }).join('') + '</td></tr>';
  }
  return h;
}
function zeigen() {
  var g = el('gruppe').value, ix = ART !== 'e' ? el('index').value : '', s = el('suche').value.trim().toLowerCase(), sauber = el('sauber').checked;
  var z = D[ART].filter(function (x) {
    return (!g || (ART !== 'e' ? x.g === g : x.ix.indexOf(g) >= 0)) && (!ix || x.ix.indexOf(ix) >= 0) &&
           (!s || (x.n + ' ' + x.t).toLowerCase().indexOf(s) >= 0 || radarIsinPasst(s, x.t)) && (!sauber || !x.w.length);
  });
  var mit = z.filter(function (x) { return x.ab >= MIN && x.p != null; }), ohne = z.filter(function (x) { return mit.indexOf(x) < 0; });
  var rang = {}; mit.slice().sort(function (a, b) { return b.p - a.p; }).forEach(function (x, i) { rang[x.t + '|' + x.g] = i + 1; });
  function sort(a, b) { var x = wert(a), y = wert(b); if (x == null) return 1; if (y == null) return -1; return AUF ? x - y : y - x; }
  mit.sort(sort); ohne.sort(sort);
  var sp = [['Punkte', -1]].concat(B[ART].map(function (b, i) { return [b[1], i]; })).concat([[LETZTE[ART][0], -2]]);
  el('kopf').innerHTML = '<tr><th style="cursor:default">Rang</th><th class="l" style="cursor:default">Name</th><th style="cursor:default"></th>' + sp.map(function (c, i) {
    return '<th data-s="' + c[1] + '"' + (i ? '' : ' class="l"') + '>' + esc(c[0]) + (SORT === c[1] ? (AUF ? ' ▲' : ' ▼') : '') + '</th>'; }).join('') + '<th style="cursor:default">Daten</th></tr>';
  el('kopf').querySelectorAll('th[data-s]').forEach(function (th) { th.onclick = function () { var k = +th.dataset.s; if (SORT === k) AUF = !AUF; else { SORT = k; AUF = false; } zeigen(); }; });
  var h = mit.slice(0, ZAHL).map(function (x) { return zeile(x, rang[x.t + '|' + x.g]); }).join('');
  if (ohne.length && mit.length <= ZAHL) h += '<tr><td colspan="11" class="l hinweis" style="background:#f7f7f7">Ohne Rang: zu wenig Daten (' + ohne.length + ')</td></tr>' +
    ohne.slice(0, ZAHL).map(function (x) { return zeile(x, 0); }).join('');
  el('tab').innerHTML = h || '<tr><td colspan="11" class="l hinweis">Keine Treffer.</td></tr>';
  el('mehr').style.display = mit.length > ZAHL ? '' : 'none';
  el('info').textContent = mit.length + ' mit Rang, ' + ohne.length + ' ohne Rang · ' + (ART === 'e' && !g ? 'Punkte für Rendite und Schwankung gelten ggü. dem eigenen Thema, nicht ggü. allen ETFs' : 'Rang gilt innerhalb der Auswahl') + ' · Stand: ' + STAND +
    (ART === 'g' ? ' · Günstig bewertet heißt nicht automatisch kaufenswert' : '') + ' · Sortierhilfe, keine Renditeprognose und keine Anlageberatung. Zeile antippen zeigt die Teilpunkte.';
  el('tab').querySelectorAll('tr.z').forEach(function (tr) { tr.onclick = function (ev) {
    if (ev.target.closest('a')) return; var t = tr.dataset.t; OFFEN[t] = !OFFEN[t]; zeigen(); }; });
  el('tab').querySelectorAll('.plus').forEach(function (b) { b.onclick = function (ev) { ev.stopPropagation();
    if (window.radarPlus) radarPlus(b.dataset.t, b); else if (window.rechnerHinzu) rechnerHinzu(b.dataset.t); }; });
}
document.querySelectorAll('#rk .wahl button').forEach(function (b) { b.onclick = function () { wechseln(b.dataset.a); }; });
['gruppe', 'index', 'sauber'].forEach(function (i) { el(i).onchange = function () { ZAHL = 100; zeigen(); }; });
el('suche').oninput = function () { ZAHL = 100; zeigen(); };
el('mehr').onclick = function () { ZAHL += 100; zeigen(); };
wechseln('a');
window.rankingNeu = zeigen;
})();
</script>
"""
