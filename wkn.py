"""WKN je ISIN aus der Xetra-Instrumentenliste der Deutschen Börse.

Bei deutschen Werten steckt die WKN in der ISIN, bei ausländischen nicht. Diese Zuordnung schließt die Lücke.
Ist die Liste nicht abrufbar, gilt der letzte Stand aus wkn_cache.csv. Ohne beides läuft die Seite
wie bisher weiter, dann nur mit ERGAENZT.
"""
import csv
import re
from pathlib import Path

CACHE = Path(__file__).resolve().parent / "wkn_cache.csv"

# Von Hand ergänzt (ISIN -> WKN), falls ein Wert nicht auf Xetra gehandelt wird
ERGAENZT = {"US35671D8570": "896476", "US8740391003": "909800"}   # Freeport-McMoRan, TSMC (US-Aktie)


def normal(w):
    """'000896476' -> '896476'; ungültige Angaben -> ''."""
    w = str(w or "").strip().upper()
    if len(w) == 9 and w.startswith("000"):
        w = w[3:]
    return w if re.fullmatch(r"[A-Z0-9]{6}", w) and re.search(r"\d", w) else ""


def _lesen():
    try:
        with CACHE.open(encoding="utf-8", newline="") as f:
            return {z[0]: z[1] for z in csv.reader(f) if len(z) == 2}
    except OSError:
        return {}


def karte(isin_karte, liste):
    """Ticker -> WKN, nur wo die WKN nicht ohnehin in der ISIN steht. liste: ISIN -> WKN aus der Börsenliste."""
    liste = {i: w for i, w in ((i, normal(w)) for i, w in liste.items()) if w}
    if liste:
        with CACHE.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows(sorted(liste.items()))
    else:
        liste = _lesen()
    alle = {**ERGAENZT, **liste}
    fremd = {t: i for t, i in isin_karte.items() if i and not i.startswith("DE")}
    out = {t: alle[i] for t, i in fremd.items() if i in alle and alle[i] not in i}
    print(f"WKN: {sum(i in alle for i in fremd.values())} von {len(fremd)} ausländischen Werten mit ISIN zugeordnet.")
    return out
