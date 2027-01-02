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
- Steht die Bilanz in einer anderen Währung als der Kurs (z. B. TSM, ASML in den USA), rechnet Yahoo KBV, KUV und Dividendenrendite teils falsch; `fremde_bilanz()` in `screener.py` stellt das richtig.

## Werte hinzufügen (WKN oder ISIN)

In beiden Screenern oben „Wert hinzufügen“: WKN oder ISIN eingeben, fertig (`eigene.py`). Ob Aktie oder ETF, erkennt die App selbst.
Nötig ist einmal je Gerät der GitHub-Schlüssel der Musterdepots. Aktien landen in `aktien_eigene.csv`, ETFs in `etf_eigene.csv`
(beide öffentlich lesbar); das Speichern startet den Neubau (etwa 3 Minuten). Mit × entfernen.
WKN und Name kommen aus der Xetra-Liste der Deutschen Börse; was dort fehlt, geht nur per ISIN und wird bei Yahoo gesucht.
Fehlende ETF-Angaben (Kosten, Größe) holt der Neubau einmalig von justETF.

## Eigene ETFs im ETF-Screener

Am einfachsten in der App, siehe „Werte hinzufügen“. Von Hand geht es weiterhin: Datei `etf_eigene.csv` auf GitHub öffnen, Stift-Symbol, eine Zeile je ETF ergänzen, „Commit changes“.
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

Reiter „Chartanalyse“: jede Aktie und jeder ETF aus dem Radar (Suchfeld oder „+“ → Chartanalyse in den Screenern),
dazu die Zusatzwerte aus `chartanalyse.json` (z. B. Indizes). Tageskerzen mit GD 20/50/200 und MACD, Zeitraum 3 M / 6 M / 1 J.
Automatisch erkannt: Unterstützungen/Widerstände, Doppelboden/-top mit Nackenlinie, Trendlinien samt Ausbruch,
MACD-Divergenz; daneben Kennzahlen aus den Screenern.

Eigene Analyse: Linien zeichnen (✏️, mit Apple Pencil direkt – der Finger verschiebt nur), waagerechte Linien per Preis, Notiz, automatische Teile ausblenden.
Gespeichert in `analysen.json` auf GitHub (gleicher Schlüssel wie bei den Musterdepots), ohne Schlüssel nur im Browser.

„Claude fragen“ öffnet Claude mit allen Daten des Charts, der Kennzahlen und der eigenen Analyse und bittet um eine
neutrale Einschätzung (keine Empfehlung). Der Text wird zusätzlich in die Zwischenablage kopiert.

Kursdaten je Wert liegen nach dem Lauf in `ca/` (nur auf der Seite, nicht im Repository).

## Historische Bewertung

Reiter „Bewertung“ (`bewertung.py`, Seite in `bewertung_teil.html`): Gewinn, KGV, Umsatz und KUV je Geschäftsjahr mit Veränderung zum Vorjahr,
heutigem Stand und Schätzungen für zwei Jahre. Aufruf über die Suche oder „+“ → „Historische Bewertung“ in den Screenern.
Yahoo liefert die letzten vier Geschäftsjahre, `sec.py` ergänzt bei US-Firmen ältere Jahre (ab etwa 2008) aus den Jahresberichten an die SEC,
sofern sie in gemeinsamen Jahren zu Yahoo passen. Fehlende Jahre bleiben leer. Neue US-Firmen außerhalb des S&P 500 in `sec_cik.csv` eintragen. Dazu freier Cashflow, Schulden (gesamt und netto), Dividende und Aktienzahl; Cashflow und Schulden nicht bei Banken und Versicherern. Beträge in der Bilanzwährung,
Kurse mit dem Devisenkurs des jeweiligen Tages umgerechnet. Die Zahlen liegen im Fundamentaldaten-Cache und nach dem Lauf in `bewertung.json` (nur auf der Seite).

## Rechner

Reiter „Rechner“ (Kapitalanlagenrechner) mit zwei Teilen: „Ansparen“ (Positionen per „+“ mit Kurs aus dem letzten Lauf,
Kapital, Sparrate mit jährlicher Steigerung, Einmalzahlungen, Vorabpauschale) und „Auszahlen“ (Rate fest, Dauer fest,
Kapital erhalten). Szenarien verschieben alle Renditen um eine Abweichung in Prozentpunkten. Beim Übergang wird das Depot
nicht verkauft, die Steuer fällt anteilig bei den Auszahlungen an. Den Basiszins jedes Jahr im Januar prüfen (`STANDARD` in `rechner.py`).
Startwerte sind neutrale Beispiele; eigene Eingaben bleiben nur im Browser, „Eingaben übertragen“ für andere Geräte.

