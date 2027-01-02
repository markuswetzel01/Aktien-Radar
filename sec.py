# -*- coding: utf-8 -*-
"""
Ältere Geschäftsjahre von US-Firmen aus den Pflichtberichten an die US-Börsenaufsicht SEC (data.sec.gov, kostenlos, etwa ab 2009).

Yahoo bleibt Grundlage. SEC-Jahre kommen nur dazu, wenn sie in gemeinsamen Jahren zu den vorhandenen Zahlen passen
(Abweichung höchstens TOLERANZ). So wandert die Reihe von Posten zu Posten zurück, auch wenn eine Firma den Umsatz
früher unter einem anderen Namen gemeldet hat. Passt nichts, bleibt das Jahr leer.
Zuordnung Ticker -> Firmennummer (CIK): sec_cik.csv, neue S&P-500-Firmen aus einer öffentlichen Liste auf GitHub.
"""
import csv
import io
import json
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

ORDNER = Path(__file__).resolve().parent
LISTE_URL = "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv"
KOPF = {"User-Agent": "research-script/1.0", "Accept-Encoding": "gzip"}
PAUSE = 0.15          # Sekunden zwischen zwei Abrufen; die SEC erlaubt höchstens 10 je Sekunde
TOLERANZ = 0.03
FORMULARE = ("10-K", "20-F", "40-F")
POSTEN = {
    "umsatz": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet",
               "RevenueFromContractWithCustomerIncludingAssessedTax", "RevenuesNetOfInterestExpense", "SalesRevenueGoodsNet",
               "SalesRevenueServicesNet", "RegulatedAndUnregulatedOperatingRevenue", "ElectricUtilityRevenue",
               "RealEstateRevenueNet", "HealthCareOrganizationRevenue"],
    "gewinn": ["NetIncomeLossAvailableToCommonStockholdersBasic", "NetIncomeLoss", "ProfitLoss"],
    "eps": ["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted", "IncomeLossFromContinuingOperationsPerDilutedShare"],
    "stueck": ["WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfShareOutstandingBasicAndDiluted"],
}
POSTEN["cfo"] = ["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"]
POSTEN["capex"] = ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets",
                   "PaymentsToAcquireOtherPropertyPlantAndEquipment", "PaymentsForCapitalImprovements"]
# Schulden und flüssige Mittel meldet jede Firma anders zerlegt. Es zählt die Summe, die in mindestens zwei Jahren zu Yahoo passt.
# Fehlt in einem älteren Jahr ein Teil der Summe, bleibt das Jahr leer.
_KURZ = ([], ["CommercialPaper"], ["ShortTermBorrowings"])
_MIETE = ([], ["OperatingLeaseLiability"], ["FinanceLeaseLiability"], ["OperatingLeaseLiability", "FinanceLeaseLiability"],
          ["OperatingLeaseLiabilityCurrent", "OperatingLeaseLiabilityNoncurrent"])
SUMMEN = {
    "schuld": [b + k + m for b in (["LongTermDebt"], ["LongTermDebtNoncurrent", "LongTermDebtCurrent"], ["LongTermDebtNoncurrent", "DebtCurrent"],
                                   ["LongTermDebtAndCapitalLeaseObligations", "DebtCurrent"], ["LongTermDebtNoncurrent"],
                                   ["LongTermDebtAndCapitalLeaseObligations", "LongTermDebtAndCapitalLeaseObligationsCurrent"],
                                   ["DebtLongtermAndShorttermCombinedAmount"]) for k in _KURZ for m in _MIETE],
    "cash": [["CashAndCashEquivalentsAtCarryingValue"] + k for k in ([], ["ShortTermInvestments"], ["MarketableSecuritiesCurrent"],
             ["AvailableForSaleSecuritiesDebtSecuritiesCurrent"], ["AvailableForSaleSecuritiesCurrent"])]
            + [["CashCashEquivalentsAndShortTermInvestments"]],
}
_CIK, _SPERRE, _LETZTER, _PECH = {}, threading.Lock(), [0.0], [0]   # _PECH: Fehlschläge in Folge


def _holen(url):
    import gzip
    with _SPERRE:
        warten = _LETZTER[0] + PAUSE - time.time()
        if warten > 0:
            time.sleep(warten)
        _LETZTER[0] = time.time()
    with urllib.request.urlopen(urllib.request.Request(url, headers=KOPF), timeout=30) as r:
        roh = r.read()
        return gzip.decompress(roh) if r.headers.get("Content-Encoding") == "gzip" else roh


def cik(ticker):
    if not _CIK:
        karte = {}
        try:
            for z in csv.DictReader(io.StringIO(_holen(LISTE_URL).decode("utf-8"))):
                karte[z["Symbol"].replace(".", "-")] = int(z["CIK"])
        except Exception as e:
            print(f"SEC: S&P-500-Liste nicht geladen ({e}), nutze nur sec_cik.csv.")
        with open(ORDNER / "sec_cik.csv", encoding="utf-8") as f:
            karte.update({z["ticker"]: int(z["cik"]) for z in csv.DictReader(f)})
        _CIK.update(karte)
    return _CIK.get(ticker)


def _passt(a, b, klein=0.0):
    return abs(a - b) <= max(TOLERANZ * max(abs(a), abs(b)), klein)


