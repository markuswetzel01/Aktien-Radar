# -*- coding: utf-8 -*-
"""
Super-Finanzrechner: 21 Rechner für Aktien, ETFs, Rendite, Kredit, Immobilien, Steuer und Betrieb.
Ansparen und Auszahlen bleibt im Reiter „Rechner“ (rechner.py). Die Seite liegt in finanzrechner_web/:
kern.js (Formeln), rechner.js (Felder und Oberfläche), stil.css, teil.html.
Läuft komplett im Browser; Eingaben bleiben auf dem Gerät (localStorage, sfr_v1).
"""
import json
import math
from pathlib import Path

WEB = Path(__file__).resolve().parent / "finanzrechner_web"
FINANZ = ("Financial Services",)   # bei Banken und Versicherern sagen Cashflow und Schulden etwas anderes aus


def _z(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _r(v, n=2):
    return None if v is None else round(v, n)


def aktien_daten(df, roh, fx, waehrung_von):
    """Ticker -> [Name, Kurs €, Aktien Mio., Gewinn, Dividende, Buchwert je Aktie in €, Umsatz, operatives Ergebnis,
    freier Cashflow, Nettoschulden in Mio. €]. Fehlende Werte sind None und werden nicht geschätzt."""
    aus = {}
    for _, z in df.iterrows():
        t, w, rk = z["Ticker"], waehrung_von(z["Ticker"]), roh.get(z["Ticker"]) or {}
        mk, kurs = _z(z.get("Marktkap_Mrd_EUR")), _z(z.get("Kurs"))
        if w not in fx or not mk or not kurs:
            continue
        kurs /= fx[w]
        mk *= 1000 * (rk.get("fa") or 1)          # ganze Firma, auch bei mehreren Aktiengattungen
        fw = rk.get("fw") or ""
        # Bilanz in anderer Währung als der Kurs: KBV und KUV von Yahoo sind dann nicht verlässlich
        gleich = fw.upper() == w.upper()
        pence = w == "GBp"                        # dort steht das KBV bei Yahoo oft hundertfach zu hoch
        finanz = (z.get("Sektor") or "") in FINANZ
        kgv, kbv, kuv, div = (_z(z.get(s)) for s in ("KGV", "KBV", "KUV", "Div_Rendite"))
        umsatz = mk / kuv if gleich and kuv and kuv > 0 else None
        opm, fcf, schuld, cash = (_z(rk.get(s)) for s in ("opm", "fcf", "schuld", "cash"))
        in_eur = not finanz and fw in fx
        aus[t] = [z["Name"], _r(kurs, 4), _r(mk / kurs, 3), _r(kurs / kgv) if kgv and kgv > 0 else None,
                  _r(kurs * div / 100) if div else None, _r(kurs / kbv) if gleich and not pence and kbv and kbv > 0 else None,
                  _r(umsatz, 0), _r(umsatz * opm, 0) if umsatz and opm is not None and not finanz else None,
                  _r(fcf / fx[fw] / 1e6, 0) if in_eur and fcf is not None else None,
                  _r((schuld - cash) / fx[fw] / 1e6, 0) if in_eur and schuld is not None and cash is not None else None]
    return aus


def html(aktien=None):
    """HTML-Abschnitt für den Reiter; muss nach TABS_TEIL stehen (nutzt radarTab)."""
    def datei(n):
        return (WEB / n).read_text(encoding="utf-8")
    daten = json.dumps(aktien or {}, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return (f"<style>{datei('stil.css')}</style>{datei('teil.html')}<script>window.FIN_AKTIEN = {daten};</script>"
            f"<script>{datei('kern.js')}</script><script>{datei('rechner.js')}</script>")
