# -*- coding: utf-8 -*-
"""Startseite: Krisen-Ampel, Musterdepots ggü. Welt-ETF und die Woche an den Märkten. Zeigt nur an, ändert nichts."""
import json

import pandas as pd

WELT = "SPYY.DE"   # thesaurierender Welt-ETF als Vergleich für die Musterdepots
THEMEN = ["Welt", "USA", "Europa", "Deutschland", "Schwellenländer", "Künstliche Intelligenz", "Gold"]


def maerkte(ranking_etfs, topflop_etfs):
    """Median der ETFs je Thema: [[Thema, Woche, 3 Monate], ...]"""
    werte, aus = {r[0]: r for r in topflop_etfs}, []
    for th in THEMEN:
        zeile = [th]
        for i in (2, 3):
            x = [werte[e["t"]][i] for e in ranking_etfs if th in e["ix"] and e["t"] in werte and werte[e["t"]][i] is not None]
            zeile.append(round(float(pd.Series(x).median()), 2) if x else None)
        if zeile[1] is not None:
            aus.append(zeile)
    return aus


def breite(df):
    """Anteil liquider Aktien über der 200-Tage-Linie: [[Region, %, Anzahl], ...]"""
    d = df[df["Liquide"].astype(bool)]
    a = pd.to_numeric(d["Abstand_200T"], errors="coerce")
    t = d["Ticker"].astype(str)
    europa = t.str.contains(r"\.(?:DE|L|PA|AS|MI|MC|SW|ST|CO|BR|HE|OL)$")
    aus = []
    for name, maske in (("Alle", a.notna()), ("USA", ~t.str.contains(r"\.")), ("Europa", europa), ("Deutschland", t.str.endswith(".DE"))):
        x = a[maske & a.notna()]
        if len(x) >= 10:
            aus.append([name, round(float((x > 0).mean() * 100)), len(x)])
    return aus


def html(stand, stand_iso, welt, markt, br, aktien):
    """welt: [[ISO-Datum, Kurs], ...]; aktien: Top-Flop-Zeilen [Ticker, Name, Woche, ...]"""
    a = sorted((r[:3] for r in aktien if r[2] is not None), key=lambda r: -r[2])
    d = {"stand": stand, "iso": stand_iso, "welt": welt, "markt": markt, "breite": br, "top": a[:3], "flop": a[-3:][::-1] if len(a) >= 6 else []}
    return TEIL.replace("__DATEN__", json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))


