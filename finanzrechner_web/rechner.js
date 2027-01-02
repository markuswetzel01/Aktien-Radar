/* Super-Finanzrechner: Definition der Rechner (Felder, Rechnung, Erklärung) und Oberfläche. Rechenformeln stehen in kern.js. */
{
const K = Kern;
const nf = (n, d) => (Object.is(n, -0) || Math.abs(n) < 0.5 / 10 ** d ? 0 : n).toLocaleString('de-DE', { minimumFractionDigits: d, maximumFractionDigits: d });
const eur = n => nf(n, 0) + '\u00a0€', eur2 = n => nf(n, 2) + '\u00a0€', pz = (n, d = 1) => nf(n, d) + '\u00a0%', x1 = n => nf(n, 1), vz = (n, f) => (n > 0 ? '+' : '') + f(n);
const mio = n => Math.abs(n) >= 1000 ? nf(n / 1000, 2) + ' Mrd. €' : nf(n, 0) + ' Mio. €';
const dauer = m => m === null ? 'nicht erreichbar' : m < 12 ? m + ' Monate' : Math.floor(m / 12) + ' Jahre' + (m % 12 ? ' ' + m % 12 + ' Mon.' : '');
// Feldarten: z = Zahl, s = Auswahl, r = Regler, h = Haken, d = Datum, k = Zwischentitel, l = Liste
const z = (id, n, w, e = '€', o = {}) => ({ a: 'z', id, n, w, e, ...o });
const s = (id, n, w, opt, o = {}) => ({ a: 's', id, n, w, opt, ...o });
const regler = (id, n, w, max, e) => ({ a: 'r', id, n, w, max, e, ganz: 1 });
const h = (id, n, w) => ({ a: 'h', id, n, w });
const k = n => ({ a: 'k', n });
const ART = [['1', 'Bruttolohn'], ['2', 'Gewinn, selbständig'], ['0', 'zu versteuerndes Einkommen']];
const PERSON = (x, art, betrag, takt, wert, da) => { const se = v => da(v) && +v['art' + x] === 2, o = f => ({ ...f, wenn: f.wenn || da }); return [ // Felder je Einkommen
  o(s('art' + x, art, '1', ART, { ganz: 1 })), o(z('zve' + x, betrag, wert, '€', { min: 0 })), o(s('takt' + x, takt, '1', TAKT)),
  s('frei' + x, 'Kranken- und Pflegeversicherung', '0', [['0', 'freiwillig, Höchstbeitrag'], ['1', 'freiwillig, nach Gewinn'], ['2', 'eigenen Beitrag eingeben']], { ganz: 1, wenn: se }),
  z('eigen' + x, 'Beitrag gesamt', 1300, '€/Monat', { min: 0, ganz: 1, wenn: v => se(v) && +v['frei' + x] === 2 }),
  s('kg' + x, 'Krankengeld', '0', [['0', 'ohne'], ['1', 'mit']], { wenn: se }), z('rente' + x, 'Rente, Rürup', 0, '€/Jahr', { min: 0, wenn: se })]; };
const TAKT = [['1', 'jährlich'], ['12', 'monatlich']];
const KIRCHE = s('kirche', 'Kirchensteuer', '0', [['0', 'keine'], ['8', '8 % (BY, BW)'], ['9', '9 % (übrige Länder)']]);
const FONDS = s('tf', 'Art der Anlage', '0', [['0', 'Einzelaktie'], ['30', 'Aktien-ETF (nur 70 % steuerpflichtig)'], ['15', 'Mischfonds (nur 85 % steuerpflichtig)'], ['00', 'Anleihen-ETF, sonstige']], { ganz: 1 });
const STEUER = [h('steuer', 'Steuer auf den Gewinn einrechnen', false), ...[s('tf', 'Art der Anlage', '0', [['0', 'voll steuerpflichtig (Aktien, Zinsen)'], ['30', 'Aktien-ETF (nur 70 % steuerpflichtig)'], ['15', 'Mischfonds (nur 85 % steuerpflichtig)']], { ganz: 1 }), KIRCHE, z('frei', 'Freibetrag übrig', 1000, '€', { min: 0 })].map(f => ({ ...f, wenn: v => v.steuer }))];
const steuer = v => v.steuer ? { tf: v.tf, kirche: v.kirche, pausch: v.frei } : null;
const STEUERTEXT = 'Mit Steuer: 25 % Abgeltungsteuer plus 5,5 % Solidaritätszuschlag darauf, zusammen 26,375 %. Sie fällt hier einmal beim Verkauf am Ende an. Der Freibetrag (1.000 €, zusammen veranlagt 2.000 €) zählt einmal. Vorabpauschale und Steuer auf laufende Ausschüttungen sind nicht eingerechnet.';
const TEIL = s('tf', 'Art des Fonds', '30', [['30', 'Aktien-ETF (nur 70 % steuerpflichtig)'], ['15', 'Mischfonds (nur 85 % steuerpflichtig)'], ['0', 'Anleihen-ETF, sonstige']], { ganz: 1 });
const jahreF = (w, max = 60) => z('jahre', 'Laufzeit', w, 'Jahre', { min: 1, max, ganzz: 1 });
const muss = (b, t) => { if (!b) throw new Error(t); };

const RECHNER = [
['Aktien'],
{ id: 'aktie-bewerten', n: 'Aktie bewerten', i: 'Vier Verfahren schätzen den Wert je Aktie und stellen ihn dem Kurs gegenüber. Die Startwerte gehören zu einer erfundenen Firma.', w: 'dcf fairer wert kgv graham kennzahlen kbv',
  f: [k('Börse und Gewinn'), z('kurs', 'Aktueller Kurs', 80, '€', { min: 0.0001 }), z('stk', 'Aktienzahl', 100, 'Mio.', { min: 0.0001 }), z('eps', 'Gewinn je Aktie', 5, '€', { leer: 1 }), z('div', 'Dividende je Aktie', 2, '€', { min: 0 }), z('bw', 'Buchwert je Aktie', 30, '€', { leer: 1 }), z('wg', 'Gewinnwachstum', 6, '% p.a.', { leer: 1 }),
    k('Firma, gesamt'), z('ums', 'Umsatz', 6000, 'Mio. €', { min: 0, leer: 1 }), z('ebit', 'Operatives Ergebnis', 750, 'Mio. €', { leer: 1 }), z('fcf', 'Freier Cashflow', 450, 'Mio. €', { leer: 1 }), z('schuld', 'Nettoschulden', 900, 'Mio. €', { leer: 1 }),
    k('Deine Annahmen'), z('w1', 'Wachstum Jahr 1–5', 6, '% p.a.', { min: -90 }), z('w2', 'Wachstum Jahr 6–10', 4, '% p.a.', { min: -90 }), z('ew', 'Danach ewig', 2, '% p.a.', { min: -10 }), z('r', 'Geforderte Rendite', 8, '% p.a.', { min: 0.1 }), z('fkgv', 'Faires KGV', 16, 'fach', { min: 0 }), z('wd', 'Dividendenwachstum', 4, '% p.a.')],
  r(v) {
    muss(v.r > v.ew, 'Die geforderte Rendite muss höher sein als das ewige Wachstum, sonst ergibt die ewige Rente keinen Wert.');
    const V = [], D = v.fcf > 0 && !isNaN(v.schuld) ? K.dcf(v.fcf, v.w1, v.w2, v.ew, v.r, v.schuld, v.stk) : null;
    if (D) V.push(['Cashflow (DCF)', D.wert]);
    if (v.eps > 0 && v.fkgv > 0) V.push(['Faires KGV', v.eps * v.fkgv]);
    if (v.div > 0 && v.r > v.wd) V.push(['Dividende (Gordon)', v.div * (1 + v.wd / 100) / ((v.r - v.wd) / 100)]);
    if (v.eps > 0 && v.bw > 0) V.push(['Graham-Zahl', Math.sqrt(22.5 * v.eps * v.bw)]);
    muss(V.length, 'Mit diesen Zahlen greift kein Verfahren. Es braucht einen positiven Gewinn, eine Dividende oder einen positiven Cashflow samt Nettoschulden.');
    const w = V.map(a => a[1]), lo = Math.min(...w), hi = Math.max(...w), ab = w.filter(a => a > v.kurs).length;
    const mk = v.kurs * v.stk, ev = mk + v.schuld, na = 'nicht sinnvoll', fehlt = a => isNaN(a) ? 'keine Angabe' : null, kgv = v.kurs / v.eps, q = (a, b, f) => fehlt(a) || fehlt(b) || (b > 0 ? f(a / b) : na);
    const um = D ? K.dcfUmkehr(v.kurs, v.fcf, v.w2, v.ew, v.r, v.schuld, v.stk) : null, top = Math.max(hi, v.kurs) * 1.08;
    const tab = [{ t: 'Kennzahlen', text: 1, k: ['Kennzahl', 'Wert', 'Einordnung (Faustregel)'], z: [
      ['KGV', q(v.kurs, v.eps, x1), 'Kurs je Euro Gewinn. Nur innerhalb einer Branche vergleichen.'],
      ['PEG', fehlt(v.eps) || fehlt(v.wg) || (v.eps > 0 && v.wg > 0 ? nf(kgv / v.wg, 2) : na), 'KGV geteilt durch Wachstum. Unter 1 gilt als günstig, über 2 als teuer.'],
      ['KBV', q(v.kurs, v.bw, x1), 'Kurs zu Buchwert. Wenig aussagekräftig bei Software und Marken.'],
      ['KUV', q(mk, v.ums, x1), 'Börsenwert zu Umsatz. Hilfreich, wenn noch kein Gewinn da ist.'],
      ['Unternehmenswert / operatives Ergebnis', q(ev, v.ebit, x1), 'Berücksichtigt auch die Schulden.'],
      ['Cashflow-Rendite', q(v.fcf * 100, mk, pz), 'Freier Cashflow zum Börsenwert. Mit Anleihezinsen vergleichen.'],
      ['Dividendenrendite', pz(v.div / v.kurs * 100), 'Sehr hohe Werte können eine Kürzung ankündigen.'],
      ['Ausschüttungsquote', q(v.div * 100, v.eps, a => pz(a, 0)), 'Über etwa 80 % bleibt wenig Puffer.'],
      ['Eigenkapitalrendite', q(v.eps * 100, v.bw, pz), 'Ab etwa 15 % gilt als stark, hohe Schulden treiben sie hoch.'],
      ['Operative Marge', q(v.ebit * 100, v.ums, pz), 'Stark von der Branche abhängig.'],
      ['Nettoschulden / operatives Ergebnis', v.schuld <= 0 ? 'keine Nettoschulden' : q(v.schuld, v.ebit, x1), 'Über 3 bis 4 wird es bei steigenden Zinsen eng.']] }];
    if (D) {
      const rs = [-2, -1, 0, 1, 2].map(a => v.r + a).filter(a => a > v.ew), ws = [-4, -2, 0, 2, 4].map(a => v.w1 + a);
      tab.push({ t: 'Wie empfindlich ist der DCF-Wert?', k: ['Rendite \\ Wachstum', ...ws.map(a => pz(a))], z: rs.map(r => [pz(r), ...ws.map(g => { const t = eur2(K.dcf(v.fcf, g, v.w2, v.ew, r, v.schuld, v.stk).wert); return r === v.r && g === v.w1 ? { t, hier: 1 } : t; })]) });
    }
    return { kopf: 'Geschätzter Wert je Aktie', wert: V.length > 1 ? nf(lo, 0) + ' bis ' + eur(hi) : eur2(lo),
      satz: `Der Kurs beträgt ${eur2(v.kurs)}. ${ab === 0 ? 'Alle' : ab === V.length ? 'Keines der' : V.length - ab + ' von'} ${V.length} Verfahren ${ab === 0 ? 'liegen' : ab === V.length || V.length - ab === 1 ? 'liegt' : 'liegen'} beim Kurs oder darunter.`,
      kach: [...(D ? [['DCF-Wert', eur2(D.wert), vz((D.wert / v.kurs - 1) * 100, pz) + ' zum Kurs'], ['Im Kurs stecken', um === null ? 'nicht lösbar' : pz(um), 'jährliches Wachstum, Jahr 1 bis 5'], ['Anteil ewige Rente', pz(D.endbar / D.firma * 100, 0), 'am DCF-Firmenwert']] : []), ['Börsenwert', mio(mk), isNaN(ev) ? '' : 'Unternehmenswert ' + mio(ev)]],
      bal: { t: 'Verfahren im Vergleich', m: v.kurs / top, mt: 'Strich: aktueller Kurs ' + eur2(v.kurs), z: V.map(a => [a[0], Math.max(0, a[1]) / top, eur2(a[1])]) }, tab };
  },
  e: ['DCF: Freier Cashflow möglichst vor Zinsen, zehn Jahre fortgeschrieben, abgezinst, plus ewige Rente, minus Nettoschulden, geteilt durch die Aktienzahl.', 'Gordon: Dividende des nächsten Jahres ÷ (geforderte Rendite − Dividendenwachstum).', 'Graham-Zahl: Wurzel aus 22,5 × Gewinn × Buchwert je Aktie.', 'Yahoo nennt den Cashflow nach Zinsen. Bei Firmen mit Schulden fällt der DCF-Wert damit eher zu niedrig aus.', 'Für Banken und Versicherer passt der DCF-Wert nicht. Kleine Änderungen der Annahmen verschieben das Ergebnis stark.'] },

{ id: 'kauf-verkauf', n: 'Gewinn nach Steuer', i: 'Was bleibt nach Gebühren und Abgeltungsteuer, und ab welchem Kurs lohnt sich der Verkauf?', w: 'verkauf abgeltungsteuer break even verlusttopf',
  f: [z('stk', 'Stückzahl', 100, 'Stück', { min: 0.0001 }), z('kk', 'Kaufkurs', 50, '€', { min: 0.0001 }), z('vk', 'Verkaufskurs', 72, '€', { min: 0 }), z('gk', 'Gebühr Kauf', 5), z('gv', 'Gebühr Verkauf', 5), z('div', 'Dividenden erhalten', 0, '€', { min: 0 }), FONDS, KIRCHE, z('frei', 'Freibetrag übrig', 1000, '€', { min: 0 }), z('topf', 'Verrechenbare Verluste', 0, '€', { min: 0, ganz: 1 })],
  r(v) {
    const ein = v.stk * v.kk + v.gk, g = v.stk * v.vk - v.gv - ein, q = 1 - v.tf / 100, pfl = (g + v.div) * q, nachV = Math.max(0, pfl - v.topf), best = Math.max(0, nachV - v.frei), st = best * K.kest(v.kirche) / 100, n = g + v.div - st;
    return { kopf: n < 0 ? 'Verlust' : 'Gewinn nach Steuer', wert: eur2(n), satz: `Das sind ${vz(n / ein * 100, pz)} auf deinen Einsatz von ${eur2(ein)}.`,
      kach: [['Kursgewinn nach Gebühren', eur2(g)], ['Steuer', eur2(st), 'Satz ' + pz(K.kest(v.kirche), 2)], ['Ausgezahlt beim Verkauf', eur2(v.stk * v.vk - v.gv), 'vor Steuer'], ['Kurs ohne Verlust', eur2((ein + v.gv) / v.stk), 'deckt Kauf und Gebühren']],
      tab: [{ t: 'So kommt die Steuer zustande', k: ['Schritt', 'Betrag'], z: [['Gewinn und Dividenden', eur2(g + v.div)], ['davon steuerpflichtig', eur2(pfl)], ['nach Verlustverrechnung', eur2(nachV)], ['nach Freibetrag', eur2(best)], ['Steuer', eur2(st)]] }] };
  },
  e: ['25 % Abgeltungsteuer plus 5,5 % Solidaritätszuschlag darauf ergeben 26,375 %. Kirchensteuer senkt die Abgeltungsteuer leicht.', 'Verluste aus Einzelaktien dürfen nur mit Gewinnen aus Einzelaktien verrechnet werden, nicht mit Dividenden. Das prüft der Rechner nicht.', 'Bei mehreren Käufen gelten die zuerst gekauften Stücke als zuerst verkauft. Bereits versteuerte Vorabpauschalen mindern den Gewinn zusätzlich.'] },

{ id: 'verkaufsrechner', n: 'Verkaufsrechner', i: 'Du verkaufst mit Gewinn und willst wieder einsteigen: Bis zu welchem neuen Einkaufspreis lohnt sich das nach Steuer und Gebühren?', w: 'verkaufen zurückkaufen rückkauf wiedereinstieg einkaufspreis depot position steuer gebühr',
  f: [z('stk', 'Stückzahl', 100, 'Stück', { min: 0.0001 }), z('kk', 'Einkaufspreis', 50, '€', { min: 0.0001 }), z('vk', 'Verkaufspreis', 72, '€', { min: 0.0001, ganz: 1 }), regler('ziel', 'Gewinn, der übrig bleiben soll', 10, 100, '% vom Einsatz'),
    k('Kosten und Steuer'), z('gv', 'Gebühr Verkauf', 5, '€', { min: 0 }), z('gk', 'Gebühr neuer Kauf', 5, '€', { min: 0 }), FONDS, KIRCHE, z('frei', 'Freibetrag übrig', 0, '€', { min: 0 })],
  r(v) {
    const ein = v.stk * v.kk, ziel = ein * v.ziel / 100, st = { tf: v.tf, kirche: v.kirche, pausch: v.frei }, R = vk => K.rueckkauf(v.stk, v.kk, vk, v.gv, v.gk, ziel, st), a = R(v.vk);
    const ab = n => n < 1 ? nf(Math.floor(n * 1e4 + 1e-6) / 1e4, 4) + ' €' : eur2(Math.floor(n * 100 + 1e-6) / 100), rk = b => b.kurs > 0 ? ab(b.kurs) : 'nicht möglich'; // abgerundet, damit der Gewinn sicher bleibt
    const alle = v.stk === 1 ? 'das Stück' : `alle ${zeig(v.stk)} Stück`, bleibt = ziel > 0 ? `bleiben dir ${eur2(ziel)} Gewinn nach Steuer und Gebühren` : 'kostet dich der Wechsel nichts';
    const stufen = [...new Set([v.vk, ...[1.1, 1.2, 1.3, 1.5, 2, 3].map(q => Math.round(v.kk * q * 1e4) / 1e4)])].sort((x, y) => x - y);
    return { regler: `${nf(v.ziel, 0)} % vom Einsatz: neuer Einkaufspreis ${rk(a)}`, kopf: 'Neuer Einkaufspreis, höchstens', wert: rk(a), satz: a.kurs > 0 ? `Kaufst du ${alle} zu diesem Preis zurück, ${bleibt}. ${a.kurs < v.vk ? `Der Kurs muss dafür nach dem Verkauf um ${pz((1 - a.kurs / v.vk) * 100)} fallen.` : ''}` : 'So viel Gewinn ist bei diesem Verkaufspreis nicht drin. Stell den Regler niedriger.',
      kach: [['Gewinn vor Steuer', vz(a.gewinn, eur2), vz(a.gewinn / ein * 100, pz) + ' nach Verkaufsgebühr'], ['Steuer', eur2(a.steuer), 'Satz ' + pz(K.kest(v.kirche), 2)], ['Ausgezahlt beim Verkauf', eur2(a.erloes), 'nach Steuer und Gebühr'], ['Ganz ohne Gewinn', rk({ kurs: a.kurs + ziel / v.stk }), 'dafür brauchst du kein zusätzliches Geld']],
      tab: [{ t: 'Wenn du zu einem anderen Preis verkaufst', k: ['Verkauf', 'Gewinn', 'Neuer Kauf', 'Steuer'], z: stufen.map(p => { const b = R(p), t = [eur2(p), vz((p / v.kk - 1) * 100, pz), rk(b), eur2(b.steuer)]; return p === v.vk ? t.map(q => ({ t: q, hier: 1 })) : t; }) }] };
  },
  e: ['Neuer Einkaufspreis = (Verkaufserlös − Gebühren − Steuer − gewünschter Gewinn) ÷ Stückzahl, auf den Cent abgerundet. Zurückgekauft wird dieselbe Stückzahl.', 'Steuer = 26,375 % (25 % Abgeltungsteuer plus 5,5 % Solidaritätszuschlag) auf den Gewinn nach Verkaufsgebühr. Bei Aktien-ETFs sind nur 70 % davon steuerpflichtig.', 'Der Regler bezieht sich auf deinen Einsatz, also Stückzahl × Einkaufspreis. Der Gewinn bleibt als Geld auf dem Konto.', 'Bei mehreren Käufen rechnet die Bank die zuerst gekauften Stücke ab. „Mein Depot“ kennt nur den Durchschnittspreis, die Steuer kann deshalb abweichen.', 'Der neue Einkaufspreis gilt auch für die nächste Steuer: Ein Teil deines Gewinns ist mit dem Verkauf schon versteuert.', 'Bei einer Position aus „Mein Depot“ steht als Verkaufspreis der Kurs aus dem letzten Lauf der App. Trag am besten den aktuellen Kurs ein.', 'Ob der Kurs wirklich so weit fällt, weiß niemand. Keine Anlageberatung.'] },

{ id: 'nachkaufen', n: 'Nachkaufen', i: 'Dein Durchschnittskurs über mehrere Käufe und der Anstieg, den du bis zur Gewinnschwelle brauchst.', w: 'durchschnittskurs einstand verbilligen',
  f: [{ a: 'l', id: 'kf', n: 'Käufe', s: [['stk', 'Stück'], ['kurs', 'Kurs €']], w: [{ stk: 50, kurs: 100 }, { stk: 30, kurs: 80 }, { stk: 40, kurs: 65 }] }, z('jetzt', 'Aktueller Kurs', 70, '€', { min: 0.0001, ganz: 1 })],
  r(v) {
    const L = v.kf.filter(a => a.stk > 0), n = L.reduce((a, b) => a + b.stk, 0), e = L.reduce((a, b) => a + b.stk * b.kurs, 0); muss(n > 0, 'Trage mindestens einen Kauf mit Stückzahl ein.');
    const d = e / n, g = n * v.jetzt - e; let sn = 0, se = 0;
    return { kopf: 'Durchschnittskurs', wert: eur2(d), satz: v.jetzt < d ? `Bis zur Gewinnschwelle muss der Kurs um ${pz((d / v.jetzt - 1) * 100)} steigen.` : `Der Kurs liegt ${pz((v.jetzt / d - 1) * 100)} über deinem Durchschnitt.`,
      kach: [['Stücke', nf(n, n % 1 ? 2 : 0)], ['Eingesetzt', eur2(e)], ['Wert heute', eur2(n * v.jetzt)], ['Gewinn oder Verlust', vz(g, eur2), vz(g / e * 100, pz)]],
      tab: [{ t: 'Schritt für Schritt', k: ['Kauf', 'Betrag', 'Durchschnitt danach'], z: L.map((a, i) => { sn += a.stk; se += a.stk * a.kurs; return [String(i + 1), eur2(a.stk * a.kurs), eur2(se / sn)]; }) }] };
  },
  e: ['Durchschnitt = Summe aus Stück × Kurs ÷ Summe der Stücke, ohne Gebühren.', 'Für die Steuer zählt nicht der Durchschnitt, sondern die Reihenfolge der Käufe.'] },

{ id: 'positionsgroesse', n: 'Positionsgröße', i: 'Wie viele Stücke du kaufen kannst, wenn ein Stop-Kurs deinen Verlust begrenzen soll.', w: 'risiko stop loss crv',
  f: [z('depot', 'Depotwert', 50000, '€', { min: 1 }), z('risk', 'Risiko je Position', 1, '%', { min: 0.01, max: 100 }), z('ein', 'Einstiegskurs', 40, '€', { min: 0.0001 }), z('stop', 'Stop-Kurs', 36, '€', { min: 0 }), z('ziel', 'Zielkurs', 50, '€', { min: 0, ganz: 1 })],
  r(v) {
    muss(v.stop < v.ein, 'Der Stop-Kurs muss unter dem Einstiegskurs liegen.');
    const ri = v.depot * v.risk / 100, je = v.ein - v.stop, roh = Math.floor(ri / je + 1e-9), n = Math.min(roh, Math.floor(v.depot / v.ein)), crv = (v.ziel - v.ein) / je;
    return { kopf: 'Höchstens kaufen', wert: nf(n, 0) + ' Stück', satz: n < roh ? 'Hier begrenzt der Depotwert die Stückzahl, nicht das Risiko.' : `Fällt der Kurs auf ${eur2(v.stop)}, verlierst du rund ${eur2(n * je)}.`,
      kach: [['Kaufsumme', eur2(n * v.ein), pz(n * v.ein / v.depot * 100) + ' des Depots'], ['Verlust am Stop', eur2(n * je), pz(n * je / v.depot * 100, 2) + ' des Depots'], ['Gewinn am Ziel', eur2(n * (v.ziel - v.ein))], ['Chance zu Risiko', crv > 0 ? x1(crv) + ' : 1' : 'negativ', crv > 0 ? 'nötige Trefferquote ' + pz(100 / (1 + crv), 0) : 'Ziel liegt unter dem Einstieg']] };
  },
  e: ['Stück = Depotwert × Risiko ÷ (Einstieg − Stop), abgerundet.', 'Bei Kurssprüngen über Nacht kann der Verkauf deutlich unter dem Stop stattfinden.'] },

{ id: 'dividende', n: 'Dividenden', i: 'Wie deine Dividende wächst, wenn Firmen sie erhöhen und du sie wieder anlegst.', w: 'dividendenwachstum yield on cost passives einkommen',
  f: [z('start', 'Anlage', 20000, '€', { min: 1 }), z('dr', 'Dividendenrendite', 3.5, '%', { min: 0 }), z('dw', 'Dividendenwachstum', 5, '% p.a.', { min: -50, max: 50 }), z('kw', 'Kurswachstum', 4, '% p.a.', { min: -50, max: 50 }), jahreF(20), KIRCHE, z('frei', 'Freibetrag pro Jahr', 1000, '€', { min: 0 }), h('wieder', 'Dividende nach Steuer wieder anlegen', true)],
  r(v) {
    let n = 1, d = v.start * v.dr / 100, p = v.start, sum = 0; const R = [];
    for (let j = 1; j <= v.jahre; j++) { const b = n * d, st = Math.max(0, b - v.frei) * K.kest(v.kirche) / 100, net = b - st; p *= 1 + v.kw / 100; if (v.wieder) n += net / p; sum += net; R.push([j, b, net, n * p]); d *= 1 + v.dw / 100; }
    const e = R[R.length - 1];
    return { kopf: `Dividende im ${v.jahre}. Jahr nach Steuer`, wert: eur(e[2]), satz: `Das sind ${eur(e[2] / 12)} im Monat oder ${pz(e[1] / v.start * 100)} brutto auf deinen Einsatz.`,
      kach: [['Summe nach Steuer', eur(sum), v.wieder ? 'wieder angelegt' : 'ausgezahlt'], ['Depotwert am Ende', eur(e[3])], ['Dividende im 1. Jahr', eur(R[0][1]), 'vor Steuer']],
      bild: { t: 'Dividende pro Jahr nach Steuer', x: 'Jahr', s: [['Dividende', R.map(a => [a[0], a[2]])]] }, tab: [{ t: 'Jahr für Jahr', zu: 1, k: ['Jahr', 'Brutto', 'Netto', 'Depotwert'], z: R.map(a => [String(a[0]), eur(a[1]), eur(a[2]), eur(a[3])]) }] };
  },
  e: ['Dividende einmal im Jahr, ohne Teilfreistellung und ohne ausländische Quellensteuer.', 'Kursgewinne sind nicht versteuert.'] },

['ETFs'],
{ id: 'etf-kosten', n: 'ETF-Kosten', i: 'Was ein kleiner Kostenunterschied über viele Jahre ausmacht.', w: 'ter tracking differenz vergleich gebühren',
  f: [z('start', 'Startkapital', 20000, '€', { min: 0 }), z('rate', 'Sparrate', 300, '€/Monat', { min: 0 }), jahreF(25), z('r', 'Rendite vor Kosten', 7, '% p.a.', { min: -50, max: 50 }), z('a', 'Kosten ETF A', 0.2, '% p.a.', { min: 0, max: 20 }), z('b', 'Kosten ETF B', 0.8, '% p.a.', { min: 0, max: 20 })],
  r(v) {
    const R = [v.a, v.b, 0].map(c => K.reihe(v.start, v.rate, 0, v.r - c, v.jahre)), e = R.map(a => a[v.jahre][1]), d = e[0] - e[1];
    return { kopf: `Unterschied nach ${v.jahre} Jahren`, wert: eur(Math.abs(d)), satz: d === 0 ? 'Beide ETFs kosten gleich viel.' : `So viel mehr hast du mit ETF ${d > 0 ? 'A' : 'B'}, bei sonst gleicher Rendite.`,
      kach: [['Endwert ETF A', eur(e[0]), 'Kosten verschlingen ' + eur(e[2] - e[0])], ['Endwert ETF B', eur(e[1]), 'Kosten verschlingen ' + eur(e[2] - e[1])], ['Eingezahlt', eur(R[0][v.jahre][2])]],
      bild: { t: 'Depotwert vor Steuer', x: 'Jahr', s: [['ETF A', R[0].map(a => [a[0], a[1]])], ['ETF B', R[1].map(a => [a[0], a[1]])]] } };
  },
  e: ['Die Kosten werden von der Jahresrendite abgezogen.', 'Genauer als die TER ist die Tracking-Differenz. Sie zeigt, was wirklich gegenüber dem Index fehlt.'] },

{ id: 'vorabpauschale', n: 'Vorabpauschale', i: 'Die jährliche Steuer auf ETFs. Für 2026 gilt ein Basiszins von 3,20 %, abgebucht wird Anfang Januar 2027.', w: 'basiszins januar etf steuer thesaurierend',
  f: [z('anf', 'Wert am Jahresanfang', 50000, '€', { min: 0 }), z('end', 'Wert am Jahresende', 54000, '€', { min: 0 }), z('aus', 'Ausschüttungen', 0, '€', { min: 0 }), z('bz', 'Basiszins', 3.2, '%', { min: 0 }), s('mon', 'Gekauft', '1', [['1', 'vor diesem Jahr oder Januar'], ...['Februar', 'März', 'April', 'Mai', 'Juni', 'Juli', 'August', 'September', 'Oktober', 'November', 'Dezember'].map((m, i) => [String(i + 2), m])], { ganz: 1 }), TEIL, KIRCHE, z('frei', 'Freibetrag übrig', 1000, '€', { min: 0 })],
  r(v) {
    const a = K.vorab({ anfang: v.anf, ende: v.end, aus: v.aus, basiszins: v.bz, monat: +v.mon, tf: v.tf, kirche: v.kirche, pausch: v.frei });
    return { kopf: 'Abbuchung für die Vorabpauschale', wert: eur2(a.steuer), satz: a.vp === 0 ? 'Keine Vorabpauschale: Der Fonds ist nicht gestiegen oder hat genug ausgeschüttet.' : a.steuer === 0 ? 'Dein Freibetrag deckt die Vorabpauschale vollständig.' : 'Halte den Betrag Anfang Januar auf dem Verrechnungskonto bereit.',
      kach: [['Vorabpauschale', eur2(a.vp)], ['davon steuerpflichtig', eur2(a.pfl)], ['Freibetrag danach', eur2(Math.max(0, v.frei - a.pfl))]],
      tab: [{ t: 'Rechenweg', k: ['Schritt', 'Betrag'], z: [['Basisertrag (Wert × 70 % × Basiszins)', eur2(a.basis)], ['Wertzuwachs samt Ausschüttung', eur2(a.mehr)], ['Vorabpauschale', eur2(a.vp)], ['nach Teilfreistellung', eur2(a.pfl)], ['nach Freibetrag', eur2(a.rest)]] }] };
  },
  e: ['Die Pauschale ist höchstens so hoch wie der Wertzuwachs und sinkt um Ausschüttungen. Im Kaufjahr fällt je Monat vor dem Kauf ein Zwölftel weg.', 'Der Basiszins für 2027 steht noch nicht fest. Für 2025 galten 2,53 %.', 'Steuer auf die Ausschüttungen selbst ist hier nicht enthalten.', '<a href="https://etf.capital/vorabpauschale-2027/">Quelle zu Basiszins und Formel</a>'] },

{ id: 'umschichten', n: 'Depot ausgleichen', i: 'Welche Beträge du kaufst oder verkaufst, damit dein Depot wieder zur Zielaufteilung passt.', w: 'rebalancing gewichtung aufteilung',
  f: [{ a: 'l', id: 'pos', n: 'Positionen', s: [['n', 'Name', 't'], ['wert', 'Wert €'], ['ziel', 'Ziel %']], w: [{ n: 'Welt-ETF', wert: 42000, ziel: 60 }, { n: 'Schwellenländer', wert: 9000, ziel: 20 }, { n: 'Anleihen', wert: 9000, ziel: 20 }] }, z('geld', 'Neues Geld', 5000, '€', { min: 0, ganz: 1 }), h('vk', 'Auch verkaufen', false)],
  r(v) {
    const P = v.pos.filter(p => p.n || p.wert || p.ziel), q = P.reduce((a, p) => a + p.ziel, 0); muss(P.length, 'Trage mindestens eine Position ein.'); muss(Math.abs(q - 100) < 0.05, `Die Zielwerte ergeben zusammen ${pz(q)}. Es müssen 100 % sein.`);
    const u = K.umschichten(P, v.geld, v.vk), ab = P.map((p, i) => Math.abs((p.wert + u.d[i]) / u.ges * 100 - p.ziel)), m = Math.max(...ab); muss(u.ges > 0, 'Trage Werte oder neues Geld ein.');
    const um = u.d.reduce((a, b) => a + Math.max(0, b), 0);
    return { kopf: 'Käufe insgesamt', wert: eur(um), satz: m < 0.05 ? 'Danach stimmt die Aufteilung genau.' : `Ohne Verkäufe bleibt eine Abweichung von bis zu ${nf(m, 1)} Prozentpunkten.`,
      kach: [['Depotwert danach', eur(u.ges)], ['Verkäufe', eur(u.d.reduce((a, b) => a - Math.min(0, b), 0))]],
      tab: [{ t: 'Aufträge', k: ['Position', 'Auftrag', 'Danach', 'Anteil'], z: P.map((p, i) => [p.n || 'Position ' + (i + 1), (u.d[i] > 0.5 ? 'Kauf ' : u.d[i] < -0.5 ? 'Verkauf ' : '') + eur(Math.abs(u.d[i])), eur(p.wert + u.d[i]), pz((p.wert + u.d[i]) / u.ges * 100)]) }] };
  },
  e: ['Ohne Verkäufe fließt das neue Geld anteilig in alle Positionen unter dem Ziel. So fällt keine Steuer auf Gewinne an.'] },

{ id: 'altersvorsorgedepot', n: 'Altersvorsorgedepot', i: 'Die staatliche Förderung, die es seit Januar 2027 auch für Selbständige gibt.', w: 'zulage riester rente förderung',
  f: [z('b', 'Eigenbeitrag pro Jahr', 1800, '€', { min: 0 }), z('ki', 'Kinder mit Kindergeld', 0, '', { min: 0, max: 12, ganzz: 1 }), z('g', 'Grenzsteuersatz', 35, '%', { min: 0, max: 60 }), z('r', 'Rendite nach Kosten', 6, '% p.a.', { min: -50, max: 50 }), jahreF(20), h('jung', 'Vertrag vor dem 25. Geburtstag', false)],
  r(v) {
    const a = K.avDepot({ beitrag: v.b, kinder: v.ki, jung: v.jung, grenz: v.g }), m = K.monat(v.r); let d = a.bonus; const R = [[0, 0]], E = [[0, 0]];
    for (let j = 1; j <= v.jahre; j++) { for (let i = 0; i < 12; i++) d = d * m + v.b / 12; d += a.zul; R.push([j, d]); E.push([j, v.b * j]); }
    return { kopf: 'Förderung pro Jahr', wert: eur2(a.summe), satz: v.b < 120 ? 'Für die Förderung brauchst du mindestens 120 € Eigenbeitrag pro Jahr.' : `Das sind ${pz(a.summe / v.b * 100, 0)} auf deinen Eigenbeitrag.`,
      kach: [['Grundzulage', eur2(a.grund), 'höchstens 540 €'], ['Kinderzulage', eur2(a.kind)], ['Steuervorteil zusätzlich', eur2(a.extra), 'über die Steuererklärung'], ['Depot am Ende', eur(d), 'vor Steuer im Alter']],
      bild: { t: 'Depotwert mit Zulagen', x: 'Jahr', s: [['Depotwert', R], ['Eigene Beiträge', E]] } };
  },
  e: ['Grundzulage: 50 % bis 360 € Eigenbeitrag, 25 % auf die nächsten 1.440 €. Je Kind bis 300 €. Einmalig 200 € bei Abschluss vor dem 25. Geburtstag.', 'Das Finanzamt prüft, ob der Abzug von bis zu 1.800 € plus Zulagen mehr bringt. Nur der Mehrbetrag kommt zusätzlich.', 'Auszahlung frühestens ab 65 und dann voll steuerpflichtig. Die Einkommensgrenzen und Sonderfälle prüft der Anbieter.', '<a href="https://www.altersvorsorge.info/altersvorsorgedepot/">Quelle zu den Förderregeln</a>'] },

['Rendite und Ziel'],
{ id: 'rendite', n: 'Rendite pro Jahr', i: 'Aus Anfangswert, Endwert und Dauer wird die jährliche Rendite, auch nach Inflation.', w: 'cagr zinseszins verdoppeln inflation kaufkraft',
  f: [s('such', 'Was suchst du?', 'r', [['r', 'Rendite'], ['e', 'Endwert'], ['a', 'Anfangswert'], ['n', 'Dauer']], { ganz: 1 }), z('a', 'Anfangswert', 10000, '€', { min: 0.01, wenn: v => v.such !== 'a' }), z('e', 'Endwert', 18000, '€', { min: 0.01, wenn: v => v.such !== 'e' }), z('n', 'Dauer', 8, 'Jahre', { min: 0.01, max: 200, wenn: v => v.such !== 'n' }), z('r', 'Rendite', 7, '% p.a.', { min: -99, max: 1000, wenn: v => v.such !== 'r' }), z('inf', 'Inflation', 2, '% p.a.', { min: -20, max: 100 }), ...STEUER],
  r(v) {
    let { a, e, n, r } = v; const st = steuer(v); // r und e sind Werte vor Steuer
    if (v.such === 'r') r = (Math.pow(e / a, 1 / n) - 1) * 100; if (v.such === 'e') e = a * K.auf(r, n);
    if (v.such === 'a') { const q = K.auf(r, n); a = st && q > 1 ? K.halb(x => K.netto(x * q, x, st) - e, 0, e) : e / q; e = a * q; }
    if (v.such === 'n') { e = K.brutto(e, a, st); muss(e === a || r !== 0 && Math.log(e / a) / Math.log(1 + r / 100) >= 0, 'Mit dieser Rendite wird der Endwert nie erreicht.'); n = e === a ? 0 : Math.log(e / a) / Math.log(1 + r / 100); }
    const en = K.netto(e, a, st), rn = st && n > 0 ? (Math.pow(en / a, 1 / n) - 1) * 100 : r, re = ((1 + rn / 100) / (1 + v.inf / 100) - 1) * 100, P = Array.from({ length: 21 }, (_, i) => n * i / 20), W = t => a * K.auf(r, t), N = t => K.netto(W(t), a, st);
    return { kopf: { r: 'Rendite pro Jahr', e: 'Endwert', a: 'Nötiger Anfangswert', n: 'Dauer' }[v.such] + (st ? v.such === 'r' || v.such === 'e' ? ' nach Steuer' : ', damit der Endwert nach Steuer bleibt' : ''), wert: { r: pz(rn, 2), e: eur2(en), a: eur2(a), n: nf(n, 1) + ' Jahre' }[v.such], satz: `Nach ${st ? 'Steuer und ' : ''}${pz(v.inf)} Inflation bleiben ${pz(re, 2)} pro Jahr. Der Endwert hat die Kaufkraft von heute ${eur(en / K.auf(v.inf, n))}.`,
      kach: [...(st ? [['Steuer beim Verkauf', eur2(e - en)], ['Rendite vor Steuer', pz(r, 2)], ['Rendite nach Steuer', pz(rn, 2)], ['Endwert vor Steuer', eur2(e)]] : []), ['Gesamt', vz((en / a - 1) * 100, pz), st ? 'nach Steuer' : ''], ['Verdopplung', r > 0 ? nf(Math.log(2) / Math.log(1 + r / 100), 1) + ' Jahre' : 'nie', st ? 'vor Steuer' : 'bei dieser Rendite'], ['Gewinn', eur2(en - a), st ? 'nach Steuer' : '']],
      bild: n > 0 ? { t: 'Verlauf bei gleichmäßiger Rendite', x: 'Jahr', s: [[st ? 'Wert vor Steuer' : 'Wert', P.map(t => [t, W(t)])], ...(st ? [['Nach Steuer', P.map(t => [t, N(t)])]] : []), ['Kaufkraft', P.map(t => [t, N(t) / K.auf(v.inf, t)])]] } : null };
  }, e: ['Rendite = (Endwert ÷ Anfangswert) hoch (1 ÷ Jahre) − 1. Gebühren sind nicht enthalten.', STEUERTEXT + ' Bei „Rendite“ gibst du den Endwert vor Steuer ein, bei „Anfangswert“ und „Dauer“ den Betrag, der nach Steuer übrig bleiben soll.', 'Für mehrere Ein- und Auszahlungen nimm „Rendite mit Zahlungen“.'] },

{ id: 'rendite-zahlungen', n: 'Rendite mit Zahlungen', i: 'Deine echte Rendite, wenn du zu verschiedenen Zeiten ein- und ausgezahlt hast.', w: 'xirr interner zinsfuß irr depot',
  f: [{ a: 'l', id: 'fl', n: 'Einzahlungen plus, Auszahlungen minus', s: [['tag', 'Datum', 'd'], ['b', 'Betrag €']], w: [{ tag: '2023-01-02', b: 10000 }, { tag: '2024-03-01', b: 5000 }, { tag: '2025-06-02', b: -2000 }] }, { a: 'd', id: 'stand', n: 'Bewertet am', w: '2026-12-30' }, z('wert', 'Depotwert dann', 17500, '€', { min: 0 }), ...STEUER],
  r(v) {
    const t = d => Date.parse(d + 'T12:00Z') / 864e5, L = v.fl.filter(a => a.tag && a.b); muss(L.length && v.stand, 'Trage mindestens eine Zahlung mit Datum ein.');
    const t0 = Math.min(...L.map(a => t(a.tag))), te = t(v.stand); muss(L.every(a => t(a.tag) < te), 'Alle Zahlungen müssen vor dem Bewertungstag liegen.');
    const ein = L.reduce((a, b) => a + Math.max(0, b.b), 0), aus = L.reduce((a, b) => a - Math.min(0, b.b), 0), st = steuer(v), ab = K.gewinnsteuer(v.wert + aus, ein, st), g = v.wert + aus - ein - ab;
    const zins = w => K.xirr([...L.map(a => [t(a.tag) - t0, -a.b]), [te - t0, w]]), r = zins(v.wert - ab); muss(r !== null, 'Für diese Zahlungen gibt es keine eindeutige Rendite. Prüfe die Vorzeichen.');
    return { kopf: 'Rendite pro Jahr' + (st ? ' nach Steuer' : ''), wert: pz(r, 2), satz: te - t0 < 365 ? 'Der Zeitraum ist kürzer als ein Jahr. Der hochgerechnete Wert schwankt deshalb stark.' : `Gerechnet über ${nf((te - t0) / 365.25, 1)} Jahre, mit dem genauen Tag jeder Zahlung.`, kach: [...(st ? [['Steuer beim Verkauf', eur2(ab)], ['Rendite vor Steuer', pz(zins(v.wert), 2)]] : []), ['Eingezahlt', eur2(ein)], ['Ausgezahlt', eur2(aus)], ['Gewinn', vz(g, eur2), vz(g / ein * 100, pz) + ' der Einzahlungen']] };
  }, e: ['Geldgewichtete Rendite: der Zinssatz, bei dem alle Zahlungen zusammen genau den Depotwert ergeben. Gleiche Methode wie XINTZINSFUSS in Excel.', STEUERTEXT + ' Grundlage ist der gesamte Gewinn. Hast du auf Auszahlungen schon Steuer gezahlt, wird sie hier zu spät gerechnet.'] },

{ id: 'sparziel', n: 'Sparziel', i: 'Welche Rate du für ein Ziel brauchst oder wie lange es mit deiner Rate dauert.', w: 'sparrate ziel million sparplan',
  f: [s('such', 'Was suchst du?', 'rate', [['rate', 'Nötige Sparrate'], ['zeit', 'Nötige Dauer']], { ganz: 1 }), z('ziel', 'Ziel', 250000, '€', { min: 1 }), z('start', 'Vorhanden', 20000, '€', { min: 0 }), z('rate', 'Sparrate', 500, '€/Monat', { min: 0, wenn: v => v.such === 'zeit' }), { ...jahreF(20), wenn: v => v.such === 'rate' }, z('r', 'Rendite', 6, '% p.a.', { min: -50, max: 50 }), z('st', 'Rate steigt um', 2, '% p.a.', { min: -50, max: 50 }), z('inf', 'Inflation', 2, '% p.a.', { min: -20, max: 50 }), h('real', 'Ziel in heutiger Kaufkraft', false), ...STEUER],
  r(v) {
    let j = v.jahre, rate = v.rate, mo = null; const st = steuer(v);
    const Z = n => v.real ? v.ziel * K.auf(v.inf, n) : v.ziel;
    if (v.such === 'rate') { rate = K.sparrateNetto(Z(j), v.start, v.st, v.r, j, st); mo = j * 12; }
    else { let w = v.start, ein = w; const m = K.monat(v.r); if (w >= v.ziel) mo = 0; for (let i = 1; mo === null && i <= 1200; i++) { const q = rate * K.auf(v.st, Math.floor((i - 1) / 12)); w = w * m + q; ein += q; if (K.netto(w, ein, st) >= Z(i / 12)) mo = i; } muss(mo !== null, 'Mit dieser Rate wird das Ziel in 100 Jahren nicht erreicht.'); j = Math.max(1, Math.ceil(mo / 12)); }
    const R = K.reihe(v.start, rate, v.st, v.r, j), e = R[j], ab = K.gewinnsteuer(e[1], e[2], st);
    return { kopf: v.such === 'rate' ? 'Nötige Sparrate im Monat' : 'Zeit bis zum Ziel', wert: v.such === 'rate' ? eur2(rate) : dauer(mo), satz: v.such === 'rate' && rate === 0 ? 'Dein vorhandenes Geld reicht bei dieser Rendite schon aus.' : v.such === 'rate' ? `Danach steigt die Rate jedes Jahr um ${pz(v.st)}.${st ? ' Das Ziel bleibt dir nach Steuer.' : ''}` : `Bei ${eur(rate)} im Monat zu Beginn.${st ? ' Das Ziel bleibt dir nach Steuer.' : ''}`,
      kach: [['Zielbetrag dann', eur(Z(mo / 12))], ['Eigene Einzahlungen', eur(e[2]), `bis Ende Jahr ${j}`], ['Ertrag vor Steuer', eur(e[1] - e[2]), `bis Ende Jahr ${j}`], ...(st ? [['Steuer beim Verkauf', eur(ab), `Ende Jahr ${j}`], ['Vermögen nach Steuer', eur(e[1] - ab), `Ende Jahr ${j}`]] : [])],
      bild: { t: 'Weg zum Ziel', x: 'Jahr', s: [[st ? 'Vermögen vor Steuer' : 'Vermögen', R.map(a => [a[0], a[1]])], ...(st ? [['Nach Steuer', R.map(a => [a[0], K.netto(a[1], a[2], st)])]] : []), ['Eingezahlt', R.map(a => [a[0], a[2]])]] } };
  }, e: ['Rate am Monatsende, Rendite vor Steuer.', STEUERTEXT + ' „Vorhanden“ zählt als Einzahlung, schon aufgelaufene Gewinne darin sind nicht berücksichtigt.', 'Jährliche Vorabpauschale und Szenarien rechnet der Kapitalanlagenrechner in der Super-Finanz-App.'] },

{ id: 'auszahlplan', n: 'Auszahlplan', i: 'Wie viel du monatlich entnehmen kannst, mit oder ohne Kapitalverzehr, und wie lange dein Geld reicht.', w: 'entnahme entnahmeplan auszahlung rente kapitalverzehr kapitalerhalt ewige rente ruhestand 4 prozent regel',
  f: [s('art', 'Wie willst du auszahlen?', 'verzehr', [['verzehr', 'Mit Kapitalverzehr'], ['erhalt', 'Ohne Verzehr, Kapital bleibt'], ['real', 'Ohne Verzehr, Kaufkraft bleibt'], ['rest', 'Teilweise, Rest bleibt übrig'], ['rate', 'Feste Rate, wie lange reicht es?'], ['quote', 'Prozent vom Depot pro Jahr'], ['kapital', 'Wunschrate, wie viel Kapital?']], { ganz: 1 }),
    z('K', 'Kapital', 300000, '€', { min: 1, wenn: v => v.art !== 'kapital' }), z('rate', 'Wunschrate', 1500, '€/Monat', { min: 0.01, wenn: v => v.art === 'rate' || v.art === 'kapital' }), z('rest', 'Soll übrig bleiben', 100000, '€', { min: 0, wenn: v => v.art === 'rest' }), z('q', 'Auszahlung', 4, '% p.a.', { min: 0.01, max: 100, wenn: v => v.art === 'quote' }),
    { ...jahreF(25, 70), n: 'Dauer', wenn: v => v.art !== 'rate' }, z('r', 'Rendite', 5, '% p.a.', { min: -50, max: 50 }), z('inf', 'Inflation', 2, '% p.a.', { min: -20, max: 50 }),
    { ...h('dyn', 'Rate steigt jedes Jahr mit der Inflation', false), wenn: v => v.art !== 'real' && v.art !== 'quote' }, ...STEUER, z('gew', 'Gewinn im Depot', 40, '% vom Wert', { min: 0, max: 100, ganz: 1, wenn: v => v.steuer })],
  r(v) {
    const st = steuer(v), g = st ? v.gew : 0, A = v.art, o = { r: v.r, infl: v.inf, dyn: v.dyn, st, jahre: v.jahre }, real = { ...o, dyn: true }; let K0 = v.K, rate = v.rate, O = o;
    if (A === 'kapital') { K0 = K.auszahlkapital(rate, g, o); muss(K0 !== null, 'Dafür gibt es kein ausreichendes Kapital.'); }
    const endReal = K0 * K.auf(v.inf, v.jahre), R = { verzehr: () => K.auszahlrate(K0, g, o, 0), erhalt: () => K.auszahlrate(K0, g, o, K0), real: () => K.auszahlrate(K0, g, real, endReal), rest: () => K.auszahlrate(K0, g, o, v.rest) };
    if (R[A]) { rate = R[A](); muss(rate !== null, { rest: 'So viel bleibt bei dieser Rendite auch ohne Auszahlung nicht übrig.', erhalt: 'Ohne positive Rendite lässt sich das Kapital nicht erhalten.', real: 'Dafür muss die Rendite mindestens so hoch sein wie die Inflation.' }[A] || 'Keine Auszahlung möglich.'); if (A === 'real') O = real; }
    if (A === 'rate') O = { ...o, jahre: 100 };
    const a = K.auszahlplan(K0, g, A === 'quote' ? { ...o, dyn: false, quote: v.q } : { ...O, rate }), ewig = A === 'rate' && a.leer === null, rows = ewig ? a.rows.slice(0, 41) : a.rows, J = rows.length - 1, E = rows[J], sum = f => rows.reduce((x, q) => x + q[f], 0), heute = (b, j) => b / K.auf(v.inf, j), steigt = A !== 'quote' && (v.dyn || A === 'real');
    const vgl = (n, x, oo) => { if (x === null) return [n, 'nicht möglich', '–']; const b = K.auszahlplan(K0, g, { ...oo, rate: x }); return [n, eur2(x), eur(b.rest)]; };
    return { kopf: A === 'rate' ? 'So lange reicht dein Geld' : A === 'kapital' ? 'Nötiges Kapital' : A === 'quote' ? 'Auszahlung im Monat, 1. Jahr' : 'Mögliche Auszahlung im Monat', wert: A === 'rate' ? ewig ? 'über 100 Jahre' : dauer(a.leer) : A === 'kapital' ? eur(K0) : eur2(rows[1].rate),
      satz: { verzehr: `Nach ${v.jahre} Jahren ist das Kapital aufgebraucht.`, erhalt: `Nach ${v.jahre} Jahren sind noch ${eur(a.rest)} da, so viel wie am Anfang.`, real: `Kapital und Rate wachsen mit der Inflation. Nach ${v.jahre} Jahren sind es ${eur(a.rest)}, das entspricht heute ${eur(heute(a.rest, v.jahre))}.`, rest: `Nach ${v.jahre} Jahren bleiben ${eur(a.rest)} übrig.`, rate: ewig ? 'Die Rendite trägt die Rate, das Kapital geht nicht aus.' : `So lange bekommst du ${eur2(rate)} im Monat in voller Höhe.`, quote: `Die Rate wird jedes Jahr neu berechnet und schwankt mit dem Depot. Im ${J}. Jahr sind es ${eur2(E.rate)}.`, kapital: `Damit bekommst du ${v.jahre} Jahre lang ${eur2(rate)} im Monat, dann ist es aufgebraucht.` }[A] + (steigt && A !== 'real' ? ' Die Rate steigt jedes Jahr mit der Inflation.' : '') + (st ? ' Alle Raten sind nach Steuer.' : ''),
      kach: [['Ausgezahlt', eur(sum('n')), `in ${J} Jahren${st ? ', nach Steuer' : ''}`], ...(st ? [['Steuer', eur(sum('st')), `in ${J} Jahren`]] : []), ['Kapital am Ende', eur(E.w), `heutige Kaufkraft ${eur(heute(E.w, J))}`], [`Kaufkraft der Rate im ${J}. Jahr`, eur2(heute(E.rate, J - 1)), 'in heutigem Geld'], ['Auszahlung im 1. Jahr', pz((rows[1].n + rows[1].st) / K0 * 100), 'vom Kapital']],
      bild: { t: 'Kapital im Zeitverlauf', x: 'Jahr', s: [['Kapital', rows.map(q => [q.j, q.w])], ['Kaufkraft', rows.map(q => [q.j, heute(q.w, q.j)])]] },
      tab: [...(A === 'rate' ? [] : [{ t: `Vergleich über ${v.jahre} Jahre`, k: ['Art', 'Im Monat', 'Am Ende da'], z: [vgl('Mit Verzehr', R.verzehr(), o), vgl('Kapital bleibt', R.erhalt(), o), vgl('Kaufkraft bleibt', R.real(), real)] }]), { t: 'Verlauf Jahr für Jahr', zu: 1, k: ['Jahr', 'Im Monat', ...(st ? ['Steuer'] : []), 'Kapital'], z: rows.slice(1).map(q => [String(q.j), eur2(q.rate), ...(st ? [eur(q.st)] : []), eur(q.w)]) }] };
  }, e: ['Auszahlung am Monatsende, gleichmäßige Rendite nach Kosten. Echte Kurse schwanken: Ein Einbruch in den ersten Jahren lässt das Geld deutlich früher ausgehen.', '„Kapital bleibt“ erhält den Betrag in Euro, „Kaufkraft bleibt“ erhöht Kapital und Rate jedes Jahr um die Inflation.', 'Mit Steuer: 26,375 % auf den Gewinnanteil jeder Auszahlung, der Freibetrag (1.000 €, zusammen veranlagt 2.000 €) gilt jedes Jahr neu. Der Gewinn wird anteilig verteilt. Banken verkaufen die ältesten Anteile zuerst, am Anfang kann die Steuer also höher sein. Die Vorabpauschale ist nicht enthalten.'] },

{ id: 'investition', n: 'Investition', i: 'Lohnt sich eine Anschaffung, etwa eine Maschine? Kapitalwert, interner Zins und Zeit bis zum Rückfluss.', w: 'kapitalwert npv irr amortisation maschine',
  f: [z('k0', 'Anschaffung', 30000, '€', { min: 0.01 }), z('r', 'Geforderte Rendite', 8, '% p.a.', { min: -50, max: 100 }), z('rest', 'Restwert am Ende', 3000, '€', { min: 0, ganz: 1 }), { a: 'l', id: 'fl', n: 'Überschuss je Jahr', s: [['b', 'Betrag €']], w: [7000, 8000, 8500, 8500, 8000].map(b => ({ b })) }],
  r(v) {
    muss(v.fl.length, 'Trage mindestens ein Jahr ein.');
    const F = [-v.k0, ...v.fl.map(a => a.b)]; F[F.length - 1] += v.rest; const kw = K.kapitalwert(v.r, F), irr = K.xirr(F.map((b, i) => [i * 365, b])); let c = 0, am = null; const C = F.map((b, i) => { const vor = c; c += b; if (am === null && i && c >= 0) am = i - 1 + -vor / b; return [i, c]; });
    return { kopf: 'Kapitalwert', wert: eur(kw), satz: kw >= 0 ? `Die Anschaffung bringt mehr als deine geforderten ${pz(v.r)}.` : `Die Anschaffung verfehlt deine geforderten ${pz(v.r)}.`,
      kach: [['Interner Zins', irr === null ? 'nicht lösbar' : pz(irr)], ['Geld zurück nach', am === null ? 'gar nicht' : nf(am, 1) + ' Jahren', 'ohne Zinsen'], ['Überschuss ohne Zinsen', eur(c)]], bild: { t: 'Aufsummierter Geldfluss', x: 'Jahr', s: [['Geldfluss', C]] } };
  }, e: ['Überschuss je Jahr = zusätzliche Einnahmen oder gesparte Kosten minus laufende Kosten, jeweils am Jahresende.', 'Abschreibung und Steuer sind nicht enthalten.'] },

['Kredit und Immobilie'],
{ id: 'kredit', n: 'Kredit und Tilgung', i: 'Monatsrate, Restschuld und Zinskosten für Baufinanzierung oder Ratenkredit.', w: 'annuität darlehen baufinanzierung restschuld sondertilgung',
  f: [z('b', 'Darlehen', 250000, '€', { min: 1 }), z('zi', 'Sollzins', 3.8, '% p.a.', { min: 0, max: 50 }), s('art', 'Vorgabe', 't', [['t', 'Anfängliche Tilgung'], ['r', 'Monatsrate'], ['l', 'Gesamtlaufzeit']], { ganz: 1 }), z('t', 'Tilgung', 2, '% p.a.', { min: 0.1, wenn: v => v.art === 't' }), z('ra', 'Monatsrate', 1300, '€', { min: 1, wenn: v => v.art === 'r' }), z('lz', 'Laufzeit', 25, 'Jahre', { min: 1, max: 60, ganzz: 1, wenn: v => v.art === 'l' }), z('bi', 'Zinsbindung', 10, 'Jahre', { min: 1, max: 60, ganzz: 1 }), z('so', 'Sondertilgung', 0, '€/Jahr', { min: 0, ganz: 1 })],
  r(v) {
    const ra = v.art === 't' ? v.b * (v.zi + v.t) / 1200 : v.art === 'r' ? v.ra : K.annuitaet(v.b, v.zi, v.lz * 12); muss(ra > v.b * v.zi / 1200 + 0.005, `Die Rate deckt nicht einmal die Zinsen von ${eur2(v.b * v.zi / 1200)} im ersten Monat.`);
    const A = K.kredit(v.b, v.zi, ra, v.so), O = K.kredit(v.b, v.zi, ra, 0), q = A.rows[Math.min(v.bi, A.rows.length - 1)];
    return { kopf: 'Monatsrate', wert: eur2(ra), satz: `Nach ${v.bi} Jahren Zinsbindung sind noch ${eur(q[1])} offen.`,
      kach: [['Schuldenfrei nach', A.monate === null ? 'über 80 Jahren' : dauer(A.monate), 'bei gleichem Zins'], ['Zinsen insgesamt', eur(A.zinsen)], ['Effektivzins ohne Gebühren', pz((Math.pow(1 + v.zi / 1200, 12) - 1) * 100, 2)], ...(v.so ? [['Gespart durch Sondertilgung', eur(O.zinsen - A.zinsen), A.monate !== null && O.monate !== null ? dauer(O.monate - A.monate) + ' früher fertig' : '']] : [])],
      bild: { t: 'Restschuld', x: 'Jahr', s: [['Restschuld', A.rows.map(a => [a[0], a[1]])]] }, tab: [{ t: 'Tilgungsplan', zu: 1, k: ['Jahr', 'Zinsen', 'Tilgung', 'Restschuld'], z: A.rows.slice(1).map(a => [String(a[0]), eur(a[2]), eur(a[3]), eur(a[1])]) }] };
  }, e: ['Gleichbleibende Monatsrate, Zinsen monatlich auf die Restschuld, Sondertilgung am Jahresende.', 'Nach der Zinsbindung gilt ein neuer Zins. Laufzeit und Gesamtzinsen sind deshalb nur eine Orientierung.'] },

{ id: 'mieten-kaufen', n: 'Mieten oder kaufen', i: 'Zwei Haushalte mit gleichem Budget: Einer kauft, der andere mietet und legt den Unterschied an.', w: 'eigenheim haus wohnung',
  f: [z('preis', 'Kaufpreis', 400000, '€', { min: 1 }), z('neben', 'Kaufnebenkosten', 10, '%', { min: 0, max: 50 }), z('ek', 'Eigenkapital', 100000, '€', { min: 0 }), z('zins', 'Sollzins', 3.8, '% p.a.', { min: 0, max: 30 }), z('tilgung', 'Tilgung', 2, '% p.a.', { min: 0, max: 50 }), z('instand', 'Instandhaltung', 1, '% p.a.', { min: 0, max: 20 }), z('wert', 'Wertsteigerung', 2, '% p.a.', { min: -20, max: 30 }), z('miete', 'Kaltmiete', 1250, '€/Monat', { min: 0 }), z('mietplus', 'Miete steigt um', 2, '% p.a.', { min: -10, max: 30 }), z('rendite', 'Geldanlage netto', 5, '% p.a.', { min: -20, max: 30 }), jahreF(20)],
  r(v) {
    const a = K.mietenKaufen(v), R = a.rows, e = R[v.jahre], d = e[1] - e[2]; let w = null; for (let i = R.length - 1; i > 0 && R[i][1] >= R[i][2]; i--) w = i;
    return { kopf: `Vorsprung nach ${v.jahre} Jahren`, wert: eur(Math.abs(d)), satz: `${d >= 0 ? 'Kaufen' : 'Mieten und anlegen'} führt mit diesen Annahmen zu mehr Vermögen.`,
      kach: [['Vermögen Käufer', eur(e[1]), 'Haus minus Restschuld'], ['Vermögen Mieter', eur(e[2]), 'Geldanlage'], ['Darlehen', eur(a.darlehen), 'Rate ' + eur(a.rate) + ' im Monat'], ['Kaufen liegt vorn', w === null ? 'nicht in der Laufzeit' : 'ab Jahr ' + w]],
      bild: { t: 'Vermögen im Vergleich', x: 'Jahr', s: [['Käufer', R.map(a => [a[0], a[1]])], ['Mieter', R.map(a => [a[0], a[2]])]] } };
  }, e: ['Wer im Monat weniger zahlt, legt den Unterschied zur Rendite der Geldanlage an. Nach der Tilgung legt auch der Käufer an.', 'Instandhaltung bezieht sich auf den Kaufpreis und steigt wie die Miete. Nebenkosten, die Mieter und Eigentümer gleich zahlen, fehlen.', 'Der Zins bleibt über die gesamte Laufzeit gleich.'] },

{ id: 'mietrendite', n: 'Vermietete Immobilie', i: 'Mietrendite, monatlicher Überschuss und Rendite auf dein Eigenkapital vor Steuer.', w: 'immobilie kapitalanlage cashflow mietrendite',
  f: [z('p', 'Kaufpreis', 220000, '€', { min: 1 }), z('nk', 'Kaufnebenkosten', 10, '%', { min: 0 }), z('m', 'Kaltmiete', 850, '€/Monat', { min: 0 }), z('leer', 'Mietausfall', 3, '%', { min: 0, max: 100 }), z('ko', 'Nicht umlegbare Kosten', 130, '€/Monat', { min: 0, ganz: 1 }), z('ek', 'Eigenkapital', 60000, '€', { min: 0.01 }), z('zi', 'Sollzins', 3.9, '% p.a.', { min: 0 }), z('ti', 'Tilgung', 2, '% p.a.', { min: 0, ganz: 1 })],
  r(v) {
    const ges = v.p * (1 + v.nk / 100), jm = v.m * 12, rein = jm * (1 - v.leer / 100) - v.ko * 12, d = Math.max(0, ges - v.ek), ra = d * (v.zi + v.ti) / 100, cf = rein - ra, ekr = (rein - d * v.zi / 100) / Math.min(v.ek, ges) * 100;
    return { kopf: cf >= 0 ? 'Überschuss im Monat' : 'Zuschuss im Monat', wert: eur2(Math.abs(cf) / 12), satz: cf >= 0 ? 'Die Miete deckt Kosten, Zinsen und Tilgung.' : 'So viel zahlst du aus eigener Tasche dazu, damit Kosten, Zinsen und Tilgung gedeckt sind.',
      kach: [['Bruttomietrendite', pz(jm / v.p * 100, 2), jm ? 'Kaufpreis = ' + x1(v.p / jm) + ' Jahresmieten' : ''], ['Nettomietrendite', pz(rein / ges * 100, 2), 'nach Kosten, auf Gesamtpreis'], ['Rendite auf Eigenkapital', pz(ekr), 'ohne Wertsteigerung'], ['Darlehen', eur(d), 'Rate ' + eur2(ra / 12)]] };
  }, e: ['Alle Werte gelten für das erste Jahr und vor Steuer. Abschreibung und Wertänderung sind nicht enthalten.', 'Ist der Nettomietertrag niedriger als der Kreditzins, drückt jeder geliehene Euro die Rendite.'] },

['Steuer und Betrieb'],
{ id: 'einkommensteuer', n: 'Einkommensteuer', i: 'Steuer, Soli und was von Lohn oder Gewinn übrig bleibt. Steuertarif 2026, er gilt auch 2027, solange der Bundestag die geplante Reform nicht beschließt. Sozialabgaben 2027.', w: 'selbständig freiwillig versichert höchstbeitrag krankenkasse brutto netto bruttolohn lohnsteuer sozialabgaben monatlich verdienst gehalt zusammenveranlagung grenzsteuersatz splitting soli grundfreibetrag',
  f: [s('paar', 'Veranlagung', '0', [['0', 'einzeln'], ['1', 'zusammen (Splitting)']], { ganz: 1 }),
    ...PERSON('', 'Dein Einkommen ist', 'Dein Einkommen', 'Angabe', 60000, () => true), ...PERSON('2', 'Das 2. Einkommen ist', '2. Einkommen', 'Angabe 2. Einkommen', 0, v => +v.paar === 1),
    s('kind', 'Zuschlag zur Pflege', '0', [['0', 'mit Kind'], ['1', 'kinderlos']], { ganz: 1, wenn: v => +v.art > 0 || +v.paar === 1 && +v.art2 > 0 }), { ...KIRCHE, ganz: 1 }],
  r(v) {
    const p = v.paar === 1, person = x => { const w = v['zve' + x] * v['takt' + x], art = v['art' + x], kinderlos = v.kind === 1; return art === 1 ? K.lohn(w, kinderlos) : art === 2 ? K.selbst(w, { art: v['frei' + x], eigen: v['eigen' + x], krankengeld: v['kg' + x] === 1, rente: v['rente' + x], kinderlos }) : { zve: w, brutto: w, sozial: 0, direkt: true }; };
    const L = [person(''), ...(p ? [person('2')] : [])], sum = f => L.reduce((a, q) => a + q[f], 0), lohn = L.some(q => !q.direkt);
    const ges = sum('zve'), ein = sum('brutto'), soz = sum('sozial'), a = K.einkommen(ges, p, v.kirche), netto = ein - soz - a.summe, m = Math.max(p ? 200000 : 100000, ges * 1.5), P = Array.from({ length: 41 }, (_, i) => m * i / 40).map(q => [q, K.einkommen(q, p, v.kirche)]);
    const ab = f => L.map(q => q.direkt || !q[f] ? '–' : '−' + eur(q[f])), mini = L.some(q => q.mini && q.brutto > 0);
    return { kopf: 'Steuer im Jahr', wert: eur2(a.summe), satz: `Das sind ${eur2(a.summe / 12)} im Monat. ${lohn ? `Nach Steuer und Sozialabgaben bleiben im Schnitt ${eur(netto / 12)} im Monat.` : `Es bleiben ${eur(netto)} im Jahr.`} Von weiteren 1.000 € zu versteuerndem Einkommen gehen ${eur(a.grenz * 10)} an Steuern ab.${mini ? ' Bis 633 € im Monat zählt der Lohn hier als Minijob ohne Abzüge.' : ''}`,
      kach: [...(lohn ? [['Netto im Jahr', eur(netto), `von ${eur(ein)}`], ['Sozialabgaben', eur(soz)]] : []), ['Zu versteuern', eur(ges), p ? `${eur(L[0].zve)} + ${eur(L[1].zve)}` : ''], ['Einkommensteuer', eur(a.est)], ['Solidaritätszuschlag', eur2(a.soli)], ...(v.kirche ? [['Kirchensteuer', eur2(a.kirche)]] : []), ['Durchschnittssatz', pz(a.schnitt), 'vom zu versteuernden Einkommen'], ['Grenzsteuersatz', pz(a.grenz)]],
      tab: lohn ? [{ t: 'Vom Einkommen zum zu versteuernden Betrag', k: ['Pro Jahr', 'Du', ...(p ? ['2. Einkommen'] : [])], z: [['Einkommen', ...L.map(q => eur(q.brutto))], ['Werbungskosten', ...ab('wk')], ['Vorsorge', ...ab('vorsorge')], ['Sonderausgaben', ...ab('sa')], ['Zu versteuern', ...L.map(q => eur(q.zve))]] },
        { t: 'Sozialabgaben', k: ['Pro Jahr', 'Du', ...(p ? ['2. Einkommen'] : [])], z: [['Rente', 'rv'], ['Krankenkasse', 'kv'], ['Pflege', 'pv'], ['Arbeitslosigkeit', 'av']].map(q => [q[0], ...L.map(l => l.direkt ? '–' : eur(l[q[1]]))]) }] : [],
      bild: { t: 'Steuersatz nach zu versteuerndem Einkommen in Prozent', x: 'Zu versteuerndes Einkommen', fx: eur, fy: a => pz(a), s: [['Grenzsteuersatz', P.map(q => [q[0], q[1].grenz])], ['Durchschnitt', P.map(q => [q[0], q[1].schnitt])]] } };
  }, e: ['Monatliche Angaben zählen mal 12. Weihnachts- und Urlaubsgeld auf die Monate verteilen oder jährlich eingeben.', 'Bruttolohn: geschätzt für gesetzlich Versicherte. Abgezogen werden 1.230 € Werbungskosten, 36 € Sonderausgaben und die abziehbaren Beiträge zu Rente, Kranken- und Pflegeversicherung. Höhere eigene Ausgaben senken die Steuer weiter.', 'Beiträge 2027: Rente 9,3 %, Krankenkasse 8,75 % (mit durchschnittlichem Zusatzbeitrag von 2,9 %), Pflege 1,8 % (kinderlos 2,7 %), Arbeitslosenversicherung 1,3 %. Grenzen: 8.850 € und 6.375 € im Monat.', 'Gewinn, selbständig: ohne Abzüge wie bei Angestellten. Kranken- und Pflegeversicherung zahlst du ganz selbst: 14,0 % (mit Krankengeld 14,6 %) plus 2,9 % durchschnittlicher Zusatzbeitrag und 3,6 % Pflege (kinderlos 4,5 %), auf höchstens 6.375 € und mindestens 1.376,67 € im Monat. Weicht deine Kasse ab, gib deinen Beitrag selbst ein. Gewerbesteuer ist nicht abgezogen.', 'Nicht enthalten: Private Krankenversicherung, der höhere Pflegeanteil in Sachsen, Abschläge ab dem 2. Kind, Kinderfreibeträge und Gewerbesteueranrechnung.', 'Gerechnet wird die Jahressteuer. Der monatliche Abzug auf der Lohnabrechnung hängt von der Steuerklasse ab.', 'Zu versteuerndes Einkommen: der Betrag aus dem Steuerbescheid, ohne weitere Abzüge gerechnet.', 'Grundfreibetrag 12.348 €, Spitzensatz 42 % ab 69.879 €, 45 % ab 277.826 € (einzeln). Soli erst ab 20.350 € Einkommensteuer (zusammen 40.700 €), darüber gleitend.', '<a href="https://www.gesetze-im-internet.de/estg/__32a.html">§ 32a EStG</a> · <a href="https://www.hansalog.de/jahreswechsel-2026-2027-lohnabrechnung">Sozialabgaben 2027</a> · <a href="https://www.krankenkassen-transparent.de/aenderungen-2027-kranken-pflegeversicherung">Pflegebeitrag 2027</a> · <a href="https://www.finanzen.net/ratgeber/news/das-aendert-sich-2027-steuern-abgaben-und-depot-22-12-2026-03/">Stand der Reform 2027</a>'] },

{ id: 'gewerbesteuer', n: 'Gewerbesteuer', i: 'Für Einzelunternehmen und Personengesellschaften, mit Anrechnung auf die Einkommensteuer.', w: 'hebesatz messbetrag selbständig',
  f: [z('g', 'Gewinn aus Gewerbebetrieb', 80000, '€', { min: 0, ganz: 1 }), z('h', 'Hebesatz deiner Gemeinde', 400, '%', { min: 200, max: 1000, ganz: 1 })],
  r(v) { const a = K.gewerbe(v.g, v.h); return { kopf: 'Gewerbesteuer', wert: eur2(a.steuer), satz: a.steuer === 0 ? 'Bis 24.500 € Gewinn fällt keine Gewerbesteuer an.' : `Davon werden bis zu ${eur2(a.anrechnung)} auf deine Einkommensteuer angerechnet.`, kach: [['Messbetrag', eur2(a.mess), '3,5 % von ' + eur(a.ertrag)], ['Bleibt als Belastung', eur2(a.steuer - a.anrechnung), 'wenn genug Einkommensteuer anfällt']] }; },
  e: ['(Gewinn, abgerundet auf 100 € − 24.500 €) × 3,5 % × Hebesatz.', 'Angerechnet wird das Vierfache des Messbetrags, höchstens die gezahlte Gewerbesteuer und die Einkommensteuer auf den Gewerbebetrieb. Hinzurechnungen und Kürzungen fehlen.'] },

{ id: 'stundensatz', n: 'Stundensatz', i: 'Was eine Arbeitsstunde kosten muss, damit Betriebskosten und dein Wunschgewinn gedeckt sind.', w: 'kalkulation handwerk selbständig verrechnungssatz',
  f: [z('ge', 'Gewinn vor Steuer', 70000, '€/Jahr', { min: 0 }), z('ko', 'Betriebskosten', 45000, '€/Jahr', { min: 0 }), k('Arbeitszeit'), z('at', 'Werktage Mo–Fr', 261, 'Tage', { min: 1, max: 366 }), z('fei', 'Feiertage', 10, 'Tage', { min: 0 }), z('url', 'Urlaub', 28, 'Tage', { min: 0 }), z('kr', 'Krank, Schulung', 10, 'Tage', { min: 0 }), z('std', 'Stunden je Tag', 8, 'Std.', { min: 0.1, max: 24 }), z('pro', 'Davon berechenbar', 65, '%', { min: 1, max: 100 }), k('Aufschlag'), z('wa', 'Wagnis', 5, '%', { min: 0 }), z('ust', 'Umsatzsteuer', 19, '%', { min: 0 })],
  r(v) { const t = v.at - v.fei - v.url - v.kr; muss(t > 0, 'Es bleiben keine Arbeitstage übrig.'); const st = t * v.std * v.pro / 100, n = (v.ge + v.ko) / st * (1 + v.wa / 100), plus = (v.ge + v.ko) / (t * v.std * Math.min(100, v.pro + 5) / 100) * (1 + v.wa / 100); return { kopf: 'Stundensatz netto', wert: eur2(n), satz: `Mit Umsatzsteuer stehen ${eur2(n * (1 + v.ust / 100))} auf der Rechnung.`, kach: [['Berechenbare Stunden', nf(st, 0), t + ' Arbeitstage im Jahr'], ['Nötiger Umsatz', eur(n * st), 'aus Arbeitszeit, netto'], ['Tagessatz', eur2(n * v.std), 'bei ' + x1(v.std) + ' Std.'], ['5 Punkte mehr Auslastung', eur2(plus), 'dann reicht dieser Satz']] }; },
  e: ['(Gewinn + Kosten) ÷ berechenbare Stunden × (1 + Wagnis).', 'Aus dem Gewinn zahlst du Einkommensteuer, Krankenversicherung und Altersvorsorge. Material gehört nicht in die Betriebskosten, sondern extra auf die Rechnung.'] },

{ id: 'marge', n: 'Marge und Gewinnschwelle', i: 'Aufschlag, Marge und die Menge, ab der du Gewinn machst.', w: 'break even deckungsbeitrag aufschlag handelsspanne preis',
  f: [z('ek', 'Kosten je Stück', 40, '€', { min: 0.0001 }), z('vk', 'Verkaufspreis netto', 65, '€', { min: 0.0001 }), z('fix', 'Fixkosten', 5000, '€', { min: 0 }), z('men', 'Geplante Menge', 300, 'Stück', { min: 0 }), z('rab', 'Rabatt', 0, '%', { min: 0, max: 99, ganz: 1 })],
  r(v) { const p = v.vk * (1 - v.rab / 100), d = p - v.ek, be = d > 0 ? Math.ceil(v.fix / d - 1e-9) : null, g = d * v.men - v.fix, m = Math.max(v.men, be || 0, 1) * 1.3; return { kopf: 'Gewinnschwelle', wert: be === null ? 'nie' : nf(be, 0) + ' Stück', satz: be === null ? 'Der Preis deckt nicht einmal die Kosten je Stück.' : `Bei ${nf(v.men, 0)} Stück ${g >= 0 ? 'machst du ' + eur(g) + ' Gewinn.' : 'fehlen dir ' + eur(-g) + '.'}`, kach: [['Deckungsbeitrag', eur2(d), 'je Stück'], ['Marge', pz(d / p * 100), 'vom Verkaufspreis'], ['Aufschlag', pz(d / v.ek * 100), 'auf die Kosten']], bild: { t: 'Umsatz und Kosten nach Menge', x: 'Menge', fx: a => nf(a, 0), s: [['Umsatz', [[0, 0], [m, m * p]]], ['Kosten', [[0, v.fix], [m, v.fix + m * v.ek]]]] } }; },
  e: ['Gewinnschwelle = Fixkosten ÷ Deckungsbeitrag je Stück, aufgerundet. Alle Preise ohne Umsatzsteuer.', 'Marge und Aufschlag sind nicht dasselbe: 50 % Aufschlag sind nur 33,3 % Marge.'] },

{ id: 'mehrwertsteuer', n: 'Mehrwertsteuer', i: 'Steuer aufschlagen oder herausrechnen.', w: 'umsatzsteuer brutto netto 19 7',
  f: [z('b', 'Betrag', 1000, '€', { ganz: 1 }), s('ri', 'Der Betrag ist', 'n', [['n', 'netto'], ['b', 'brutto']]), s('sa', 'Steuersatz', '19', [['19', '19 %'], ['7', '7 %']])],
  r(v) { const n = v.ri === 'n' ? v.b : v.b / (1 + v.sa / 100), st = n * v.sa / 100; return { kopf: v.ri === 'n' ? 'Brutto' : 'Netto', wert: eur2(v.ri === 'n' ? n + st : n), satz: `Darin ${v.ri === 'n' ? 'enthalten' : 'nicht enthalten'}: ${eur2(st)} Mehrwertsteuer.`, kach: [['Netto', eur2(n)], ['Mehrwertsteuer', eur2(st), pz(v.sa, 0)], ['Brutto', eur2(n + st)]] }; },
  e: ['Brutto = Netto × (1 + Satz). Beim Herausrechnen wird geteilt, nicht 19 % vom Brutto abgezogen.'] }
];

// ---------------- Oberfläche ----------------
const $ = i => document.getElementById('fin-' + i), esc = t => String(t).replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
const LISTE = RECHNER.filter(r => r.id), KEY = 'sfr_v1', FARBE = ['var(--s1)', 'var(--s2)', 'var(--s3)'];
const EIN = typeof window.radarTab === 'function', AKTIEN = window.FIN_AKTIEN || {}; // eingebettet in die App?
let Z = {}, akt = LISTE[0], letzt = null;
const zahl = t => { t = String(t).replace(/[\s€%]/g, '').replace('−', '-'); if (t.includes(',')) t = t.replace(/\./g, '').replace(',', '.'); else if (/^-?\d{1,3}(\.\d{3})+$/.test(t)) t = t.replace(/\./g, ''); return /^-?(\d+\.?\d*|\.\d+)$/.test(t) ? +t : NaN; };
const zeig = n => typeof n === 'number' && isFinite(n) ? n.toLocaleString('de-DE', { maximumFractionDigits: 6 }) : String(n ?? '');
const kopie = o => JSON.parse(JSON.stringify(o));
const vorgabe = r => Object.fromEntries(r.f.filter(f => f.id).map(f => [f.id, kopie(f.w)]));
const werte = r => Z[r.id] = { ...vorgabe(r), ...Z[r.id] };
const PRIV = ['stk', 'kk', 'vk', '_pos'];   // Depotwerte liegen nur in „Mein Depot“ und werden hier nicht noch einmal gespeichert
const merken = () => { try { const o = { ...Z }; if (o.verkaufsrechner) { o.verkaufsrechner = { ...o.verkaufsrechner }; PRIV.forEach(i => delete o.verkaufsrechner[i]); } localStorage.setItem(KEY, JSON.stringify(o)); } catch (e) {} };
const laden = o => { if (o && typeof o === 'object') for (const r of LISTE) { const a = o[r.id]; if (!a) continue; const v = vorgabe(r); for (const i in v) if (a[i] !== undefined && a[i] !== null && Array.isArray(a[i]) === Array.isArray(v[i])) v[i] = a[i]; if (typeof a._name === 'string') v._name = a._name; Z[r.id] = v; } };

const eingabe = (id, n, w, e, extra = '') => `<label>${esc(n)}<span class="ein"><input id="${id}" value="${esc(w)}" ${extra || 'inputmode="decimal"'}>${e ? `<i>${esc(e)}</i>` : ''}</span></label>`;
function formular() {
  const v = werte(akt); let o = '', offen = 0; const auf = () => offen ? '' : (offen = 1, '<div class="zwei">'), zu = () => offen ? (offen = 0, '</div>') : '';
  for (const f of akt.f) {
    if (f.a === 'k') { o += zu() + `<h3>${esc(f.n)}</h3>`; continue; }
    if (f.a === 'l') { const sp = f.s.map(c => c[2] === 't' ? '1.5fr' : '1fr').join(' ') + ' 40px';
      o += zu() + `<h3>${esc(f.n)}</h3>` + v[f.id].map((r, i) => `<div class="zeile" style="grid-template-columns:${sp}">${f.s.map(c => eingabe(`f-${f.id}-${i}-${c[0]}`, f.s.length > 1 ? c[1] : i + 1 + '. Jahr', c[2] ? r[c[0]] : zeig(r[c[0]]), '', `data-l="${f.id}" data-i="${i}" data-c="${c[0]}" ${c[2] === 'd' ? 'type="date"' : c[2] === 't' ? 'data-t="1"' : 'inputmode="decimal"'}`)).join('')}<button type="button" class="weg" data-weg="${f.id}" data-i="${i}" aria-label="Zeile ${i + 1} entfernen">×</button></div>`).join('') + `<button type="button" data-neu="${f.id}">Zeile hinzufügen</button><p style="margin:0 0 12px"></p>`; continue; }
    o += auf(); const c = f.ganz || f.a === 'h' ? ' class="ganz"' : '', id = 'f-' + f.id;
    o += `<div${c} data-f="${f.id}">` + (f.a === 's' ? `<label>${esc(f.n)}<select id="${id}">${f.opt.map(p => `<option value="${p[0]}"${String(v[f.id]) === p[0] ? ' selected' : ''}>${esc(p[1])}</option>`).join('')}</select></label>` : f.a === 'h' ? `<label class="ha"><input type="checkbox" id="${id}"${v[f.id] ? ' checked' : ''}>${esc(f.n)}</label>` : f.a === 'r' ? `<label>${esc(f.n)}<span class="regler"><input type="range" id="${id}" min="0" max="${f.max}" step="1" value="${esc(v[f.id])}"><output for="${id}">${esc(v[f.id] + ' ' + f.e)}</output></span></label>` : f.a === 'd' ? eingabe(id, f.n, v[f.id], '', 'type="date"') : eingabe(id, f.n, zeig(v[f.id]), f.e)) + '</div>';
  }
  if (akt.id === 'aktie-bewerten' && Object.keys(AKTIEN).length) o = `<label class="radar">Aktie aus dem Screener<input id="fin-radar" list="fin-dl" placeholder="Name oder Kürzel"></label><datalist id="fin-dl">${Object.entries(AKTIEN).map(([t, a]) => `<option value="${esc(a[0])} (${esc(t)})">`).join('')}</datalist>` + o;
  if (akt.id === 'verkaufsrechner' && EIN && window.meinDepotPositionen) o = `<label class="radar">Position aus „Mein Depot“<select id="fin-pos"></select></label>` + o;
  $('form').innerHTML = o + zu() + '<div class="fuss"><button type="button" id="fin-kopieren">Ergebnis kopieren</button><button type="button" id="fin-zurueck">Startwerte</button></div>';
  positionen();
}
const POS = () => window.meinDepotPositionen ? window.meinDepotPositionen() : [];
function positionen() { // Auswahl füllen, auch wenn sich das Depot inzwischen geändert hat
  const e = $('pos'); if (!e) return; const P = POS(), v = werte(akt); if (!P.some(p => p.t === v._pos)) delete v._pos;
  e.innerHTML = `<option value="">${P.length ? 'Bitte wählen oder unten selbst eintragen' : 'Noch keine Bestände in „Mein Depot“'}</option>` + P.map(p => `<option value="${esc(p.t)}"${p.t === v._pos ? ' selected' : ''}>${esc(p.n)} (${esc(p.t)})</option>`).join('');
}
window.finPositionenNeu = positionen;
function rechne() {
  const v = werte(akt), w = {}; let E;
  for (const f of akt.f) if (f.wenn) $('form').querySelector(`[data-f="${f.id}"]`).hidden = !f.wenn(v);
  try {
    for (const f of akt.f) { if (!f.id) continue; let a = v[f.id];
      if (f.leer && (a === '' || a === null)) a = NaN; // keine Angabe
      else if (f.a === 'z' && !(f.wenn && !f.wenn(v))) { a = typeof a === 'number' ? a : zahl(a); muss(isFinite(a), `Bitte bei „${f.n}“ eine Zahl eintragen.`); muss(f.min === undefined || a >= f.min, `„${f.n}“ muss mindestens ${zeig(f.min)} sein.`); muss(f.max === undefined || a <= f.max, `„${f.n}“ darf höchstens ${zeig(f.max)} sein.`); muss(!f.ganzz || Number.isInteger(a), `„${f.n}“ muss eine ganze Zahl sein.`); }
      if (f.a === 's' && /^\d+$/.test(a)) a = +a;
      if (f.a === 'l') a = a.map((r, i) => Object.fromEntries(f.s.map(c => { const q = c[2] ? r[c[0]] : typeof r[c[0]] === 'number' ? r[c[0]] : r[c[0]] === '' ? 0 : zahl(r[c[0]]); muss(c[2] || isFinite(q), `Bitte in Zeile ${i + 1} bei „${c[1]}“ eine Zahl eintragen.`); return [c[0], q]; })));
      w[f.id] = a; }
    E = akt.r(w);
    muss(!/NaN|∞/.test(JSON.stringify([E.wert, E.satz, E.kach])), 'Mit diesen Werten lässt sich kein Ergebnis berechnen.');
  } catch (e) { letzt = null; $('erg').innerHTML = `<p class="fehler">${esc(e.message)}</p>`; return; }
  if (E.regler) $('form').querySelector('.regler output').textContent = E.regler;
  letzt = E; const offen = $('erg').querySelector('.weg-info')?.open, plan = $('erg').querySelector('.plan')?.open;
  const tabelle = t => `<div class="scroll"><table class="${t.text ? 'text' : ''}"><thead><tr>${t.k.map(a => `<th scope="col">${esc(a)}</th>`).join('')}</tr></thead><tbody>${t.z.map(r => `<tr>${r.map(a => a.t ? `<td class="hier">${esc(a.t)}</td>` : `<td>${esc(a)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  $('erg').innerHTML = `<div class="haupt"><p>${esc(E.kopf)}</p><b>${esc(E.wert)}</b><p class="satz">${esc(E.satz)}</p></div>`
    + (E.bal ? `<div class="feld"><h3>${esc(E.bal.t)}</h3>${E.bal.z.map(b => `<div class="bal"><span>${esc(b[0])}</span><div class="bahn"><i style="width:${b[1] * 100}%"></i><u style="left:${E.bal.m * 100}%"></u></div><span>${esc(b[2])}</span></div>`).join('')}<p style="margin:12px 0 0;font-size:14px;color:var(--leise)">${esc(E.bal.mt)}</p></div>` : '')
    + `<div class="kacheln">${E.kach.map(a => `<div>${esc(a[0])}<b>${esc(a[1])}</b>${esc(a[2] || '')}</div>`).join('')}</div>`
    + (E.bild ? `<div class="feld"><h3>${esc(E.bild.t)}</h3>${E.bild.s.length > 1 ? `<div class="leg">${E.bild.s.map((a, i) => `<span><i style="background:${FARBE[i]}"></i>${esc(a[0])}</span>`).join('')}</div>` : ''}<div class="bild"><svg id="fin-svg" role="img" aria-label="${esc(E.bild.t)}"></svg><div class="tip" id="fin-tip" hidden></div></div></div>` : '')
    + (E.tab || []).map(t => t.zu ? `<details class="feld plan"${plan ? ' open' : ''}><summary>${esc(t.t)}</summary>${tabelle(t)}</details>` : `<div class="feld"><h3>${esc(t.t)}</h3>${tabelle(t)}</div>`).join('')
    + `<details class="feld weg-info"${offen ? ' open' : ''}><summary>So wird gerechnet</summary><ul>${akt.e.map(a => `<li>${a}</li>`).join('')}</ul></details>`;
  zeichne();
}
function zeichne() {
  const g = $('svg'); if (!g || !letzt?.bild) return; const B = letzt.bild, W = g.clientWidth, H = 270; if (!W) return;
  const fx = B.fx || (a => nf(a, a % 1 ? 1 : 0)), fy = B.fy || eur, al = B.s.flatMap(a => a[1]), x0 = Math.min(...al.map(a => a[0])), x1_ = Math.max(...al.map(a => a[0]));
  let lo = Math.min(0, ...al.map(a => a[1])), hi = Math.max(0, ...al.map(a => a[1])); if (hi === lo) hi = 1;
  const roh = (hi - lo) / 4, p = 10 ** Math.floor(Math.log10(roh)), st = [1, 2, 2.5, 5, 10].map(a => a * p).find(a => a >= roh * 0.999); lo = Math.floor(lo / st) * st; hi = Math.ceil(hi / st - 1e-9) * st;
  const kurz = a => B.fy ? B.fy(a) : Math.abs(a) >= 1e6 ? nf(a / 1e6, 1) + ' Mio.' : nf(a, st < 1 ? 2 : 0), L = 72, R = W - 14, T = 12, U = H - 42, X = a => L + (a - x0) / (x1_ - x0 || 1) * (R - L), Y = a => U - (a - lo) / (hi - lo) * (U - T);
  let o = ''; for (let a = lo; a <= hi + st / 2; a += st) o += `<line x1="${L}" x2="${R}" y1="${Y(a)}" y2="${Y(a)}" stroke="${Math.abs(a) < st / 1e6 ? '#93a7b6' : '#e3eaef'}"/><text x="${L - 8}" y="${Y(a) + 4}" text-anchor="end">${esc(kurz(a))}</text>`;
  const n = Math.min(B.fx ? (W < 430 ? 2 : 4) : 5, Math.max(1, Math.round(x1_ - x0))), sch = Math.max(x1_ - x0 > n ? Math.ceil((x1_ - x0) / n) : (x1_ - x0) / n, 1e-9);
  for (let a = x0; a <= x1_ + 1e-6; a += sch) o += `<text x="${X(a)}" y="${U + 18}" text-anchor="${a === x0 ? 'start' : X(a) > R - 20 ? 'end' : 'middle'}">${esc(fx(a))}</text>`;
  o += `<text x="${(L + R) / 2}" y="${H - 4}" text-anchor="middle">${esc(B.x)}</text>`;
  B.s.forEach((a, i) => { o += `<polyline fill="none" stroke="${FARBE[i]}" stroke-width="2.5" stroke-linejoin="round" points="${a[1].map(q => X(q[0]).toFixed(1) + ',' + Y(q[1]).toFixed(1)).join(' ')}"/>`; });
  g.innerHTML = o + `<line id="fin-kreuz" y1="${T}" y2="${U}" stroke="#52657a" visibility="hidden"/>`;
  const tip = $('tip'), kr = $('kreuz');
  g.onpointermove = e => { const mx = e.clientX - g.getBoundingClientRect().left, P = B.s[0][1], i = P.reduce((b, q, j) => Math.abs(X(q[0]) - mx) < Math.abs(X(P[b][0]) - mx) ? j : b, 0), px = X(P[i][0]); kr.setAttribute('x1', px); kr.setAttribute('x2', px); kr.setAttribute('visibility', 'visible'); tip.innerHTML = `${esc(B.x)} ${esc(fx(P[i][0]))}` + B.s.map(a => `<br>${esc(a[0])}: ${esc(fy(a[1][i][1]))}`).join(''); tip.hidden = false; tip.style.left = Math.max(0, Math.min(W - tip.offsetWidth, px < W / 2 ? px + 10 : px - tip.offsetWidth - 10)) + 'px'; };
  g.onpointerleave = () => { tip.hidden = true; kr.setAttribute('visibility', 'hidden'); };
}
function navi(q = '') {
  const t = q.trim().toLowerCase(), ok = r => !t || (r.n + ' ' + r.w + ' ' + r.i).toLowerCase().includes(t); let gr = '', o = '', sl = '', tr = 0;
  for (const r of RECHNER) { if (Array.isArray(r)) { gr = r[0]; sl += (sl ? '</optgroup>' : '') + `<optgroup label="${esc(gr)}">`; o += `<h2 data-g>${esc(gr)}</h2>`; continue; } sl += `<option value="${r.id}"${r === akt ? ' selected' : ''}>${esc(r.n)}</option>`; if (ok(r)) { tr++; o += `<a href="#${r.id}"${r === akt ? ' aria-current="page"' : ''}>${esc(r.n)}</a>`; } }
  $('nav').innerHTML = (tr ? o : '<p style="padding:0 10px">Kein Rechner gefunden.</p>') + '<p class="sfa">Ansparen und Auszahlen mit Szenarien: <a data-anspar href="https://markuswetzel01.github.io/Aktien-Radar/#rechner">Kapitalanlagenrechner</a></p>';
  $('nav').querySelectorAll('[data-g]').forEach(a => { if (a.nextElementSibling?.tagName !== 'A') a.remove(); });
  $('wahl-liste').innerHTML = sl + '</optgroup>'; return LISTE.filter(ok);
}
function intro() { const n = werte(akt)._name; $('intro').textContent = n ? `Vier Verfahren schätzen den Wert je Aktie. Firmenzahlen für ${n} von Yahoo aus dem letzten Lauf, bitte prüfen. Die Annahmen legst du selbst fest.` : akt.i; }
const gehe = id => { if (EIN) oeffne(id); else if (location.hash === '#' + id) oeffne(id); else location.hash = id; };
function oeffne(id) { akt = LISTE.find(r => r.id === id) || LISTE[0]; $('titel').textContent = akt.n; intro(); $('erg').innerHTML = ''; navi($('suche').value); formular(); rechne(); }

$('form').addEventListener('submit', e => e.preventDefault());
$('form').addEventListener('input', e => { if (e.target.id === 'fin-radar' || e.target.id === 'fin-pos') return; const t = e.target, v = werte(akt), zl = a => isFinite(zahl(a)) ? zahl(a) : a.trim();
  if (t.dataset.l) v[t.dataset.l][t.dataset.i][t.dataset.c] = t.dataset.t || t.type === 'date' ? t.value : zl(t.value);
  else if (t.id.startsWith('f-')) { const f = akt.f.find(a => 'f-' + a.id === t.id); v[f.id] = f.a === 'h' ? t.checked : f.a === 'r' ? +t.value : f.a === 'z' ? zl(t.value) : t.value; if (f.a === 'r') t.nextElementSibling.textContent = t.value + ' ' + f.e; }
  merken(); rechne(); });
$('form').addEventListener('change', e => { const t = e.target;
  if (t.id === 'fin-pos') { const p = POS().find(a => a.t === t.value), v = werte(akt); delete v._pos; if (p) Object.assign(v, { _pos: p.t, stk: p.anz, kk: +p.kauf.toFixed(4), vk: +p.k.toFixed(4), tf: p.fonds ? '30' : '0' }); merken(); formular(); rechne(); return; }
  if (t.id === 'fin-radar') { const q = t.value.trim(), k = Object.keys(AKTIEN).find(a => q === `${AKTIEN[a][0]} (${a})` || q.toUpperCase() === a); if (k) { uebernimm(k); intro(); formular(); rechne(); } return; } if (t.inputMode === 'decimal' && isFinite(zahl(t.value))) t.value = zeig(zahl(t.value)); });
$('form').addEventListener('click', async e => { const b = e.target.closest('button'); if (!b) return; const v = werte(akt);
  if (b.dataset.neu) { const f = akt.f.find(a => a.id === b.dataset.neu); v[f.id].push(Object.fromEntries(f.s.map(c => [c[0], c[2] ? '' : 0]))); }
  else if (b.dataset.weg) v[b.dataset.weg].splice(+b.dataset.i, 1);
  else if (b.id === 'fin-zurueck') { Z[akt.id] = vorgabe(akt); intro(); }
  else { if (!letzt) return; const t = [akt.n, `${letzt.kopf}: ${letzt.wert}`, letzt.satz, ...letzt.kach.map(a => `${a[0]}: ${a[1]}${a[2] ? ' (' + a[2] + ')' : ''}`)].join('\n'); try { await navigator.clipboard.writeText(t); b.textContent = 'Kopiert'; } catch (x) { b.textContent = 'Kopieren nicht möglich'; } setTimeout(() => b.textContent = 'Ergebnis kopieren', 1800); return; }
  merken(); formular(); rechne(); });
$('wahl-liste').onchange = e => gehe(e.target.value);
$('suche').oninput = e => { const l = navi(e.target.value); if (e.target.value.trim() && l.length && !l.includes(akt) && getComputedStyle($('nav')).display === 'none') oeffne(l[0].id); };
$('suche').onkeydown = e => { if (e.key === 'Enter') { const l = navi(e.target.value); if (l.length) { e.target.value = ''; gehe(l[0].id); } } };
$('nav').parentNode.parentNode.addEventListener('click', e => { const a = e.target.closest('a'); if (!a || !EIN) return;
  if (a.dataset.anspar !== undefined) { e.preventDefault(); radarTab('rechner'); } else if (a.getAttribute('href')[0] === '#') { e.preventDefault(); oeffne(a.getAttribute('href').slice(1)); } });
if (!EIN) addEventListener('hashchange', () => { oeffne(location.hash.slice(1)); scrollTo(0, 0); });
// Aktie aus dem Radar: [Name, Kurs €, Aktien Mio., Gewinn, Dividende, Buchwert je Aktie, Umsatz, op. Ergebnis, Cashflow, Nettoschulden in Mio. €]
const uebernimm = t => { const a = AKTIEN[t]; if (!a) return; const v = Z['aktie-bewerten'] = { ...werte(LISTE[0]) }; ['kurs', 'stk', 'eps', 'div', 'bw', 'ums', 'ebit', 'fcf', 'schuld'].forEach((k, i) => v[k] = a[i + 1] ?? (k === 'div' ? 0 : '')); v.wg = ''; v._name = `${a[0]} (${t})`; merken(); };
window.finAktieBewerten = t => { uebernimm(t); radarTab('finanzrechner'); oeffne('aktie-bewerten'); };
new ResizeObserver(() => zeichne()).observe($('erg'));
const start = d => { try { laden(JSON.parse(localStorage.getItem(KEY))); } catch (e) {} laden(d?.Z); oeffne(EIN ? '' : location.hash.slice(1)); };
window.claude?.hot?.snapshot?.(() => ({ Z }));
window.claude?.hot?.ready ? window.claude.hot.ready(start) : start(window.claude?.hot?.data);
}
