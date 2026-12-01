import { $ } from './dom.js';
import { F1, F2, cls, esc, fmt, info, ok } from './util.js';

/* ============================================================
   Değerleme özeti (hisse sayfası → Temel ve değerleme): değerleme skoru ve bileşenleri, kendi geçmişine göre bant,
   dolar bazlı büyüme, finansallarda gerekçeli PD/DD, kalite. Hesaplar scripts/valuation.py'de.
   ============================================================ */
const NAMES = { pe: 'F/K', pb: 'PD/DD', evEbitda: 'FD/FAVÖK' };
const tone = x => !ok(x) ? '' : x >= 70 ? 'hi' : x >= 40 ? 'mid' : 'lo';
const verdict = x => !ok(x) ? '' : x >= 70 ? 'göreli ucuz' : x >= 40 ? 'makul' : 'göreli pahalı';
const sc = x => ok(x) ? `<span class="score ${tone(x)}">${x}</span>` : '<span class="muted">—</span>';
const num = x => ok(x) ? (Math.abs(x) >= 100 ? F1 : F2).format(x) : '—';
const yrs = from => { const d = (Date.now() - new Date(from)) / 31557600000; return d >= 2.5 ? '3 yılın' : d >= 1.5 ? '2 yılın' : 'son yılın'; };

function bandRow(k, b) {
  const span = b.max - b.min || 1, x = v => Math.max(0, Math.min(100, (v - b.min) / span * 100));
  return `<div class="vband"><div class="vbhead"><b>${NAMES[k]} ${num(b.now)}</b><span class="muted">son ${yrs(b.from)} %${Math.round(b.p * 100)}'inde · medyan ${num(b.med)}</span></div>
    <div class="band"><div class="bar"><span class="med" style="left:${x(b.med)}%"></span><span class="dot" style="left:${x(b.now)}%"></span></div>
      <div class="ends"><span>${num(b.min)}</span><span>${num(b.max)}</span></div></div></div>`;
}

