# -*- coding: utf-8 -*-
"""Gestaltung der ganzen App an einer Stelle. CSS steht am Seitenende und überschreibt die Grundstile der Module.
Farben aus dem Logo: Nachtblau, Petrol, Gold. Gold nur für den aktiven Reiter und die Welt-ETF-Linie im Kopf."""
import base64
import html as _html
import json
from pathlib import Path

ORDNER = Path(__file__).resolve().parent


def kopf(stand, werte, welt):
    """welt: [[ISO-Datum, Kurs], ...], gezeigt werden die letzten 12 Monate."""
    logo = (ORDNER / "icons" / "logo.svg").read_text(encoding="utf-8").replace("<svg ", '<svg class="logo" aria-hidden="true" ', 1)
    for i in ("bg", "gold", "bar"):   # IDs eindeutig halten
        logo = logo.replace(f'id="{i}"', f'id="logo-{i}"').replace(f"url(#{i})", f"url(#logo-{i})")
    k = [w for _, w in welt[-252:]]
    linie = ""
    if len(k) > 20:
        lo, hi = min(k), max(k)
        p = [(i / (len(k) - 1) * 1000, 96 - (w - lo) / ((hi - lo) or 1) * 82) for i, w in enumerate(k)]
        d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in p)
        r = (k[-1] / k[0] - 1) * 100
        text = f"Welt-ETF, 12 Monate: {'+' if r >= 0 else '−'}{abs(r):.1f} %".replace(".", ",")
        linie = (f'<svg class="linie" viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true"><path class="fl" d="{d} L1000 100 L0 100Z"/>'
                 f'<path class="li" d="{d}"/></svg><p class="welt">{text}</p>')
    n = f"{werte:,}".replace(",", ".")
    return (f'<header id="app-kopf"><div class="innen">{logo}<div><h1>Deine Super-Finanz-App</h1>'
            f'<p>Stand {_html.escape(stand)} Uhr, {n} Werte von Yahoo Finance. Keine Anlageberatung.</p></div>{linie}</div></header>')


def css():
    schrift = base64.b64encode((ORDNER / "schrift" / "archivo.woff2").read_bytes()).decode()
    return "<style>" + CSS.replace("__SCHRIFT__", schrift) + "</style>" + JS