def jahreswerte(fakten, posten, einheit, jahr, splitfaktor=None):
    """Jahr -> (Wert, Ende) je Posten; es zählt der zuletzt eingereichte Bericht. splitfaktor(Datum): Splits seit der Einreichung."""
    aus = {}
    for e in ((fakten.get(posten) or {}).get("units") or {}).get(einheit, []):
        if not (e.get("form") or "").startswith(FORMULARE) or not e.get("start"):
            continue
        ende = pd.Timestamp(e["end"])
        if not 345 <= (ende - pd.Timestamp(e["start"])).days <= 380:
            continue
        alt = aus.get(jahr(ende))
        if alt is None or e["filed"] > alt[2]:
            aus[jahr(ende)] = (float(e["val"]) * (splitfaktor(e["filed"]) if splitfaktor else 1), e["end"], e["filed"])
    return {j: v[:2] for j, v in aus.items()}


def stichtagswerte(fakten, posten, einheit, jahr, enden):
    """Bestandswerte zum Ende des Geschäftsjahres: Jahr -> (Wert, Ende). enden: Jahr -> ISO-Datum."""
    aus = {}
    for e in ((fakten.get(posten) or {}).get("units") or {}).get(einheit, []):
        if not (e.get("form") or "").startswith(FORMULARE) or e.get("start"):
            continue
        j = jahr(pd.Timestamp(e["end"]))
        if j not in enden or abs((pd.Timestamp(enden[j]) - pd.Timestamp(e["end"])).days) > 10:
            continue
        if j not in aus or e["filed"] > aus[j][2]:
            aus[j] = (float(e["val"]), e["end"], e["filed"])
    return {j: v[:2] for j, v in aus.items()}


def summen(teile):
    """Summe je Jahr, nur für Jahre, in denen alle Teile gemeldet sind."""
    gemeinsam = set.intersection(*(set(t) for t in teile)) if teile else set()
    return {j: (sum(t[j][0] for t in teile), teile[0][j][1]) for j in gemeinsam}


def kette(basis, reihen, klein=0.0):
    """basis: Jahr -> Wert. Ergänzt fehlende Jahre aus reihen, sofern der nächstliegende gemeinsame Jahreswert passt."""
    werte, neu = dict(basis), {}
    weiter = True
    while weiter:
        weiter = False
        for r in reihen:
            gemeinsam = [j for j in r if j in werte]
            fehlt = [j for j in r if j not in werte]
            if not gemeinsam or not fehlt:
                continue
            j = min(gemeinsam)                      # Übergang zu den älteren Jahren
            if not _passt(r[j][0], werte[j], klein):
                continue
            for x in fehlt:
                werte[x] = r[x][0]
                neu[x] = r[x]
            weiter = True
    return neu


def jahre(ticker, waehrung, basis, jahr, splits, stichtage=None):
    """basis: {"umsatz": {Jahr: Wert}, "gewinn": ..., "eps": ..., "stueck": ..., "cfo", "capex", "schuld", "cash"} aus Yahoo.
    stichtage: Jahr -> ISO-Datum der Yahoo-Jahre, für die Bestandswerte.
    Liefert Jahr -> {"ende": ISO-Datum, Posten: Wert}, nur Jahre vor dem ältesten Yahoo-Jahr, und das Verhältnis
    Gewinn je Aktie Yahoo/SEC im jüngsten gemeinsamen Jahr (None, wenn keines da ist)."""
    nummer = cik(ticker)
    if not nummer or _PECH[0] >= 10:               # SEC nicht erreichbar: nicht für jede Aktie erneut warten
        return {}, None
    try:
        daten = json.loads(_holen(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{nummer:010d}.json"))
        _PECH[0] = 0
    except Exception as e:
        if isinstance(e, urllib.error.HTTPError) and e.code == 404:   # Firma meldet keine maschinenlesbaren Zahlen
            return {}, None
        _PECH[0] += 1
        if _PECH[0] == 10:
            print(f"SEC: 10 Abrufe in Folge gescheitert ({e}), ältere Jahre fehlen in diesem Lauf.")
        raise
    fakten = (daten.get("facts") or {}).get("us-gaap") or {}

    def seit(filed):
        return float(splits[splits.index > pd.Timestamp(filed)].prod()) if splits is not None and len(splits) else 1.0
    art = {"umsatz": (waehrung, None, 0), "gewinn": (waehrung, None, 0), "stueck": ("shares", seit, 0),
           "eps": (f"{waehrung}/shares", lambda d: 1 / seit(d), 0.011), "cfo": (waehrung, None, 0), "capex": (waehrung, None, 0)}
    aus, verhaeltnis, erstes = {}, None, min(j for w in basis.values() for j in w)
    for name, (einheit, faktor, klein) in art.items():
        reihen = [jahreswerte(fakten, p, einheit, jahr, faktor) for p in POSTEN[name]]
        if name == "eps":
            gemeinsam = [j for j in reihen[0] if basis[name].get(j) and reihen[0][j][0]]
            verhaeltnis = basis[name][max(gemeinsam)] / reihen[0][max(gemeinsam)][0] if gemeinsam else None
        for j, (wert, ende) in kette(basis.get(name) or {}, reihen, klein).items():
            if j < erstes:
                aus.setdefault(j, {"ende": ende})[name] = wert
    enden = {**(stichtage or {}), **{j: w["ende"] for j, w in aus.items()}}
    for name, moeglich in SUMMEN.items():
        b, einzeln = basis.get(name) or {}, {}
        if len(b) < 2:
            continue
        for p in {p for m in moeglich for p in m}:
            einzeln[p] = stichtagswerte(fakten, p, waehrung, jahr, enden)
        bester = {}
        for m in moeglich:
            r = summen([einzeln[p] for p in m])
            gemeinsam = [j for j in r if j in b]
            if len(gemeinsam) >= 2 and all(_passt(r[j][0], b[j]) for j in gemeinsam) and len(r) > len(bester):
                bester = r
        for j, (wert, _) in bester.items():
            if j in aus:
                aus[j][name] = wert
    return {j: w for j, w in aus.items() if "umsatz" in w or "eps" in w}, verhaeltnis
