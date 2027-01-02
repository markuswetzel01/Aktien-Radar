"""ISINs für Aktien ohne Xetra-Eintrag (USA, übriges Europa).

Quelle: Wikidata (Börsenzulassung mit Tickersymbol + ISIN), eine Abfrage je Lauf.
Bei Ausfall wird der letzte Stand aus wikidata_isin.json genutzt.
Hat ein Ticker an seiner Börse mehrere ISINs (z. B. Aktiengattungen), bleibt er ohne ISIN
(Link sucht dann nach dem Namen) — lieber kein Link als ein falscher.
Jede ISIN wird zusätzlich über die Prüfziffer geprüft.
"""
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

CACHE = Path(__file__).resolve().parent / "wikidata_isin.json"

# Yahoo-Endung -> Wikidata-Börsen
BOERSEN = {
    "":    ["Q13677", "Q82059"],              # NYSE, Nasdaq
    ".L":  ["Q171240"],                       # London
    ".PA": ["Q2385849", "Q842108"],           # Euronext Paris, Euronext
    ".AS": ["Q478720", "Q842108"],            # Amsterdam
    ".BR": ["Q1146518", "Q842108"],           # Brüssel
    ".LS": ["Q2415561", "Q842108"],           # Lissabon
    ".MI": ["Q936563"],                       # Mailand
    ".SW": ["Q661834"],                       # SIX
    ".MC": ["Q617426"],                       # Madrid
    ".ST": ["Q1019992"],                      # Stockholm
    ".CO": ["Q1019983"],                      # Kopenhagen
    ".HE": ["Q581755"],                       # Helsinki
    ".OL": ["Q909158"],                       # Oslo
    ".DE": ["Q151139"],                       # Frankfurt
}


# Von Hand ergänzt, weil Wikidata hier mehrdeutig ist
ERGAENZT = {"GOOGL": "US02079K3059", "GOOG": "US02079K1079", "AVGO": "US11135F1012", "BRK-B": "US0846707026",
            "CMCSA": "US20030N1019", "SHOP": "CA82509L1076", "HPQ": "US40434L1052", "MRVL": "US5738741041",
            "SHEL.L": "GB00BP6MXD84", "SHELL.AS": "GB00BP6MXD84", "IREN": "AU0000185993", "TSM": "US8740391003"}


def gueltig(isin):
    """ISO 6166: 2 Buchstaben, 9 Zeichen, Prüfziffer (Luhn über die Zifferndarstellung)."""
    if not isinstance(isin, str) or len(isin) != 12 or not isin.isalnum():
        return False
    if not isin[:2].isalpha() or not isin[-1].isdigit():
        return False
    ziffern = "".join(str(int(c, 36)) for c in isin.upper()[:-1])
    summe = 0
    for i, c in enumerate(reversed(ziffern)):
        n = int(c) * (2 if i % 2 == 0 else 1)
        summe += n - 9 if n > 9 else n
    return (10 - summe % 10) % 10 == int(isin[-1])


def _norm(t):
    return re.sub(r"[\s.\-/]", "", t.split(":")[-1]).upper()


def _wikidata():
    alle = sorted({q for qs in BOERSEN.values() for q in qs})
    q = ("SELECT ?ex ?t ?isin WHERE { VALUES ?ex {%s} ?item p:P414 ?st. ?st ps:P414 ?ex; pq:P249 ?t. "
         "?item wdt:P946 ?isin. }" % " ".join("wd:" + x for x in alle))
    url = "https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(q)
    req = urllib.request.Request(url, headers={
        "User-Agent": "Aktien-Radar/1.0 (https://github.com/markuswetzel01/Aktien-Radar)",
        "Accept": "application/sparql-results+json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        daten = json.load(r)
    zeilen = [[b["ex"]["value"].rsplit("/", 1)[-1], b["t"]["value"], b["isin"]["value"].strip().upper()]
              for b in daten["results"]["bindings"]]
    if len(zeilen) < 1000:
        raise ValueError(f"nur {len(zeilen)} Zeilen")
    return zeilen


def isins(tickers):
    try:
        zeilen = _wikidata()
        CACHE.write_text(json.dumps(zeilen, separators=(",", ":")), encoding="utf-8")
        print(f"ISIN: {len(zeilen)} Einträge von Wikidata.")
    except Exception as e:
        try:
            zeilen = json.loads(CACHE.read_text(encoding="utf-8"))
            print(f"ISIN: Wikidata nicht erreichbar ({e}), nutze letzten Stand ({len(zeilen)}).")
        except Exception:
            print(f"ISIN: Wikidata nicht erreichbar ({e}), kein Stand vorhanden.")
            return {}
    karte = {}   # (Börse, Ticker) -> {ISINs}
    for ex, t, i in zeilen:
        if gueltig(i):
            karte.setdefault((ex, _norm(t)), set()).add(i)

    def suche(boersen, sym):
        treffer = set()
        for ex in boersen:
            treffer |= karte.get((ex, sym), set())
        return treffer

    ergebnis = {}
    for tk in tickers:
        m = re.match(r"^(.*?)(\.[A-Z]{1,2})?$", tk)
        sym, endung = m.group(1), m.group(2) or ""
        if endung not in BOERSEN:
            continue
        treffer = suche(BOERSEN[endung], _norm(sym))
        if not treffer and "-" in sym:                 # z. B. NOVO-B.CO -> NOVO
            treffer = suche(BOERSEN[endung], _norm(sym.split("-")[0]))
        if len(treffer) == 1:
            ergebnis[tk] = treffer.pop()
    print(f"ISIN: {len(ergebnis)} von {len(tickers)} Aktien zugeordnet.")
    return ergebnis
