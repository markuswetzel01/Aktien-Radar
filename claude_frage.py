# -*- coding: utf-8 -*-
"""„Claude fragen“ in der Navigationsleiste: Frage eintippen, Claude öffnet sich mit der Frage und den Radar-Zahlen dazu.
Es werden nur die Frage und öffentliche Kursdaten übergeben, nie Depotwerte."""

TEIL = r"""
<style>
body #radar-tabs .gruppen button#cf-auf{background:#b5532f;color:#fff;border:0;border-radius:8px;margin:6px 0 6px 8px;padding:7px 14px;font-weight:650}
#cf{display:none;position:absolute;left:0;right:0;top:100%;z-index:30;background:#fff;border-bottom:1px solid #d5dee5;box-shadow:0 12px 32px rgba(12,29,48,.22)}
#cf.an{display:block}#cf form{max-width:1200px;margin:0 auto;padding:14px 20px;box-sizing:border-box}
#cf label{display:block;font-weight:650;margin-bottom:6px}
#cf textarea{width:100%;box-sizing:border-box;min-height:70px;font-size:16px;font-family:inherit;border:1px solid #b8c6d1;border-radius:8px;padding:9px}
#cf .zeile{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:8px}
#cf .zeile button{font-size:15px;padding:9px 16px;border-radius:8px;border:1px solid #a9bac6;background:#fff;cursor:pointer}
#cf .zeile button[type=submit]{background:#b5532f;border-color:#b5532f;color:#fff;font-weight:650}
#cf-info{font-size:13.5px;color:#52657a;flex:1 1 260px}
</style>
<script>
(function () {
  var leiste = document.getElementById('radar-tabs'), gruppen = leiste.querySelector('.gruppen');
  var auf = document.createElement('button'); auf.id = 'cf-auf'; auf.type = 'button'; auf.textContent = 'Claude fragen'; auf.setAttribute('aria-expanded', 'false');
  gruppen.insertBefore(auf, gruppen.querySelector('span'));
  var box = document.createElement('div'); box.id = 'cf';
  box.innerHTML = '<form><label for="cf-text">Was möchtest du wissen?</label>' +
    '<textarea id="cf-text" placeholder="Zum Beispiel: Brookfield Asset Management"></textarea>' +
    '<div class="zeile"><button type="submit">In Claude öffnen</button><button type="button" id="cf-zu">Schließen</button><span id="cf-info"></span></div></form>';
  leiste.appendChild(box);
  var text = box.querySelector('textarea'), info = box.querySelector('#cf-info');
  function zeigen(an) { box.classList.toggle('an', an); auf.setAttribute('aria-expanded', an); if (an) { hinweis(); text.focus(); } }
  function treffer(s) {                             // genannte Werte im Radar finden, höchstens drei
    s = s.trim(); if (s.length < 2) return [];
    var f = radarFinden(s, RADAR_NAMEN); if (f.length && f.length <= 3) return f;
    return Object.keys(RADAR_NAMEN).filter(function (t) {
      var n = RADAR_NAMEN[t]; if (n.length < 3) return false;
      return new RegExp('(^|[^\\p{L}\\p{N}])' + n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '($|[^\\p{L}\\p{N}])', 'u').test(s);
    }).slice(0, 3);
  }
  function hinweis() {
    var f = treffer(text.value);
    info.textContent = !text.value.trim() ? 'Übergeben werden nur deine Frage und Kursdaten, keine Depotwerte.' :
      f.length ? 'Radar-Zahlen gehen mit: ' + f.map(function (t) { return RADAR_NAMEN[t]; }).join(', ') : 'Kein passender Wert im Radar. Claude sucht dann selbst.';
  }
  function zahl(v, n) { return v == null ? '–' : v.toLocaleString('de-DE', { minimumFractionDigits: n, maximumFractionDigits: n }); }
  function frage(s) {
    s = s.trim(); var f = treffer(s), kurz = s.indexOf('?') < 0 && s.split(/\s+/).length <= 5;
    var p = kurz ? 'Ich suche: ' + s + '\n\nWelcher Wert ist gemeint (Name, Kürzel, ISIN)? Bei mehreren Möglichkeiten nenne sie und frag nach. Dann bitte kurz: Geschäft, aktuelle Zahlen, Chancen und Risiken.' : s;
    p += '\n\nDie Frage kommt aus meiner Finanz-App (SFA). ';
    if (f.length) {
      var st = /Stand ([^,]+)/.exec((document.querySelector('#app-kopf p') || {}).textContent || '');
      p += 'Zahlen aus dem Radar' + (st ? ', Stand ' + st[1] : '') + ':\n' + f.map(function (t) {
        var h = (RADAR_HIST[t] || []).slice(-1)[0], i = (window.RADAR_ISIN || {})[t];
        return '- ' + RADAR_NAMEN[t] + ' (' + t + (i ? ', ISIN ' + i : '') + ')' + (h ? ': Kurs ' + zahl(h[2], 2) + ' €, RSL 130 Tage ' + zahl(h[0], 3) + ', Momentum 20 Tage ' + zahl(h[1], 3) + ', Rendite 6 Monate ' + zahl(h[5], 1) + ' %, Schwankung ' + zahl(h[4], 1) + ' % pro Jahr' : '');
      }).join('\n') + '\n';
    } else p += 'Im Radar habe ich dazu keinen passenden Wert gefunden. ';
    return p + 'Bitte prüfe aktuelle Angaben im Web und antworte neutral und kurz, nicht als Kaufempfehlung.';
  }
  window.claudeFrageText = frage;
  window.claudeFrageOeffnen = function (s) { text.value = s || ''; zeigen(true); };
  auf.onclick = function () { zeigen(!box.classList.contains('an')); };
  box.querySelector('#cf-zu').onclick = function () { zeigen(false); auf.focus(); };
  box.addEventListener('keydown', function (e) { if (e.key === 'Escape') { zeigen(false); auf.focus(); } });
  text.oninput = hinweis;
  text.onkeydown = function (e) { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); box.querySelector('form').requestSubmit(); } };
  box.querySelector('form').onsubmit = function (e) {
    e.preventDefault(); if (!text.value.trim()) { text.focus(); return; }
    window.open('https://claude.ai/new?q=' + encodeURIComponent(frage(text.value)), '_blank', 'noopener');
    zeigen(false);
  };
})();
</script>
"""
