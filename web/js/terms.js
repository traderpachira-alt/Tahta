/* ============================================================
   Terim açıklamaları: sayfadaki terim etiketlerine (F/K, ATR, RSI, K/Z…) dokununca
   Rehber'deki tanım küçük bir pencerede açılır. Etiketler sayfa çizildikten sonra kendiliğinden işaretlenir.
   ============================================================ */
import { view } from './dom.js';
import { TERMS } from './guide.js';
import { hidePop, popFor, showPopHtml } from './tedbir.js';
import { esc, termKey } from './util.js';

// Rehber adıyla birebir tutmayan sayfa etiketleri
const ALIAS = {
  'rsi': 'RSI 14', 'satış büyümesi': 'Satış / kâr büyümesi', 'kâr büyümesi': 'Satış / kâr büyümesi',
  'f-skoru': 'Piotroski F-skoru', 'net marj': 'Net marj / Faaliyet marjı', 'faaliyet marjı': 'Net marj / Faaliyet marjı',
  'borç / ök': 'Borç/ÖK', 'hacim / 20g ort.': 'Hacim/Ort.', 'sma50 / sma200': 'Golden / Death cross',
  'sma20 farkı': 'SMA (basit hareketli ortalama)', 'sma50 farkı': 'SMA (basit hareketli ortalama)', 'sma200 farkı': 'SMA (basit hareketli ortalama)',
  'açık k/z': 'Gerçekleşmemiş K/Z', 'nakit': 'TL bakiyesi (cüzdan)', 'atr %': 'ATR', 'temettü verimi': 'Temettü verimi',
  'medyan': 'Medyan (tipik işlem)', 'trend': 'Trend (↑ / ↓)', 'supertrend': 'Supertrend', 'kesişim': 'Kesişim sayısı',
  'ort. maliyet': 'Ortalama maliyet', 'sağlamlık': 'Sağlamlık etiketi', 'kırpılmış ort. (%5)': 'Kırpılmış ortalama',
  'kademe (giriş günü)': 'Piyasa durumu (sinyaller için)', 'k/z ₺': 'Gerçekleşmemiş K/Z', 'k/z %': 'Gerçekleşmemiş K/Z', 'kâr faktörü': 'Kâr faktörü', 'sonuç r': 'R (risk birimi)', 'ort. r': 'R (risk birimi)',
};
const INDEX = new Map();
const add = (k, t) => { if (k && !INDEX.has(k)) INDEX.set(k, t); };
for (const t of TERMS) {
  add(termKey(t[0]), t);
  const m = t[0].match(/^(.+?)\s*\((.+)\)$/);
  if (m) { add(termKey(m[1]), t); if (!m[2].includes(' ')) add(termKey(m[2]), t); }
}
const byName = new Map(TERMS.map(t => [t[0], t]));
for (const [k, n] of Object.entries(ALIAS)) if (byName.has(n)) INDEX.set(k, byName.get(n));

// Önce etiketin tamamı, sonra parantez dışı ("Beta (ayarlı)" → beta), sonra parantez içi ("Kalite (F-skoru)" → f-skoru)
export function findTerm(label) {
  const k = termKey(label), m = k.match(/^(.+?)\s*\((.+)\)$/);
  return INDEX.get(k) || (m && (INDEX.get(m[1]) || INDEX.get(m[2]))) || null;
}

// İşaretlenecek yerler: tanım listeleri, getiri kutuları, tablo başlıkları (taramadaki sıralanabilir başlıklar hariç)
const SEL = 'dl.kv > dt, .ret > span:first-child, .sigstats > div > span:first-child, table.grid th:not([data-col])';
function mark() {
  for (const el of view.querySelectorAll(SEL)) {
    if (el.dataset.tchk) continue;
    el.dataset.tchk = '1';
    const label = (el.firstChild?.nodeType === 3 ? el.firstChild.textContent : el.textContent) || '';
    const t = findTerm(label);
    if (!t) continue;
    el.dataset.term = TERMS.indexOf(t);
    el.tabIndex = 0;
  }
}
let queued = false;
new MutationObserver(() => { if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; mark(); }); } })
  .observe(view, { childList: true, subtree: true });

function open(el) {
  const t = TERMS[+el.dataset.term];
  if (!t) return;
  if (popFor === el) return hidePop();
  showPopHtml(el, `<b>${esc(t[0])}</b><p class="tdef">${esc(t[1])}</p><p class="src"><a href="#/rehber">Rehber · terim sözlüğü →</a></p>`);
}
document.addEventListener('click', e => {
  const el = e.target.closest?.('[data-term]');
  if (!el || e.target.closest('a, button, input, select')) return;
  e.preventDefault(); e.stopPropagation(); open(el);
}, true);
document.addEventListener('keydown', e => {
  const el = e.target.closest?.('[data-term]');
  if (el && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); open(el); }
});
