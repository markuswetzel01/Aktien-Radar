"""ISINs für Aktien ohne Xetra-Eintrag (USA, übriges Europa).

Quelle: yfinance (Ticker.isin). ISINs ändern sich praktisch nie, darum dauerhaft
in isin_cache.json; Fehlversuche werden nach FEHL_WARTE_TAGE erneut versucht.
Jede ISIN wird über die Prüfziffer geprüft, damit keine falschen Treffer auf die Seite kommen.
"""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

CACHE = Path(__file__).resolve().parent / "isin_cache.json"
FEHL_WARTE_TAGE = 30
THREADS = 2
MAX_PRO_LAUF = 600   # begrenzt die Laufzeit; der Rest folgt in den nächsten Läufen


def gueltig(isin):
    """ISO 6166: 2 Buchstaben, 9 Zeichen, Prüfziffer (Luhn über die Zifferndarstellung)."""
    if not isinstance(isin, str) or len(isin) != 12 or not isin[:2].isalpha() or not isin[-1].isdigit():
        return False
    if not isin.isalnum():
        return False
    ziffern = "".join(str(int(c, 36)) for c in isin.upper()[:-1])
    summe = 0
    for i, c in enumerate(reversed(ziffern)):
        n = int(c) * (2 if i % 2 == 0 else 1)
        summe += n - 9 if n > 9 else n
    return (10 - summe % 10) % 10 == int(isin[-1])


def _abruf(t):
    import yfinance as yf
    for versuch in range(2):
        try:
            i = (yf.Ticker(t).isin or "").strip().upper()
            return t, i if gueltig(i) else None
        except Exception:
            time.sleep(3 + 5 * versuch)
    return t, None


def isins(tickers):
    try:
        cache = json.loads(CACHE.read_text(encoding="utf-8"))
    except Exception:
        cache = {}
    heute = datetime.now()

    def faellig(t):
        e = cache.get(t)
        if not e:
            return True
        if e.get("isin"):
            return False
        return (heute - datetime.strptime(e.get("stand", "2000-01-01"), "%Y-%m-%d")).days > FEHL_WARTE_TAGE

    neu = [t for t in tickers if faellig(t)][:MAX_PRO_LAUF]
    if neu:
        print(f"ISIN: suche {len(neu)} neu ...")
        ok = 0
        with ThreadPoolExecutor(THREADS) as pool:
            for t, i in pool.map(_abruf, neu):
                cache[t] = {"isin": i, "stand": heute.strftime("%Y-%m-%d")}
                ok += bool(i)
        print(f"ISIN: {ok} gefunden, {len(neu) - ok} ohne Treffer.")
        CACHE.write_text(json.dumps(cache, separators=(",", ":")), encoding="utf-8")
    return {t: cache[t]["isin"] for t in tickers if cache.get(t, {}).get("isin")}
