# -*- coding: utf-8 -*-
"""Top & Flop: je 5 beste und schlechteste Aktien und ETFs für Vorwoche, 3 Monate und seit Start."""
import json

import pandas as pd

START = "2026-12-18"   # Start der Screener: Bezugspunkt für "seit Start"


def renditen(k):
    """k: Schlusskurse (Series). Liefert Rendite in % für Vorwoche, 3 Monate, seit Start."""
    k = k.dropna()
    if len(k) < 6:
        return None, None, None
    idx = k.index.tz_localize(None) if k.index.tz is not None else k.index
    k = pd.Series(k.values, index=idx)
    letzter, ende = float(k.iloc[-1]), k.index[-1]
    def seit(tag):
        vor = k[k.index <= tag]
        return (letzter / float(vor.iloc[-1]) - 1) * 100 if len(vor) else None
    woche = seit(ende - pd.Timedelta(days=7))
    m3 = seit(ende - pd.DateOffset(months=3)) if k.index[0] <= ende - pd.DateOffset(months=3) else None
    start = pd.Timestamp(START)
    if k.index[0] <= start:
        alle = seit(start)
    else:   # erst später im Radar (z. B. neu gelistet): ab erstem Kurs
        alle = (letzter / float(k.iloc[0]) - 1) * 100
    return woche, m3, alle


def html(aktien, etfs, stand):
    """aktien/etfs: Listen von [Ticker, Name, Woche, 3M, Start]."""
    return TEIL.replace("__DATEN__", json.dumps({"a": aktien, "e": etfs}, ensure_ascii=False, separators=(",", ":"))) \
               .replace("__STAND__", json.dumps(stand)).replace("__START__", json.dumps(pd.Timestamp(START).strftime("%d.%m.%Y")))


TEIL = r"""
<style>
#tf .gitter{display:grid;grid-template-columns:repeat(auto-fill,minmax(360px,1fr));gap:12px}
#tf .box{border:1px solid #ddd;border-radius:6px;padding:6px 10px}
#tf h3{margin:4px 0 6px;font-size:15px}
#tf table{border-collapse:collapse;width:100%;font-size:13px}
#tf td{padding:3px 4px;border-bottom:1px solid #eee;white-space:nowrap}
#tf td.r{text-align:right}
#tf td.n{max-width:220px;overflow:hidden;text-overflow:ellipsis}
#tf .plus{color:#1a7f37}#tf .minus{color:#c0392b}
#tf .kn{cursor:pointer;font-size:14px;font-weight:bold;color:#1a5fb4;border:1px solid #9bb7e0;background:#eef4fc;border-radius:4px;padding:0 5px}
#tf .hinweis{color:#666;font-size:12px}
#tf .wahl button{font-size:14px;padding:4px 10px;margin-right:4px}
#tf .wahl button.an{font-weight:bold;background:#1a5fb4;color:#fff;border:1px solid #1a5fb4}
</style>
<div id="tf">
<h2 id="topflop">Top & Flop</h2>
<div class="wahl"><button data-p="2">Vorwoche</button><button data-p="3">3 Monate</button><button data-p="4">Seit Start</button></div>
<p class="hinweis" id="tf-info"></p>
<div class="gitter" id="tf-gitter"></div>
</div>
<script>
(function () {
var D = __DATEN__, STAND = __STAND__, START = __START__, P = 2;
var TITEL = { 2: 'Vorwoche', 3: 'letzte 3 Monate', 4: 'seit Start am ' + START };
function esc(s) { var d = document.createElement('span'); d.textContent = s == null ? '' : s; return d.innerHTML; }
function pr(v) { return (v >= 0 ? '+' : '') + v.toLocaleString('de-DE', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + ' %'; }
function liste(z, titel) {
  var h = '<div class="box"><h3>' + titel + '</h3><table>';
  z.forEach(function (r, i) {
    h += '<tr><td class="r hinweis">' + (i + 1) + '.</td><td class="n"><a href="' + (window.RADAR_URL || 'https://de.finance.yahoo.com/quote/{t}/').replace('{t}', encodeURIComponent(r[0])) +
         '" target="_blank" title="' + esc(r[1]) + '">' + esc(r[1]) + '</a> <span class="hinweis">' + esc(r[0]) + '</span></td>' +
         '<td class="r ' + (r[P] >= 0 ? 'plus' : 'minus') + '"><b>' + pr(r[P]) + '</b></td>' +
         '<td><button class="kn" data-t="' + esc(r[0]) + '" title="In Rechner oder Musterdepot">+</button></td></tr>';
  });
  return h + (z.length ? '' : '<tr><td class="hinweis">Noch keine Daten für diesen Zeitraum.</td></tr>') + '</table></div>';
}
function zeigen() {
  var h = '';
  [['a', 'Aktien'], ['e', 'ETFs']].forEach(function (g) {
    var z = D[g[0]].filter(function (r) { return r[P] != null; }).sort(function (x, y) { return y[P] - x[P]; });
    h += liste(z.slice(0, 5), 'Top 5 ' + g[1] + ' – ' + TITEL[P]);
    h += liste(z.slice(-5).reverse(), 'Flop 5 ' + g[1] + ' – ' + TITEL[P]);
  });
  document.getElementById('tf-gitter').innerHTML = h;
  document.querySelectorAll('#tf .wahl button').forEach(function (b) { b.classList.toggle('an', +b.dataset.p === P); });
  document.getElementById('tf-info').textContent = 'Stand: Lauf vom ' + STAND + ' · ' + D.a.length + ' liquide Aktien, ' + D.e.length +
    ' ETFs · Kursveränderung ohne Dividenden bei ausschüttenden Werten · „Seit Start“: Werte, die erst später dazukamen, ab ihrem ersten Kurs.';
  document.querySelectorAll('#tf .kn').forEach(function (b) {
    b.onclick = function (ev) { ev.stopPropagation(); if (window.radarPlus) radarPlus(b.dataset.t, b); else if (window.rechnerHinzu) rechnerHinzu(b.dataset.t); };
  });
}
document.querySelectorAll('#tf .wahl button').forEach(function (b) { b.onclick = function () { P = +b.dataset.p; zeigen(); }; });
zeigen();
})();
</script>
"""