export function valPanelHtml(s, med = {}) {
  const fin = s.finGroup && s.finGroup !== 'XI_29';
  const secTxt = ['pe', 'pb', 'evEbitda'].filter(k => ok(s[k])).map(k => `${NAMES[k]} ${num(s[k])} <span class="muted">(sektör ${num(med[k])})</span>`).join(' · ');
  const histTxt = ['pe', 'pb', 'evEbitda'].filter(k => ok(s[k + 'P'])).map(k => `${NAMES[k]} geçmişinin %${Math.round(s[k + 'P'] * 100)}'inde`).join(' · ');
  const cfTxt = ok(s.dcfImpliedG) ? `Bugünkü fiyat, serbest nakit akışının ilk yıllarda yılda <b>${fmt.pct(s.dcfImpliedG)}</b> (dolar bazında) büyümesini varsayıyor (ters DCF)`
    : ok(s.pbFairRatio) ? `PD/DD ${num(s.pb)}; özkaynak kârlılığına (${fmt.pctPlain(s.roe)}) göre olması gereken <b>${num(s.pbFair)}</b> → oran ${num(s.pbFairRatio)} <span class="muted">(${s.pbFairN} finansal şirketle karşılaştırma)</span>`
    : fin ? 'Finansal şirket: gerekçeli PD/DD için yeterli karşılaştırma yok' : 'Ters DCF hesaplanamadı (nakit akışı negatif ya da şirket türü uygun değil)';
  const grow = (u, tl) => `${ok(u) ? `<b class="${cls(u)}">${fmt.pct(u)}</b>` : '—'} <span class="muted">(TL ${ok(tl) ? fmt.pct(tl) : '—'})</span>`;
  return `<h2>Değerleme özeti</h2>
    <div class="vhead">${s.valScore != null ? `<span class="score big ${tone(s.valScore)}">${s.valScore}</span><div><b>${verdict(s.valScore)}</b><small class="muted">Değerleme skoru (0–100, yüksek = ucuz) · göreli bir ölçü, al-sat önerisi değildir</small></div>`
      : '<span class="muted">Değerleme skoru için yeterli veri yok (en az iki bileşen gerekir).</span>'}</div>
    <dl class="kv vkv">
      <dt>Sektörüne göre</dt><dd>${sc(s.valSec)}</dd><dd class="note">${secTxt || '—'}</dd>
      <dt>Kendi geçmişine göre</dt><dd>${sc(s.valHist)}</dd><dd class="note">${histTxt || 'Yeterli geçmiş yok'}</dd>
      <dt>${fin ? 'Kârlılığına göre' : 'Nakit akışına göre'}</dt><dd>${sc(s.valCf)}</dd><dd class="note">${cfTxt}</dd>
      ${fin ? '' : `<dt>Satış büyümesi ($)</dt><dd></dd><dd class="note">${grow(s.revGrowthUsd, s.revGrowth)}</dd>`}
      <dt>Kâr büyümesi ($)</dt><dd></dd><dd class="note">${grow(s.epsGrowthUsd, s.epsGrowth)}</dd>
      <dt>Kalite (F-skoru)</dt><dd>${ok(s.fScore) ? `<span class="score ${s.fScore >= 7 ? 'hi' : s.fScore >= 4 ? 'mid' : 'lo'}">${s.fScore}/9</span>` : '—'}</dd><dd class="note">${ok(s.fScore) ? 'skora dahil değil; düşük kalitede ucuzluk bir uyarı olabilir' : fin ? 'bankalarda ve finansal şirketlerde hesaplanmaz' : 'mali tablo verisi yetersiz'}</dd>
    </dl>
    <div id="vBands"></div>
    ${info(`<b>Sektörüne göre</b>: F/K, PD/DD ve FD/FAVÖK'ün aynı sektördeki (en az 5 hisse) yeri; en ucuz ≈ 100. <b>Kendi geçmişine göre</b>: aynı oranların, her gün o gün bilinebilecek son mali tabloyla (yayın gecikmesi beklenerek) hesaplanmış son 2–3 yıllık geçmişindeki yeri; geçmişinin en ucuz dilimindeyse ≈ 100. <b>Nakit akışına göre</b>: ters DCF'nin ima ettiği büyüme ≤ −%2 ise 100, ≥ %10 ise 0. Bankalar ve diğer finansal şirketlerde bunun yerine <b>gerekçeli PD/DD</b>: aynı gruptaki şirketlerin PD/DD ile özkaynak kârlılığı ilişkisinden şirketin kârlılığına karşılık gelen PD/DD; oran 0,6 ve altı 100, 1,4 ve üstü 0. Skor, en az iki bileşenin ortalamasıdır.
      <b>Dolar bazlı büyüme</b>: son dört çeyrek / önceki dört çeyrek, her çeyrek kendi dönem sonu kuruyla dolara çevrilerek; TL tutarlar enflasyon muhasebesi (TMS 29) ve fiyat artışlarından etkilendiği için dolar bazlı büyüme kur ve enflasyon etkisini büyük ölçüde arındırır. Enflasyon muhasebesi nedeniyle tüm tutarlar yaklaşıktır; özkaynak ve geçmiş oranlar 2023 geçişinden etkilenebilir.`, 'Nasıl hesaplanır?')}`;
}

export function renderValBands(j) {
  const el = $('#vBands');
  const v = j?.val;
  if (!el || !v || !Object.keys(v).length) return;
  el.innerHTML = `<h3 class="vh3">Kendi geçmişine göre</h3>${['pe', 'pb', 'evEbitda'].filter(k => v[k]).map(k => bandRow(k, v[k])).join('')}
    <p class="muted" style="font-size:12px;margin:4px 0 0">Çizgi geçmişteki en düşük–en yüksek aralığı, nokta bugün, ince işaret medyan.</p>`;
}
