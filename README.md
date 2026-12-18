# Aktien-Radar

Relative Stärke nach Levy (RSL, 130 Tage) und 4-Wochen-Momentum für Aktien weltweit,
ETFs, Rohstoffe, Währungen und Krypto. Kursdaten: Yahoo Finance. Keine Anlageberatung.

- Seite: https://markuswetzel01.github.io/Aktien-Radar/
- Läuft automatisch jeden Montagmorgen; manuell über **Actions → Aktien-Radar → Run workflow**.
- Aktienliste anpassen: `tickers.csv` (Spalten `ticker,name,region,immer`).
- Lokal unter Windows: `start.bat` (liegt im Dropbox-Ordner, nicht hier).

## Screener

Oben auf der Seite: Filter nach Momentum/Trend, Bewertung (KGV, KBV, KUV, Dividende),
Qualität (EK-Rendite, Marge, Verschuldung, Wachstum) und Größe/Liquidität.
Universum: S&P 500, Nasdaq-100, DAX, MDAX, SDAX, SMI, FTSE 100 und weitere europäische
Leitindizes (CAC 40, AEX, IBEX 35, FTSE MIB, OMX Stockholm 30, OMX Kopenhagen 25, BEL 20)
sowie die eigene `tickers.csv`.

- Parameter werden im Browser eingestellt und pro Gerät gemerkt; eigene Vorlagen mit ★.
- **Einstellungen übertragen** erzeugt einen Text, den man auf PC, MacBook oder iPad einfügt.
- Vorlagen für alle Geräte: `screener_parameter.json` (wird beim nächsten Lauf übernommen).
- Indizes an- oder abschalten: `INDIZES_LADEN` in `aktien_radar.py`.
- Fundamentaldaten (Yahoo) werden 7 Tage zwischengespeichert; der erste Lauf dauert länger.