## Finanzrechner

Reiter „Finanzrechner“ (`finanzrechner.py`, Seite in `finanzrechner_web/`): 23 Rechner für Aktien, ETFs, Rendite, Kredit,
Immobilien, Steuer und Betrieb. „+“ → „Aktie bewerten“ in den Screenern übernimmt Kurs und Firmenzahlen aus dem letzten Lauf;
fehlende Werte bleiben leer, eine fehlende Dividende zählt als 0. Der „Verkaufsrechner“ holt Stückzahl, Einkaufspreis und Kurs aus „Mein Depot“ (`meinDepotPositionen`), rein im Browser. Jedes Jahr prüfen: Basiszins (`vorabpauschale` in `rechner.js`), Einkommensteuertarif und
Soli-Freigrenze (`tarif` und `soli` in `kern.js`), Beitragssätze, Beitragsbemessungsgrenzen und Pauschalen (`SV` in `kern.js`).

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
Gilt für alle Klicks auf Namen (Screener, Top & Flop, Chart-Punkte, Musterdepots); Auswahl wird pro Gerät gemerkt.
Mit ISIN öffnet sich direkt die Seite des Werts, sonst die Suche nach dem Namen. ISINs: ETFs aus justETF, Xetra-Aktien aus der Liste der Deutschen Börse, übrige Aktien über Wikidata (isin.py; bei mehreren Aktiengattungen keine ISIN, Prüfziffer geprüft).
Die Daten kommen weiterhin von Yahoo und justETF.

## Suche mit WKN

Alle Suchfelder finden auch WKNs ausländischer Werte (`wkn.py`, Quelle: Xetra-Liste der Deutschen Börse).
Fehlt eine WKN, in `ERGAENZT` in `wkn.py` von Hand eintragen. Wie viele Werte zugeordnet sind, steht im Protokoll des Laufs („WKN: … von …“).

## Ranking

`ranking.py` bewertet Dividendenaktien und ETFs mit je 100 Punkten (Reiter „Ranking“). Grenzen und Gewichte stehen in den Funktionen `aktie()` und `etfs()`, die Regeln zeigt die Seite selbst an. Fehlende Werte werden nicht als 0 gezählt, unter 70 % Datenabdeckung gibt es keinen Rang.

## Mein Depot

`mein_depot.py`: echte Bestände mit Krisen-Ampel (Rückgang vom Höchststand, bereinigt um Käufe und Verkäufe). Die Bestände liegen im Browser und werden nie in dieses Repository geschrieben. Je Gerät zuschaltbar: Abgleich über das private Repository `Mein-Depot`; vor jedem Schreiben wird geprüft, dass es privat ist.

## Startseite und Gruppen

`startseite.py`: Übersicht mit Krisen-Ampel, Musterdepots ggü. Welt-ETF, Märkten und Marktbreite. Die Reiter sind in Start, Finden, Prüfen und Mein Geld gruppiert (`TABS_TEIL` in `rechner.py`).

## Gestaltung

`design.py`: Farben, Schrift und Kopfbereich der ganzen App an einer Stelle (Schrift Archivo, Lizenz in `schrift/`).

## Chart-Achsen umschalten

Über jedem Chart steht eine Auswahl, sie gilt für alle Charts und wird pro Gerät gemerkt:
Klassik (RSL / Momentum), Gegen den Weltmarkt (Vergleich mit SPYY in EUR), Langer / kurzer Trend, Rendite / Schwankung.
Favoriten behalten Stern und 8-Wochen-Spur; die Tabelle oben zeigt ihre Einstufung bei allen vier Paaren.
Berechnung in `achsen.py`, Namen und Grenzen in `RADAR_PAARE` in `aktien_radar.py`.

## Claude fragen

Der Knopf in der Navigationsleiste öffnet ein Fragefeld (`claude_frage.py`). Claude startet mit der Frage und, falls im Radar vorhanden, den Kurszahlen dazu. Depotwerte werden nie übergeben.
