# -*- coding: utf-8 -*-
"""Zusätzliche Kennzahlen für die umschaltbaren Chart-Achsen (alle nur aus Kursen, damit Favoriten ihre Spur behalten)."""
import pandas as pd

LANG, KURZ, HALBJAHR = 250, 20, 125      # 12 Monate, 4 Wochen, 6 Monate in Handelstagen
LEER = [None] * 5


def tabelle(k, eur=None, welt=None, rsl_tage=130):
    """Je Handelstag: 12M-Rendite ohne letzten Monat %, Schwankung 6M % p. a., Rendite 6M %,
    RSL und 4W-Momentum im Verhältnis zum Welt-ETF (beides in EUR)."""
    t = pd.DataFrame(index=k.index)
    t["m12"] = (k.shift(KURZ) / k.shift(LANG) - 1) * 100
    tage = 365 if (k.index[-60:].dayofweek >= 5).any() else 252     # Krypto handelt auch am Wochenende
    t["vola"] = k.pct_change().rolling(HALBJAHR).std() * tage ** 0.5 * 100
    t["r6"] = (k / k.shift(HALBJAHR) - 1) * 100
    if eur is None or welt is None:
        t["wrsl"] = t["wmom"] = float("nan")
    else:
        rel = eur / welt.reindex(eur.index, method="ffill")
        t["wrsl"] = rel / rel.rolling(rsl_tage).mean()
        t["wmom"] = rel / rel.shift(KURZ)
    return t


def werte(t, zurueck):
    """Eine Zeile der Tabelle als Liste für die Seite; fehlende Werte = None."""
    z = t.iloc[len(t) - 1 - zurueck]
    return [None if pd.isna(v) or abs(v) == float("inf") else round(float(v), n) for v, n in zip(z, (1, 1, 1, 4, 4))]
