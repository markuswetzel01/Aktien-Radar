# -*- coding: utf-8 -*-
"""Chartanalyse: Kerzenchart mit automatisch erkannten Unterstützungen/Widerständen, Doppelboden/-top,
Trendlinie, MACD und Divergenz. Eigene Linien und Notizen in chartanalyse.json.

Einzeln testen:  python chartanalyse.py SPY ^GDAXI   ->  chartanalyse.html
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

ORDNER = Path(__file__).resolve().parent
DATEI = ORDNER / "chartanalyse.json"

# ---------------- Einstellungen ----------------
SICHTBAR_TAGE = 120      # angezeigte Handelstage (ca. 6 Monate)
PIVOT_N = 3              # Hoch/Tief = höchster/tiefster Wert in ±N Tagen
TOLERANZ = 0.006         # Kursniveaus innerhalb 0,6 % werden zusammengefasst
DOPPEL_TOL = 0.015       # Doppelboden: beide Tiefs max. 1,5 % auseinander
DOPPEL_MIN_ABSTAND = 8   # Handelstage zwischen den Tiefs
DOPPEL_MIN_ERHOLUNG = 0.03  # Zwischenhoch mind. 3 % über den Tiefs
DOPPEL_AKTUELL = 40      # zweites Tief nicht älter als N Handelstage
GD = [(20, "#f2a900"), (50, "#3a86ff"), (200, "#e76f51")]
GRUEN, ROT = "#1a9e77", "#d64545"
# -----------------------------------------------

STANDARD = {
    "werte": [
        {"ticker": "SPY", "name": "S&P 500 (SPY)"},
        {"ticker": "QQQ", "name": "Nasdaq-100 (QQQ)"},
        {"ticker": "^GDAXI", "name": "DAX"},
    ],
    "manuell": {}
}


def lade_datei():
    if DATEI.exists():
        try:
            return json.loads(DATEI.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"chartanalyse.json fehlerhaft ({e}), nutze Standard.")
    return STANDARD


def lade_ohlc(tickers):
    """Tageskerzen (Open/High/Low/Close) der letzten 18 Monate je Ticker."""
    import yfinance as yf
    daten = yf.download(tickers, period="18mo", interval="1d", auto_adjust=True,
                        progress=False, threads=True, group_by="ticker")
    aus = {}
    for t in tickers:
        try:
            d = daten[t] if isinstance(daten.columns, pd.MultiIndex) else daten
            d = d[["Open", "High", "Low", "Close"]].dropna()
            if len(d) >= 60:
                d.index = d.index.tz_localize(None) if d.index.tz is not None else d.index
                aus[t] = d
        except Exception:
            pass
    return aus


# ---------------- Analyse ----------------

def ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


def pivots(werte, n, hoch):
    """Positionen lokaler Hochs bzw. Tiefs."""
    p = []
    for i in range(n, len(werte) - n):
        fenster = werte[i - n:i + n + 1]
        if (hoch and werte[i] == fenster.max()) or (not hoch and werte[i] == fenster.min()):
            p.append(i)
    return p


def niveaus(df, ph, pl, schluss):
    """Kursniveaus aus Hochs und Tiefs, die mindestens zweimal berührt wurden."""
    punkte = sorted([df["High"].iloc[i] for i in ph] + [df["Low"].iloc[i] for i in pl])
    gruppen = []
    for p in punkte:
        if gruppen and p <= gruppen[-1][-1] * (1 + TOLERANZ):
            gruppen[-1].append(p)
        else:
            gruppen.append([p])
    stufen = [(float(np.mean(g)), len(g)) for g in gruppen if len(g) >= 2]
    ueber = sorted([s for s in stufen if s[0] > schluss], key=lambda s: s[0])[:3]
    unter = sorted([s for s in stufen if s[0] <= schluss], key=lambda s: -s[0])[:3]
    return ueber, unter


def doppel(df, piv, boden):
    """Doppelboden (boden=True) oder Doppeltop. Liefert dict oder None."""
    spalte, gegen = ("Low", "High") if boden else ("High", "Low")
    n = len(df)
    for b in sorted(piv, reverse=True):
        if b < n - DOPPEL_AKTUELL:
            break
        for a in sorted([p for p in piv if p <= b - DOPPEL_MIN_ABSTAND], reverse=True):
            pa, pb = df[spalte].iloc[a], df[spalte].iloc[b]
            if abs(pa - pb) / pa > DOPPEL_TOL:
                continue
            zwischen = df.iloc[a + 1:b]
            if boden:
                hals = zwischen[gegen].max()
                if hals < max(pa, pb) * (1 + DOPPEL_MIN_ERHOLUNG) or zwischen[spalte].min() < min(pa, pb) * 0.99:
                    continue
                grenze = min(pa, pb)
                bestaetigt = df["Close"].iloc[-1] > hals
            else:
                hals = zwischen[gegen].min()
                if hals > min(pa, pb) * (1 - DOPPEL_MIN_ERHOLUNG) or zwischen[spalte].max() > max(pa, pb) * 1.01:
                    continue
                grenze = max(pa, pb)
                bestaetigt = df["Close"].iloc[-1] < hals
            return {"a": a, "b": b, "pa": float(pa), "pb": float(pb), "hals": float(hals),
                    "grenze": float(grenze), "bestaetigt": bool(bestaetigt)}
    return None


def trendlinie(df, piv, fallend):
    """Fallende Linie vom höchsten Hoch (bzw. steigende vom tiefsten Tief), die alle späteren Punkte begrenzt."""
    spalte = "High" if fallend else "Low"
    if len(piv) < 2:
        return None
    werte = df[spalte]
    a = max(piv, key=lambda i: werte.iloc[i]) if fallend else min(piv, key=lambda i: werte.iloc[i])
    spaeter = [i for i in piv if i >= a + 10]
    if not spaeter:
        return None
    steig = [(werte.iloc[i] - werte.iloc[a]) / (i - a) for i in spaeter]
    k = int(np.argmax(steig)) if fallend else int(np.argmin(steig))
    m, b = steig[k], spaeter[k]
    if (fallend and m >= 0) or (not fallend and m <= 0):
        return None
    if abs(m) / werte.iloc[a] < 0.0003:   # praktisch waagerecht: steckt schon in den Kursniveaus
        return None
    jetzt = float(werte.iloc[a] + m * (len(df) - 1 - a))
    schluss = df["Close"].iloc[-1]
    return {"a": a, "b": b, "m": float(m), "start": float(werte.iloc[a]), "jetzt": jetzt,
            "durch": bool(schluss > jetzt if fallend else schluss < jetzt)}


def divergenz(df, macd, piv, bullisch):
    """Kurs macht gleiches/tieferes Tief, MACD ein höheres (bullisch) – oder umgekehrt."""
    spalte = "Low" if bullisch else "High"
    piv = [p for p in piv if p >= len(df) - 80]
    for j in range(len(piv) - 1, 0, -1):
        b = piv[j]
        for a in reversed(piv[:j]):
            if b - a < 10:
                continue
            pa, pb, ma, mb = df[spalte].iloc[a], df[spalte].iloc[b], macd.iloc[a], macd.iloc[b]
            if bullisch and pb <= pa * 1.01 and mb > ma:
                return {"a": a, "b": b}
            if not bullisch and pb >= pa * 0.99 and mb < ma:
                return {"a": a, "b": b}
        break
    return None


def analysiere(voll):
    """voll: OHLC mit Vorlauf (für GD 200). Rechnet und schneidet auf den sichtbaren Bereich."""
    for n, _ in GD:
        voll[f"GD{n}"] = voll["Close"].rolling(n).mean()
    voll["MACD"] = ema(voll["Close"], 12) - ema(voll["Close"], 26)
    voll["Signal"] = ema(voll["MACD"], 9)
    voll["Hist"] = voll["MACD"] - voll["Signal"]
    df = voll.iloc[-SICHTBAR_TAGE:].copy()
    ph = pivots(df["High"].values, PIVOT_N, True)
    pl = pivots(df["Low"].values, PIVOT_N, False)
    schluss = float(df["Close"].iloc[-1])
    ueber, unter = niveaus(df, ph, pl, schluss)
    return {
        "df": df, "schluss": schluss, "vortag": float(df["Close"].iloc[-2]),
        "ueber": ueber, "unter": unter,
        "boden": doppel(df, pl, True), "top": doppel(df, ph, False),
        "fallend": trendlinie(df, ph, True), "steigend": trendlinie(df, pl, False),
        "div_bull": divergenz(df, df["MACD"], pl, True), "div_bear": divergenz(df, df["MACD"], ph, False),
    }


# ---------------- Darstellung ----------------

def fmt(x):
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def signale(e):
    """Kurze Texte für die Liste unter dem Chart."""
    s = []
    if e["boden"]:
        b = e["boden"]
        s.append(f"<b>Doppelboden</b> bei {fmt(b['pa'])} / {fmt(b['pb'])}, Nackenlinie {fmt(b['hals'])} – "
                 + ("<span style='color:%s'>bestätigt</span>" % GRUEN if b["bestaetigt"] else "noch nicht bestätigt")
                 + f"; ungültig unter {fmt(b['grenze'] * 0.99)}")
    if e["top"]:
        t = e["top"]
        s.append(f"<b>Doppeltop</b> bei {fmt(t['pa'])} / {fmt(t['pb'])}, Nackenlinie {fmt(t['hals'])} – "
                 + ("<span style='color:%s'>bestätigt</span>" % ROT if t["bestaetigt"] else "noch nicht bestätigt"))
    if e["fallend"]:
        f = e["fallend"]
        s.append(f"<b>Fallende Trendlinie</b> aktuell bei {fmt(f['jetzt'])} – "
                 + ("<span style='color:%s'>nach oben durchbrochen</span>" % GRUEN if f["durch"] else "noch Deckel"))
    if e["steigend"]:
        f = e["steigend"]
        s.append(f"<b>Steigende Trendlinie</b> aktuell bei {fmt(f['jetzt'])} – "
                 + ("<span style='color:%s'>nach unten durchbrochen</span>" % ROT if f["durch"] else "hält"))
    if e["div_bull"]:
        s.append("<b>Bullische Divergenz</b>: Kurs mit gleichem/tieferem Tief, MACD mit höherem")
    if e["div_bear"]:
        s.append("<b>Bärische Divergenz</b>: Kurs mit gleichem/höherem Hoch, MACD mit tieferem")
    if e["ueber"]:
        s.append("Widerstände: " + ", ".join(f"{fmt(p)} ({n}×)" for p, n in e["ueber"]))
    if e["unter"]:
        s.append("Unterstützungen: " + ", ".join(f"{fmt(p)} ({n}×)" for p, n in e["unter"]))
    df = e["df"]
    lage = [f"{'über' if e['schluss'] > df[f'GD{n}'].iloc[-1] else 'unter'} GD {n}"
            for n, _ in GD if pd.notna(df[f"GD{n}"].iloc[-1])]
    if lage:
        s.append("Kurs " + ", ".join(lage))
    return s


def figur(e, name, manuell):
    df, aus = e["df"], set(manuell.get("aus", []))
    x = df.index.strftime("%d.%m.%y").tolist()
    n = len(df)
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.74, 0.26], vertical_spacing=0.03)

    fig.add_trace(go.Candlestick(x=x, open=df["Open"], high=df["High"], low=df["Low"], close=df["Close"],
                                 increasing=dict(line=dict(color=GRUEN), fillcolor=GRUEN),
                                 decreasing=dict(line=dict(color=ROT), fillcolor=ROT), name=name,
                                 showlegend=False), 1, 1)
    if "gd" not in aus:
        for t, farbe in GD:
            fig.add_trace(go.Scatter(x=x, y=df[f"GD{t}"], mode="lines", line=dict(color=farbe, width=1.3),
                                     name=f"GD {t}", hoverinfo="skip"), 1, 1)

    def linie(preis, text, farbe, strich="solid"):
        fig.add_shape(type="line", xref="x", yref="y", x0=x[0], x1=x[-1], y0=preis, y1=preis,
                      line=dict(color=farbe, width=1, dash=strich), row=1, col=1)
        fig.add_annotation(x=x[-1], y=preis, xref="x", yref="y", text=f"{text} {fmt(preis)}", showarrow=False,
                           xanchor="right", yanchor="bottom", font=dict(size=10, color=farbe), row=1, col=1)

    if "niveaus" not in aus:
        for p, k in e["ueber"]:
            linie(p, "Widerstand", ROT, "dot")
        for p, k in e["unter"]:
            linie(p, "Unterstützung", GRUEN, "dot")

    if e["boden"] and "doppelboden" not in aus:
        b = e["boden"]
        fig.add_trace(go.Scatter(x=[x[b["a"]], x[b["b"]]], y=[b["pa"], b["pb"]], mode="markers",
                                 marker=dict(size=18, color="rgba(0,0,0,0)", line=dict(color=GRUEN, width=2)),
                                 name="Doppelboden", hoverinfo="skip"), 1, 1)
        fig.add_shape(type="line", x0=x[b["a"]], x1=x[-1], y0=b["grenze"], y1=b["grenze"],
                      line=dict(color=GRUEN, dash="dash", width=1), row=1, col=1)
        fig.add_shape(type="line", x0=x[b["a"]], x1=x[-1], y0=b["hals"], y1=b["hals"],
                      line=dict(color=GRUEN, width=1.5), row=1, col=1)
        fig.add_annotation(x=x[b["a"]], y=b["hals"], text=f"Nackenlinie {fmt(b['hals'])}", showarrow=False,
                           xanchor="left", yanchor="bottom", font=dict(size=10, color=GRUEN), row=1, col=1)
        fig.add_annotation(x=x[(b["a"] + b["b"]) // 2], y=b["grenze"], text="<b>Doppelboden</b>", showarrow=False,
                           yanchor="top", yshift=-6, font=dict(color="white", size=12), bgcolor=GRUEN, row=1, col=1)
    if e["top"] and "doppeltop" not in aus:
        t = e["top"]
        fig.add_trace(go.Scatter(x=[x[t["a"]], x[t["b"]]], y=[t["pa"], t["pb"]], mode="markers",
                                 marker=dict(size=18, color="rgba(0,0,0,0)", line=dict(color=ROT, width=2)),
                                 name="Doppeltop", hoverinfo="skip"), 1, 1)
        fig.add_annotation(x=x[(t["a"] + t["b"]) // 2], y=t["grenze"], text="<b>Doppeltop</b>", showarrow=False,
                           yanchor="bottom", yshift=6, font=dict(color="white", size=12), bgcolor=ROT, row=1, col=1)

    if "trendlinie" not in aus:
        for schl, farbe in (("fallend", "#e07a1f"), ("steigend", "#2a7fbf")):
            f = e[schl]
            if f:
                fig.add_trace(go.Scatter(x=[x[f["a"]], x[-1]], y=[f["start"], f["jetzt"]], mode="lines",
                                         line=dict(color=farbe, width=2), name=f"{schl.capitalize()}e Trendlinie",
                                         hoverinfo="skip"), 1, 1)

    if "divergenz" not in aus:
        for schl, spalte, farbe in (("div_bull", "Low", GRUEN), ("div_bear", "High", ROT)):
            d = e[schl]
            if d:
                fig.add_trace(go.Scatter(x=[x[d["a"]], x[d["b"]]], y=[df["MACD"].iloc[d["a"]], df["MACD"].iloc[d["b"]]],
                                         mode="lines+markers", line=dict(color=farbe, width=2.5),
                                         name="Divergenz", hoverinfo="skip", showlegend=False), 2, 1)

    # MACD
    farben = []
    for i, h in enumerate(df["Hist"]):
        steigt = i > 0 and h >= df["Hist"].iloc[i - 1]
        farben.append((GRUEN if steigt else "#8fd3bd") if h >= 0 else ("#f1a3a3" if steigt else ROT))
    fig.add_trace(go.Bar(x=x, y=df["Hist"], marker_color=farben, name="Histogramm", showlegend=False), 2, 1)
    fig.add_trace(go.Scatter(x=x, y=df["MACD"], line=dict(color="#2a6fdb", width=1.3), name="MACD", showlegend=False), 2, 1)
    fig.add_trace(go.Scatter(x=x, y=df["Signal"], line=dict(color="#f08c00", width=1.3), name="Signal", showlegend=False), 2, 1)

    # eigene Linien und Notizen
    for l in manuell.get("linien", []):
        try:
            linie(float(l["preis"]), l.get("text", ""), l.get("farbe", "#7b2cbf"), l.get("strich", "solid"))
        except (KeyError, ValueError):
            pass
    for nz in manuell.get("notizen", []):
        try:
            tag = pd.Timestamp(nz["datum"]).strftime("%d.%m.%y")
            if tag in x:
                fig.add_annotation(x=tag, y=float(nz["preis"]), text=nz.get("text", ""), showarrow=True, arrowhead=2,
                                   ax=0, ay=-40, bgcolor="#fff", bordercolor="#7b2cbf", font=dict(size=11), row=1, col=1)
        except (KeyError, ValueError):
            pass

    ver = (e["schluss"] / e["vortag"] - 1) * 100
    fig.update_layout(
        title=dict(text=f"<b>{name}</b> · {fmt(e['schluss'])} <span style='color:{GRUEN if ver >= 0 else ROT}'>"
                        f"({'+' if ver >= 0 else ''}{fmt(ver)} %)</span> · Tageskerzen", x=0.01, font=dict(size=15)),
        template="plotly_white", height=640, margin=dict(l=10, r=10, t=50, b=10), separators=",.",
        legend=dict(orientation="h", y=1.0, yanchor="bottom", x=1, xanchor="right", font=dict(size=10)),
        xaxis_rangeslider_visible=False, hovermode="x unified", dragmode="pan",
    )
    fig.update_xaxes(type="category", nticks=8, showspikes=True)
    fig.update_yaxes(side="right", row=1, col=1)
    fig.update_yaxes(side="right", title_text="MACD", title_font=dict(size=10), row=2, col=1)
    lo, hi = df["Low"].min(), df["High"].max()
    fig.update_yaxes(range=[lo - (hi - lo) * 0.06, hi + (hi - lo) * 0.04], row=1, col=1)
    return fig


def html_teil(ohlc, konfig, include_plotlyjs=False):
    """Reiter-Inhalt: Auswahl oben, je Wert ein Chart und eine Signalliste."""
    manuell = konfig.get("manuell", {})
    werte = [w for w in konfig.get("werte", []) if w.get("ticker") in ohlc]
    if not werte:
        return "<h2 id='analyse'>Chartanalyse</h2><p>Keine Kursdaten für die Chartanalyse.</p>"
    teile = ["<h2 id='analyse'>Chartanalyse</h2>",
             "<p>Wert: <select id='ca-wahl' style='font-size:15px;padding:4px'>"
             + "".join(f"<option value='{i}'>{w.get('name', w['ticker'])}</option>" for i, w in enumerate(werte))
             + "</select> <span style='color:#666;font-size:12px'>Automatische Erkennung, eigene Linien und Werte "
               "in chartanalyse.json. Keine Anlageberatung.</span></p>"]
    for i, w in enumerate(werte):
        t = w["ticker"]
        try:
            e = analysiere(ohlc[t].copy())
            fig = figur(e, w.get("name", t), manuell.get(t, {}))
        except Exception as ex:
            teile.append(f"<div class='ca-wert' data-i='{i}'><p>{t}: Analyse fehlgeschlagen ({ex})</p></div>")
            continue
        teile.append(f"<div class='ca-wert' data-i='{i}' style='display:{'block' if i == 0 else 'none'}'>")
        teile.append(fig.to_html(full_html=False, include_plotlyjs=(include_plotlyjs and i == 0),
                                 config={"displayModeBar": False, "scrollZoom": False, "responsive": True}))
        teile.append("<ul style='font-size:14px;line-height:1.5'>" + "".join(f"<li>{s}</li>" for s in signale(e)) + "</ul></div>")
    teile.append("""<script>