CSS = r"""
@font-face{font-family:Archivo;src:url(data:font/woff2;base64,__SCHRIFT__) format('woff2');font-weight:100 900;font-stretch:62% 125%;font-display:swap}
:root{--nacht:#0c1d30;--blau:#14324f;--petrol:#1d6f78;--hell:#e3f0f0;--gold:#f0bd55;--grund:#eaeff3;--linie:#d5dee5;--text:#10243a;--leise:#52657a;--gut:#0e7550;--schlecht:#b3322c}
html{background:var(--grund)}
body{margin:0!important;max-width:none!important;padding:0 0 60px!important;background:var(--grund)!important;color:var(--text)!important;font-family:Archivo,system-ui,sans-serif!important;font-variant-numeric:tabular-nums;line-height:1.45}
body button,body input,body select,body textarea{font-family:inherit;color:inherit}
body section[data-tab]{max-width:1240px;margin:0 auto;padding:22px 20px 0;box-sizing:border-box}
body a{color:var(--petrol);text-underline-offset:3px;text-decoration-thickness:1px}
body :focus-visible{outline:3px solid var(--gold);outline-offset:2px}
body h2{font-size:30px;font-weight:650;font-stretch:112%;letter-spacing:-.015em;line-height:1.15;margin:4px 0 14px}
body h3{font-size:17px;font-weight:650}

/* Kopf */
#app-kopf{background:linear-gradient(115deg,var(--blau),var(--nacht) 70%);color:#fff;overflow:hidden}
#app-kopf .innen{position:relative;max-width:1240px;margin:0 auto;padding:26px 20px 24px;display:flex;align-items:center;gap:16px;min-height:74px;box-sizing:border-box}
#app-kopf .logo{width:58px;height:58px;flex:none;border-radius:13px;box-shadow:0 0 0 1px rgba(255,255,255,.16);position:relative;z-index:1}
#app-kopf h1{margin:0;font-size:29px;font-weight:700;font-stretch:118%;letter-spacing:-.02em;line-height:1.1}
#app-kopf p{margin:5px 0 0;font-size:13.5px;color:#b9cad8}
#app-kopf .innen>div{position:relative;z-index:1}
#app-kopf .linie{position:absolute;right:20px;bottom:0;width:40%;height:78%}
#app-kopf .li{fill:none;stroke:var(--gold);stroke-width:2.4;vector-effect:non-scaling-stroke;stroke-linejoin:round}
#app-kopf .fl{fill:var(--gold);opacity:.1}
#app-kopf .welt{position:absolute;right:20px;top:4px;margin:0;color:#f7dda3;font-size:13px}

/* Navigation */
body #radar-tabs{top:0;margin:0;background:var(--nacht);z-index:21}
body #radar-tabs .gruppen{max-width:1240px;margin:0 auto;padding:0 20px;border:0;gap:4px;box-sizing:border-box;color:#cfdbe5}
body #radar-tabs .gruppen button{background:none;border:0;border-bottom:4px solid transparent;border-radius:0;color:#cfdbe5;font-size:16px;font-weight:550;padding:13px 16px 10px}
body #radar-tabs .gruppen button:hover{color:#fff}
body #radar-tabs .gruppen button.an{background:none;color:#fff;border-bottom-color:var(--gold);font-weight:650}
body #radar-tabs .gruppen select{background:#1b3a58;color:#fff;border-color:#3b5a77}
body #radar-tabs .unter{background:#fff;padding:8px max(20px,calc((100% - 1200px)/2));gap:4px;border-bottom:1px solid var(--linie)}
body #radar-tabs .unter button{border:0;background:none;border-radius:8px;font-size:15px;padding:7px 13px;color:var(--leise)}
body #radar-tabs .unter button:hover{background:var(--grund);color:var(--text)}
body #radar-tabs .unter button.an{background:var(--hell);color:#14565e;font-weight:650}
body #radar-favs{top:var(--kopf1,0px);background:#fff;border-bottom:1px solid var(--linie);padding:9px max(20px,calc((100% - 1200px)/2));z-index:20}
body #radar-favs .chip{background:#fdf4de;border-color:#ecd08e}
body .radar-zoom{background:var(--grund)}

/* Flächen */
body :is(#scr,#etf,#rech,#md) fieldset,body #ca .box,body #tf .box,body #st .box,body #mk .ampel{background:#fff;border:1px solid var(--linie);border-radius:14px;padding:14px 18px;min-width:0}
body :is(#scr,#etf,#rech,#md) fieldset{margin:16px 0}
body :is(#scr,#etf,#rech,#md) legend{float:left;width:100%;padding:0;margin:0 0 8px;font-size:17px;font-weight:650}
body :is(#scr,#etf,#rech,#md) legend+*{clear:both}
body #st .ampel,body #mk .ampel{border-left:0;padding:20px 24px 20px 38px;position:relative;overflow:hidden}
body #st .ampel::before,body #mk .ampel::before{content:"";position:absolute;left:0;top:0;bottom:0;width:14px;background:var(--f)}
body #st .ampel b.gross,body #mk .ampel h3{font-size:32px;font-weight:700;font-stretch:115%;letter-spacing:-.02em;line-height:1.15;margin:2px 0 6px}
body #mk .skala{height:18px;border-radius:9px}
body #mk .skala i{height:38px;top:-10px;width:5px;background:var(--nacht);box-shadow:0 0 0 2px #fff}
body #mk .sim{background:#fff;border:1px solid var(--linie);border-radius:14px;padding:14px 18px}
body :is(#md,#mk) .kacheln{gap:0;background:#fff;border:1px solid var(--linie);border-radius:14px;overflow:hidden;margin:16px 0}
body :is(#md,#mk) .kachel{border:0;border-radius:0;padding:13px 18px;box-shadow:1px 1px 0 var(--linie);color:var(--leise);font-size:13px}
body :is(#md,#mk) .kachel b{font-size:23px;font-weight:650;color:var(--text);letter-spacing:-.01em;margin:2px 0}
body #md .kacheln{grid-template-columns:repeat(auto-fit,minmax(170px,1fr))}
body #tf .gitter{grid-template-columns:repeat(auto-fit,minmax(min(100%,430px),1fr));gap:14px}
body #tf td.n{max-width:330px}
body #rech input[type=text],body #rech input:not([type]){padding:5px 9px;font-size:14px}
body #rk .karten{gap:0;background:#fff;border:1px solid var(--linie);border-radius:14px;overflow:hidden}
body #rk .karte{border:0;border-top:5px solid var(--f);border-radius:0;padding:10px 16px}
body #rk .karte b{font-size:26px;font-weight:650}
body #st .leiste{background:var(--grund)}
body #st .alt{background:#fdf4de;border-color:#ecd08e;border-radius:10px}

/* Tabellen */
body :is(#scr,#etf,#rk,#mk) .tab,body #md>.tab{background:#fff;border:1px solid var(--linie);border-radius:14px}
body :is(#scr,#etf,#rech,#md,#mk) table,body #rk table.haupt{font-size:13.5px}
body :is(#scr,#etf,#rech,#md,#mk) th,body #rk .haupt>thead th{background:#f4f7f9;color:var(--leise);font-weight:600;font-size:12.5px;padding:9px 8px;border-bottom:1px solid var(--linie)}
body :is(#scr,#etf,#rech,#md,#mk) td,body #rk .haupt>tbody>tr>td{padding:7px 8px;border-bottom:1px solid #edf1f4}
body :is(#scr,#etf) :is(th,td){padding-left:5px;padding-right:5px}
body :is(#scr,#etf) tr:hover td,body #rk .haupt tr.z:hover td{background:#eef6f6}
body #rk .bal{border-radius:6px;background:var(--grund)}
body #tf td,body #ca td,body #st td{border-bottom-color:#edf1f4}
body :is(#md,#mk,#st,#tf) .plus:not(button){color:var(--gut)}
body :is(#md,#mk,#st,#tf) .minus:not(button){color:var(--schlecht)}
body :is(#scr,#etf,#rk,#md,#mk,#st,#tf,#rech) .hinweis{color:var(--leise)}

/* Felder und Knöpfe */
body section :is(input[type=text],input[type=search],input[type=number],input:not([type]),select,textarea),body #radar-suche{background:#fff;border:1px solid #b8c6d1;border-radius:8px;padding:6px 9px}
body #radar-tabs select{border:1px solid #3b5a77;border-radius:8px;padding:5px 8px}
body :is(#scr,#etf) .par input{width:62px;padding:4px 6px}
body #rech td input{width:78px}
body section input[type=checkbox],body section input[type=radio],body #radar-favs input[type=radio],body section input[type=range]{accent-color:var(--petrol)}
body section button:not(.weiter,.stern,.auf,.weg,.kn,.plus,.claude,.an){background:#fff;border:1px solid #a9bac6;border-radius:8px;padding:7px 13px;font-size:14px;font-weight:550;cursor:pointer}
body section button:not(.weiter,.stern,.auf,.weg,.kn,.plus,.claude,.an):hover{border-color:var(--petrol);color:var(--petrol)}
body section button:is(.klein,.klein:not(.an)),body #md td button:not(.an){padding:3px 9px!important;font-size:13px!important}
body #mk #mk-dazu,body #md #md-token-ok{background:var(--petrol)!important;border-color:var(--petrol)!important;color:#fff!important}
body #mk #mk-dazu:hover,body #md #md-token-ok:hover{background:#17595f!important}
body section .wahl button{border-radius:8px!important;padding:8px 15px!important;font-size:15px!important}
body section .wahl button.an{background:var(--petrol)!important;border-color:var(--petrol)!important;color:#fff}
body section :is(.kn,.plus[data-t],button.plus){color:var(--petrol);background:var(--hell);border:1px solid #b4d3d4;border-radius:7px}
body #ca button.an{background:var(--petrol);border-color:var(--petrol)}
body #radar-plusmenue{border:1px solid var(--linie);border-radius:12px;box-shadow:0 12px 32px rgba(12,29,48,.22);padding:6px 0;overflow:hidden}
body #radar-plusmenue div:hover{background:var(--hell)}
body section details{background:#fff;border:1px solid var(--linie);border-radius:14px;padding:12px 18px;margin:16px 0}
body section summary{cursor:pointer}
body .js-plotly-plot{background:#fff;border-radius:14px;overflow:hidden}
@media(max-width:700px){#app-kopf .linie{width:100%;right:0;opacity:.35;height:60%}#app-kopf h1{font-size:23px}#app-kopf .logo{width:46px;height:46px}#app-kopf .welt{position:static!important;display:none}
body #radar-tabs .gruppen{padding:0 8px}body #radar-tabs .gruppen button{font-size:15px;padding:11px 10px 8px}body section[data-tab]{padding:16px 12px 0}body h2{font-size:25px}body #st .ampel b.gross,body #mk .ampel h3{font-size:25px}}
@media(prefers-reduced-motion:no-preference){body section button,body #radar-tabs button{transition:background-color .12s,color .12s,border-color .12s}}
"""

# Diagramme: gleiche Schrift; nach dem Umschalten an die Breite anpassen (waren beim Zeichnen evtl. unsichtbar)
JS = r"""<script>
(function () {
  var alt = window.radarTab;
  if (!alt) return;
  window.radarTab = function (n) {
    alt(n);
    if (!window.Plotly || (n !== 'rechner' && n !== 'depots')) return;
    requestAnimationFrame(function () {
      document.querySelectorAll('section[data-tab=' + n + '] .js-plotly-plot').forEach(function (p) {
        if (!p.offsetParent) return;
        Plotly.relayout(p, { 'font.family': 'Archivo, sans-serif', 'font.color': '#10243a' }); Plotly.Plots.resize(p);
      });
    });
  };
})();
</script>"""
