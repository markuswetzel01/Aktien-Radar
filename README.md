# Aktien-Radar

Relative Stärke nach Levy (RSL, 130 Tage) und 4-Wochen-Momentum für Aktien weltweit,
ETFs, Rohstoffe, Währungen und Krypto. Kursdaten: Yahoo Finance. Keine Anlageberatung.

- Seite: https://markuswetzel01.github.io/Aktien-Radar/
- Läuft automatisch jeden Montagmorgen; manuell über **Actions → Aktien-Radar → Run workflow**.
- Aktienliste anpassen: `tickers.csv` (Spalten `ticker,name,region,immer`).
- Logo und App-Name („Deine Super-Finanz-App“): `icons/`, `manifest.json`.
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

## Eigene ETFs im ETF-Screener

Datei `etf_eigene.csv` auf GitHub öffnen, Stift-Symbol, eine Zeile je ETF ergänzen, „Commit changes“.
Nötig ist nur die ISIN; Thema, Name, TER (in %) und Fondsgröße (Mio. €) sind optional:

    isin,thema,name,ter,groesse_mio
    IE0002Y8CX98,Verteidigung,WisdomTree Europe Defence UCITS ETF EUR Unhedged Acc,0.40,4347
    IE00BK5BQT80,,,,

Das Xetra-Kürzel wird automatisch gesucht. Eigene ETFs stehen im Screener unter „Eigene ETFs“
und, falls angegeben, zusätzlich in ihrem Thema. Die Seite wird nach dem Speichern neu gebaut (5–10 Minuten).

Fehlende Angaben (Name, TER, Fondsgröße, Ausschüttung, Replikation) holt
Actions > „ETF-Liste recherchieren“ > Run workflow > „Nur eigene ETFs ergänzen“ von justETF
(eine Seite je ETF, nur bei manuellem Start). Selbst eingetragene Werte bleiben unverändert.
„Alles neu“ recherchiert zusätzlich die Top 5 je Thema neu. Danach wird die Seite automatisch neu gebaut.

## Chartanalyse

Reiter „Chartanalyse“: Tageskerzen der letzten ca. 6 Monate mit GD 20/50/200 und MACD (12/26/9).
Automatisch erkannt: Unterstützungen und Widerstände (mind. zweimal berührt), Doppelboden/Doppeltop
mit Nackenlinie und Ungültigkeitsmarke, fallende/steigende Trendlinie samt Ausbruch, bullische und bärische
MACD-Divergenz. Unter jedem Chart steht eine kurze Signalliste.

Werte und eigene Markierungen in `chartanalyse.json`:

    "werte":   [{"ticker": "SPY", "name": "S&P 500 (SPY)"}, ...]
    "manuell": {"SPY": {
        "linien":  [{"preis": 745.67, "text": "Wochen-Widerstand", "farbe": "#7b2cbf", "strich": "dash"}],
        "notizen": [{"datum": "2026-12-17", "preis": 687.76, "text": "2. Boden"}],
        "aus":     ["niveaus", "doppelboden", "doppeltop", "trendlinie", "divergenz", "gd"]}}

`aus` blendet automatische Teile aus. Empfindlichkeit (Toleranzen, Zeitraum) oben in `chartanalyse.py`.
Einzeln testen: `python chartanalyse.py SPY ^GDAXI` erzeugt `chartanalyse.html`.

## Rechner

Reiter „Rechner“: Positionen mit „+“ aus Aktien- oder ETF-Screener übernehmen (Kurs in EUR aus dem letzten Lauf),
Anzahl und eigene Renditeannahme eintragen, dazu Cash, Sparrate, Jahre bis zur Entnahme und Netto-Entnahme.
Ergebnis in drei Szenarien (Annahme ±2 Prozentpunkte) mit Abgeltungsteuer, Teilfreistellung,
Sparerpauschbetrag und Inflation. Startwerte sind neutrale Beispiele; eigene Eingaben bleiben nur im Browser,
„Eingaben übertragen“ für andere Geräte.

## Musterdepots

Reiter „Musterdepots“: 8 Depots (umbenennbar) mit je 200.000 € Start. Kaufen über „+“ in den Screenern,
Stückzahl eingeben; Kurs aus dem letzten Lauf. Verkaufen teilweise oder ganz, optional Ordergebühr und Vergleichs-ETF.
Bei jedem Öffnen nach einem neuen Lauf wird ein Punkt im Wertverlauf gespeichert. Daten nur im Browser,
„Depots übertragen“ für andere Geräte.

### Musterdepots auf GitHub speichern

Einmalig einen persönlichen Schlüssel anlegen: GitHub > Settings > Developer settings > Personal access tokens >
Fine-grained tokens > Generate new token. Repository access: „Only select repositories“ > Aktien-Radar.
Permissions > Repository permissions > Contents: „Read and write“. Den Schlüssel (github_pat_…) im Reiter
„Musterdepots“ unter „Speichern auf GitHub“ eintragen – auf jedem eigenen Gerät einmal. Er bleibt nur im Browser.
Die Depots liegen dann in `musterdepots.json` (öffentlich lesbar); der wöchentliche Lauf liest sie nur.

## Top & Flop

Reiter „Top & Flop“: je 5 beste und schlechteste liquide Aktien und ETFs für Vorwoche, 3 Monate und seit Start
der Screener (18.12.2026, `START` in `topflop.py`). Wird bei jedem Lauf neu berechnet.

## Analyse-Plattform

Oben rechts „Analyse öffnen mit“: Yahoo Finance, onvista, finanzen.net, wallstreet-online oder justETF.
Gilt für alle Klicks auf Namen (Screener, Top & Flop, Chart-Punkte); Auswahl wird pro Gerät gemerkt.
Mit ISIN öffnet sich direkt die Seite des Werts, sonst die Suche nach dem Namen. ISINs: ETFs aus justETF, Xetra-Aktien aus der Liste der Deutschen Börse, übrige Aktien über Wikidata (isin.py; bei mehreren Aktiengattungen keine ISIN, Prüfziffer geprüft).
Die Daten kommen weiterhin von Yahoo und justETF.