TEIL = r"""
<style>
#st{font-size:14px}
#st .gitter{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,430px),1fr));gap:14px}
#st .box{border:1px solid #ddd;border-radius:8px;padding:10px 14px;background:#fff}
#st .box h3{margin:0 0 8px;font-size:16px}
#st .ampel{border-left:10px solid var(--f);margin-bottom:14px}
#st .ampel b.gross{font-size:21px;display:block}
#st .ampel p{margin:4px 0}
#st table{border-collapse:collapse;width:100%;font-size:13.5px}
#st th,#st td{padding:5px 4px;border-bottom:1px solid #eee;text-align:right}
#st th{color:#555;font-weight:normal;font-size:12.5px}
#st .l{text-align:left}
#st .plus{color:#1a7f45}#st .minus{color:#b3261e}
#st .hinweis{color:#666;font-size:12.5px}
#st .weiter{border:0;background:none;color:#1a5fb4;cursor:pointer;font-size:13.5px;padding:8px 0 0;text-decoration:underline}
#st .leiste{height:10px;background:#eee;border-radius:5px;overflow:hidden;min-width:90px}
#st .leiste i{display:block;height:100%;background:#1a5fb4}
#st .alt{background:#fff6d6;border:1px solid #e0c060;border-radius:6px;padding:8px 12px}
</style>
<div id="st">
<h2 id="start">Übersicht</h2>
<p id="st-alt" class="alt" hidden></p>
<div id="st-ampel" class="box ampel"></div>
<div class="gitter">
<div class="box"><h3>Musterdepots</h3><div id="st-depots"></div><button class="weiter" data-zu="depots">Zu den Musterdepots</button></div>
<div class="box"><h3>Märkte</h3><div id="st-markt"></div></div>
<div class="box"><h3>Aktien über ihrer 200-Tage-Linie</h3><div id="st-breite"></div></div>
<div class="box"><h3>Stärkste Bewegungen der Woche</h3><div id="st-tf"></div><button class="weiter" data-zu="topflop">Alle Top &amp; Flops</button></div>
</div>
<p class="hinweis" id="st-info"></p>
</div>
<script>
(function () {
var D = __DATEN__;
function el(i) { return document.getElementById('st-' + i); }
function esc(s) { var d = document.createElement('span'); d.textContent = s == null ? '' : s; return d.innerHTML.replace(/"/g, '&quot;'); }
function pr(v, e) { return v == null || !isFinite(v) ? '–' : '<span class="' + (v < 0 ? 'minus' : 'plus') + '">' + (v > 0 ? '+' : '') + v.toLocaleString('de-DE', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + (e || ' %') + '</span>'; }
function welt(ab) {   // Rendite des Welt-ETF seit einem ISO-Datum
  var v = null; D.welt.forEach(function (p) { if (p[0] <= ab) v = p[1]; });
  return v ? (D.welt[D.welt.length - 1][1] / v - 1) * 100 : null;
}
function zeigen() {
  var m = window.meinDepotStatus ? meinDepotStatus() : null, a = el('ampel');
  a.style.setProperty('--f', m ? m.f : '#999');
  a.innerHTML = (m ? '<span class="hinweis">Mein Depot</span><b class="gross">' + esc(m.t) + '</b><p>' + m.dd.toLocaleString('de-DE', { maximumFractionDigits: 1 }) + ' % unter dem Höchststand</p><p>' + esc(m.r) + '</p>' +
    (m.pause ? '<p class="alt">' + esc(m.pause) + '</p>' : '') : '<span class="hinweis">Mein Depot</span><b class="gross">Noch nicht eingerichtet</b><p>Trage deine Bestände ein, dann erscheint hier deine Krisen-Ampel.</p>') +
    '<button class="weiter" data-zu="meindepot">' + (m ? 'Zu meinem Depot' : 'Jetzt einrichten') + '</button>';
  var dp = (window.depotsStatus ? depotsStatus() : []).filter(function (d) { return d.aktiv; });
  el('depots').innerHTML = dp.length ? '<table><tr><th class="l">Depot</th><th>Ergebnis</th><th>Welt-ETF</th><th>Unterschied</th></tr>' + dp.map(function (d) {
    var w = welt(d.iso);
    return '<tr><td class="l">' + esc(d.name) + '<br><span class="hinweis">seit ' + d.iso.split('-').reverse().join('.') + '</span></td><td>' + pr(d.perf) + '</td><td>' + pr(w) + '</td><td><b>' + pr(w == null ? null : d.perf - w, ' Pkt.') + '</b></td></tr>'; }).join('') + '</table>' +
    '<p class="hinweis">Nach wenigen Wochen ist der Unterschied vor allem Zufall.</p>' : '<p class="hinweis">Noch kein Musterdepot mit Käufen auf diesem Gerät.</p>';
  document.querySelectorAll('#st [data-zu]').forEach(function (b) { b.onclick = function () { if (window.radarTab) radarTab(b.dataset.zu); window.scrollTo(0, 0); }; });
}
el('markt').innerHTML = D.markt.length ? '<table><tr><th class="l">Thema</th><th>Woche</th><th>3 Monate</th></tr>' + D.markt.map(function (r) { return '<tr><td class="l">' + esc(r[0]) + '</td><td>' + pr(r[1]) + '</td><td>' + pr(r[2]) + '</td></tr>'; }).join('') + '</table>' : '<p class="hinweis">Keine Daten.</p>';
el('breite').innerHTML = D.breite.length ? '<table>' + D.breite.map(function (r) { return '<tr><td class="l">' + esc(r[0]) + '</td><td style="width:55%"><div class="leiste"><i style="width:' + r[1] + '%"></i></div></td><td><b>' + r[1] + ' %</b></td></tr>'; }).join('') + '</table><p class="hinweis">Über 50 %: Mehrheit im Aufwärtstrend. Das ist eine Beschreibung, kein Signal zum Kaufen oder Verkaufen.</p>' : '<p class="hinweis">Keine Daten.</p>';
el('tf').innerHTML = '<table>' + D.top.concat(D.flop).map(function (r) { return '<tr><td class="l"><a href="' + (window.radarLink ? radarLink(r[0]) : '#') + '" target="_blank">' + esc(r[1]) + '</a></td><td>' + pr(r[2]) + '</td></tr>'; }).join('') + '</table>';
var tage = Math.floor((Date.now() - new Date(D.iso + 'T12:00:00').getTime()) / 864e5);
if (tage > 8) { el('alt').hidden = false; el('alt').textContent = 'Achtung: Die Daten sind ' + tage + ' Tage alt. Der wöchentliche Lauf ist vermutlich ausgefallen.'; }
el('info').textContent = 'Stand: ' + D.stand + ' · Vergleich mit dem SPDR MSCI All Country World · Märkte: Median der ETFs je Thema · Keine Anlageberatung.';
window.startNeu = zeigen;
zeigen(); window.addEventListener('load', zeigen);
})();
</script>
"""