window.analyseZeigen = function () {
  var s = document.getElementById('ca-wahl'); if (!s) return;
  try { var g = localStorage.getItem('ca_wahl'); if (g !== null && !s.dataset.init) s.value = g; } catch (e) {}
  s.dataset.init = 1;
  document.querySelectorAll('.ca-wert').forEach(function (d) {
    var an = d.dataset.i === s.value; d.style.display = an ? 'block' : 'none';
    if (an && window.Plotly) d.querySelectorAll('.js-plotly-plot').forEach(function (p) { Plotly.Plots.resize(p); });
  });
};
document.getElementById('ca-wahl').onchange = function () {
  try { localStorage.setItem('ca_wahl', this.value); } catch (e) {}
  analyseZeigen();
};
</script>""")
    return "\n".join(teile)


def teil_fuer_radar(include_plotlyjs=False):
    """Wird von aktien_radar.py aufgerufen."""
    konfig = lade_datei()
    ohlc = lade_ohlc([w["ticker"] for w in konfig.get("werte", []) if w.get("ticker")])
    return html_teil(ohlc, konfig, include_plotlyjs)


if __name__ == "__main__":
    konfig = lade_datei()
    if len(sys.argv) > 1:
        konfig = {"werte": [{"ticker": t} for t in sys.argv[1:]], "manuell": konfig.get("manuell", {})}
    ohlc = lade_ohlc([w["ticker"] for w in konfig["werte"]])
    seite = "<!DOCTYPE html><html lang='de'><head><meta charset='utf-8'><title>Chartanalyse</title></head>" \
            "<body style='font-family:Arial,sans-serif;max-width:1180px;margin:20px auto'>" \
            + html_teil(ohlc, konfig, include_plotlyjs=True) + "<script>analyseZeigen()</script></body></html>"
    (ORDNER / "chartanalyse.html").write_text(seite, encoding="utf-8")
    print("Fertig: chartanalyse.html")
