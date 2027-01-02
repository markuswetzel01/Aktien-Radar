/* Rechenkern des Super-Finanzrechners. Reine Funktionen ohne Oberfläche, Prozentwerte als Zahl (7 = 7 %). */
const Kern = (() => {
  const auf = (r, n) => Math.pow(1 + r / 100, n);
  const monat = r => Math.pow(1 + r / 100, 1 / 12);
  const halb = (f, lo, hi, n = 200) => { // f(lo) und f(hi) mit verschiedenem Vorzeichen, sonst null
    let a = f(lo); const b = f(hi);
    if (!isFinite(a) || !isFinite(b) || a * b > 0) return null;
    for (let i = 0; i < n; i++) { const m = (lo + hi) / 2, c = f(m); if (a * c <= 0) hi = m; else { lo = m; a = c; } }
    return (lo + hi) / 2;
  };

  // ---- Steuern auf Kapitalerträge: Kirchensteuer mindert die Abgeltungsteuer (§ 32d Abs. 1 EStG)
  const kest = kirche => { const s = 100 / (4 + kirche / 100); return s * (1 + 0.055 + kirche / 100); }; // % gesamt

  // Steuer auf den Gewinn, einmal beim Verkauf. st = { tf, kirche, pausch } oder null ohne Steuer
  const gewinnsteuer = (wert, ein, st) => st ? Math.max(0, (wert - ein) * (1 - st.tf / 100) - st.pausch) * kest(st.kirche) / 100 : 0;
  const netto = (wert, ein, st) => wert - gewinnsteuer(wert, ein, st);
  const brutto = (ziel, ein, st) => { // nötiger Wert vor Steuer, damit ziel übrig bleibt
    const g = ziel - ein, p = st ? 1 - st.tf / 100 : 0, s = st ? kest(st.kirche) / 100 : 0;
    return !st || g * p <= st.pausch ? ziel : ein + (g - s * st.pausch) / (1 - s * p);
  };

  // Verkaufen und gleich viele Stücke zurückkaufen: höchster Kaufkurs, bei dem `ziel` Euro nach Steuer und Gebühren übrig bleiben
  const rueckkauf = (stk, kauf, verkauf, gv, gk, ziel, st) => {
    const g = stk * (verkauf - kauf) - gv, steuer = Math.max(0, g * (1 - st.tf / 100) - st.pausch) * kest(st.kirche) / 100;
    const erloes = stk * verkauf - gv - steuer;
    return { gewinn: g, steuer, erloes, kurs: (erloes - gk - ziel) / stk };
  };

  // ---- Einkommensteuer, Tarif 2026 nach § 32a EStG
  const tarif = zve => {
    const x = Math.floor(Math.max(0, zve));
    if (x <= 12348) return 0;
    if (x <= 17799) { const y = (x - 12348) / 1e4; return Math.floor((914.51 * y + 1400) * y); }
    if (x <= 69878) { const z = (x - 17799) / 1e4; return Math.floor((173.1 * z + 2397) * z + 1034.87); }
    if (x <= 277825) return Math.floor(0.42 * x - 11135.63);
    return Math.floor(0.45 * x - 19470.38);
  };
  const est = (zve, paar) => paar ? 2 * tarif(Math.floor(zve) / 2) : tarif(zve);
  const soli = (steuer, paar) => { const f = paar ? 40700 : 20350; return steuer <= f ? 0 : Math.floor(Math.min(0.055 * steuer, 0.119 * (steuer - f)) * 100) / 100; };
  const einkommen = (zve, paar, kirche) => {
    const e = est(zve, paar), s = soli(e, paar), k = e * kirche / 100, sum = e + s + k;
    const g = z => { const q = est(z, paar); return q + soli(q, paar) + q * kirche / 100; };
    return { est: e, soli: s, kirche: k, summe: sum, netto: zve - sum, schnitt: zve > 0 ? sum / zve * 100 : 0, grenz: (g(zve + 1000) - g(zve)) / 10 };
  };
  // ---- Bruttolohn (Jahr) -> Sozialabgaben 2027 und zu versteuerndes Einkommen, gesetzlich versichert
  const SV = { bbgKV: 76500, bbgRV: 106200, mini: 633, midi: 2000, rv: 9.3, av: 1.3, kv: 7.3 + 1.45, pv: 1.8, kinderlos: 0.9, wk: 1230, sa: 36, zusatz: 2.9, minFrei: 4130 / 3 };
  const lohn = (brutto, kinderlos) => {
    const m = brutto / 12;
    if (m <= SV.mini) return { brutto, mini: true, rv: 0, av: 0, kv: 0, pv: 0, sozial: 0, wk: 0, sa: 0, vorsorge: 0, zve: 0 };
    const b = m < SV.midi ? 12 * SV.midi / (SV.midi - SV.mini) * (m - SV.mini) : brutto; // Midijob: Anteil der Beschäftigten, § 20a SGB IV
    const r = Math.min(b, SV.bbgRV) / 100, k = Math.min(b, SV.bbgKV) / 100;
    const rv = r * SV.rv, av = r * SV.av, kv = k * SV.kv, pv = k * (SV.pv + (kinderlos ? SV.kinderlos : 0));
    const vorsorge = rv + Math.max(kv * 0.96 + pv, Math.min(1900, kv + pv + av)); // § 10 Abs. 1 Nr. 2-3a, Abs. 4 EStG
    return { brutto, mini: false, rv, av, kv, pv, sozial: rv + av + kv + pv, wk: SV.wk, sa: SV.sa, vorsorge, zve: Math.max(0, brutto - SV.wk - SV.sa - vorsorge) };
  };
  // Selbständig und freiwillig gesetzlich versichert: ganzer Beitrag selbst, Mindestbemessung = 1/3 der Bezugsgröße
  const selbst = (gewinn, { art, eigen = 0, krankengeld, rente = 0, kinderlos }) => { // art: 0 Höchstbeitrag, 1 nach Gewinn, 2 eigener Monatsbeitrag
    const sk = (krankengeld ? 14.6 : 14) + SV.zusatz, sp = 2 * SV.pv + (kinderlos ? SV.kinderlos : 0);
    const b = art === 1 ? Math.min(SV.bbgKV, Math.max(12 * SV.minFrei, gewinn)) : SV.bbgKV;
    const kv = art === 2 ? 12 * eigen * sk / (sk + sp) : b * sk / 100, pv = art === 2 ? 12 * eigen - kv : b * sp / 100;
    const vorsorge = rente + kv * (krankengeld ? 0.96 : 1) + pv;
    return { brutto: gewinn, mini: false, rv: rente, av: 0, kv, pv, sozial: rente + kv + pv, wk: 0, sa: SV.sa, vorsorge, zve: Math.max(0, gewinn - SV.sa - vorsorge) };
  };
  const gewerbe = (gewinn, hebesatz) => {
    const ertrag = Math.max(0, Math.floor(gewinn / 100) * 100 - 24500), mess = ertrag * 0.035, st = mess * hebesatz / 100;
    return { ertrag, mess, steuer: st, anrechnung: Math.min(4 * mess, st) };
  };

  // ---- Aktienbewertung
  // Zahlungsströme am Jahresende, zwei Wachstumsphasen zu je 5 Jahren, danach ewige Rente
  const dcf = (fcf, w1, w2, ewig, zins, schuld, aktien) => {
    let c = fcf, bar = 0; const rows = [];
    for (let j = 1; j <= 10; j++) { c *= 1 + (j <= 5 ? w1 : w2) / 100; const b = c / auf(zins, j); bar += b; rows.push([j, c, b]); }
    const end = c * (1 + ewig / 100) / ((zins - ewig) / 100), endbar = end / auf(zins, 10);
    return { rows, bar, endbar, firma: bar + endbar, eigen: bar + endbar - schuld, wert: (bar + endbar - schuld) / aktien };
  };
  const dcfUmkehr = (kurs, fcf, w2, ewig, zins, schuld, aktien) => halb(g => dcf(fcf, g, w2, ewig, zins, schuld, aktien).wert - kurs, -50, 100);

  // ---- Zinseszins
  const reihe = (start, rate, steig, rendite, jahre) => { // Rate am Monatsende, Steigerung jährlich
    let v = start, ein = start; const m = monat(rendite), rows = [[0, v, ein]];
    for (let j = 1; j <= jahre; j++) { const r = rate * auf(steig, j - 1); for (let i = 0; i < 12; i++) { v = v * m + r; ein += r; } rows.push([j, v, ein]); }
    return rows;
  };
  const ende = (...a) => { const r = reihe(...a); return r[r.length - 1][1]; };
  const sparrate = (ziel, start, steig, rendite, jahre) => { const a = ende(start, 0, steig, rendite, jahre), b = ende(0, 1, steig, rendite, jahre); return Math.max(0, (ziel - a) / b); };
  const sparrateNetto = (ziel, start, steig, rendite, jahre, st) => { // Rate, mit der nach Steuer das Ziel bleibt
    if (!st) return sparrate(ziel, start, steig, rendite, jahre);
    const f = r => { const a = reihe(start, r, steig, rendite, jahre)[jahre]; return netto(a[1], a[2], st) - ziel; };
    return f(0) >= 0 ? 0 : halb(f, 0, sparrate(ziel / (1 - kest(st.kirche) / 100), start, steig, rendite, jahre) + 1, 60);
  };
  const spardauer = (ziel, start, rate, steig, rendite) => { // Monate, null = in 100 Jahren nicht erreicht
    let v = start; const m = monat(rendite); if (v >= ziel) return 0;
    for (let i = 1; i <= 1200; i++) { v = v * m + rate * auf(steig, Math.floor((i - 1) / 12)); if (v >= ziel) return i; }
    return null;
  };
  // Auszahlplan, Rate am Monatsende und netto. gew = Gewinnanteil im Depot in %, quote = % vom Depotwert je Jahr statt fester Rate.
  // Steuer nur auf den Gewinnanteil jeder Auszahlung, Freibetrag jedes Jahr neu. leer = Monate mit voller Rate, null = reicht
  const auszahlplan = (K, gew, { rate = 0, quote = 0, r, infl = 0, dyn, st, jahre }) => {
    const m = monat(r), s = st ? kest(st.kirche) / 100 : 0, p = st ? 1 - st.tf / 100 : 0; let V = K, B = K * (1 - gew / 100), leer = null, netto = 0, steuer = 0; const rows = [{ j: 0, w: K, n: 0, st: 0, rate: 0 }];
    for (let j = 1; j <= jahre && leer === null; j++) {
      let frei = st ? st.pausch : 0, jn = 0, js = 0; const fest = V * quote / 1200;
      for (let i = 0; i < 12; i++) {
        V *= m; if (V <= 0.005) { leer = (j - 1) * 12 + i; V = 0; break; }
        const f = Math.max(0, (V - B) / V) * p, will = quote ? fest : rate * f <= frei ? rate : (rate - frei * s) / (1 - f * s), G = Math.min(will, V), pf = G * f, x = Math.max(0, pf - frei) * s;
        frei = Math.max(0, frei - pf); B -= B * G / V; V -= G; jn += G - x; js += x;
        if (will > G + 0.005) { leer = (j - 1) * 12 + i; V = 0; break; }
      }
      netto += jn; steuer += js; rows.push({ j, w: V, n: jn, st: js, rate: quote ? jn / 12 : rate });
      if (dyn) rate *= 1 + infl / 100;
    }
    return { rows, leer, rest: V, netto, steuer };
  };
  const auszahlrate = (K, gew, o, ziel) => { // höchste Anfangsrate, nach der am Ende noch ziel übrig ist; null = nicht möglich
    const ok = rate => { const a = auszahlplan(K, gew, { ...o, rate }); return a.leer === null && a.rest >= ziel - 0.01; };
    if (!ok(0)) return null; let lo = 0, hi = K; while (ok(hi)) hi *= 2;
    for (let i = 0; i < 55; i++) { const x = (lo + hi) / 2; if (ok(x)) lo = x; else hi = x; } return lo;
  };
  const auszahlkapital = (rate, gew, o) => { // nötiges Startkapital für Rate und Dauer
    const ok = K => auszahlplan(K, gew, { ...o, rate }).leer === null; let lo = 0, hi = Math.max(1, rate * 12); while (!ok(hi)) { lo = hi; hi *= 2; if (hi > 1e15) return null; }
    for (let i = 0; i < 55; i++) { const x = (lo + hi) / 2; if (ok(x)) hi = x; else lo = x; } return hi;
  };
  // Interner Zinsfuß bei beliebigen Tagen: [[Tage seit Beginn, Betrag]], Betrag aus Sicht des Anlegers
  const xirr = fl => { const f = r => fl.reduce((a, [t, b]) => a + b / Math.pow(1 + r, t / 365), 0); const r = halb(f, -0.9999, 100); return r === null ? null : r * 100; };
  const kapitalwert = (zins, fl) => fl.reduce((a, b, i) => a + b / auf(zins, i), 0);

  // ---- Kredit: gleichbleibende Monatsrate, Sondertilgung am Jahresende
  const kredit = (betrag, zins, rate, sonder = 0, maxJahre = 80) => {
    let s = betrag, z = 0, mon = 0; const i = zins / 1200, rows = [[0, betrag, 0, 0]];
    for (let j = 1; j <= maxJahre && s > 0.005; j++) {
      let zj = 0, tj = 0;
      for (let m = 0; m < 12 && s > 0.005; m++) { const x = s * i, t = Math.min(rate - x, s); zj += x; tj += t; s -= t; mon++; }
      if (s > 0.005) { const t = Math.min(sonder, s); s -= t; tj += t; }
      z += zj; rows.push([j, Math.max(0, s), zj, tj]);
    }
    return { rows, zinsen: z, monate: s > 0.005 ? null : mon };
  };
  const annuitaet = (betrag, zins, monate) => zins ? betrag * (zins / 1200) / (1 - Math.pow(1 + zins / 1200, -monate)) : betrag / monate;

  const mietenKaufen = p => { // gleiches Budget für beide, die Differenz wird angelegt
    const m = monat(p.rendite), i = p.zins / 1200, neben = p.preis * p.neben / 100, darlehen = Math.max(0, p.preis + neben - p.ek);
    const rateFest = darlehen * (p.zins + p.tilgung) / 1200;
    let schuld = darlehen, dk = Math.max(0, p.ek - p.preis - neben), dm = p.ek, miete = p.miete, wert = p.preis, inst = p.preis * p.instand / 1200;
    const rows = [[0, wert - schuld + dk, dm]];
    for (let j = 1; j <= p.jahre; j++) {
      for (let k = 0; k < 12; k++) {
        let r = 0; if (schuld > 0) { const x = schuld * i; r = Math.min(rateFest, schuld + x); schuld = Math.max(0, schuld + x - r); }
        const kauf = r + inst, d = kauf - miete;
        dk = dk * m + Math.max(0, -d); dm = dm * m + Math.max(0, d);
      }
      wert *= 1 + p.wert / 100; miete *= 1 + p.mietplus / 100; inst *= 1 + p.mietplus / 100;
      rows.push([j, wert - schuld + dk, dm]);
    }
    return { rows, darlehen, rate: rateFest, neben, schuld, wert };
  };

  // ---- ETF
  const vorab = p => { // § 18 InvStG
    const basis = p.anfang * p.basiszins / 100 * 0.7 * (13 - p.monat) / 12, mehr = Math.max(0, p.ende - p.anfang + p.aus);
    const gedeckelt = Math.min(basis, mehr), vp = Math.max(0, gedeckelt - p.aus);
    const pfl = vp * (1 - p.tf / 100), rest = Math.max(0, pfl - p.pausch);
    return { basis, mehr, vp, pfl, rest, steuer: rest * kest(p.kirche) / 100 };
  };
  const umschichten = (pos, geld, verkaufen) => {
    const ist = pos.reduce((a, p) => a + p.wert, 0), ges = ist + geld, d = pos.map(p => p.ziel / 100 * ges - p.wert);
    if (verkaufen) return { ges, d };
    const plus = d.map(x => Math.max(0, x)), sum = plus.reduce((a, b) => a + b, 0);
    return { ges, d: plus.map(x => sum ? x * geld / sum : 0) };
  };
  const avDepot = p => { // Förderung ab 2027
    const b = Math.min(p.beitrag, 1800), ok = p.beitrag >= 120;
    const grund = ok ? 0.5 * Math.min(b, 360) + 0.25 * Math.max(0, b - 360) : 0, kind = ok ? Math.min(b, 300) * p.kinder : 0, bonus = ok && p.jung ? 200 : 0;
    const zul = grund + kind, vorteil = (b + zul) * p.grenz / 100, extra = Math.max(0, vorteil - zul);
    return { grund, kind, bonus, zul, extra, vorteil, summe: zul + extra };
  };

  return { auf, monat, halb, kest, gewinnsteuer, netto, brutto, rueckkauf, tarif, est, soli, einkommen, lohn, selbst, gewerbe, dcf, dcfUmkehr, reihe, ende, sparrate, sparrateNetto, spardauer, auszahlplan, auszahlrate, auszahlkapital, xirr, kapitalwert, kredit, annuitaet, mietenKaufen, vorab, umschichten, avDepot };
})();
if (typeof module !== 'undefined') module.exports = Kern;
