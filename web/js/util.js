/* ============================================================
   Biçimlendirme
   ============================================================ */
export const nf = (min, max) => new Intl.NumberFormat('tr-TR', { minimumFractionDigits: min, maximumFractionDigits: max });
export const F0 = nf(0, 0), F1 = nf(1, 1), F2 = nf(2, 2), F4 = nf(2, 4);
export const ok = x => x != null && Number.isFinite(x);
// Türkçe yüzde: işaret önce, % sayıdan önce (+%15,7 · −%3,2 · %40). x oran (0,157 = %15,7).
export const pctF = (x, F = F1, sign = true) => !ok(x) ? '—' : (sign && x > 0 ? '+' : x < 0 ? '−' : '') + '%' + F.format(Math.abs(x) * 100);
export const fmt = {
  price: x => !ok(x) ? '—' : Math.abs(x) < 1 ? F4.format(x) : F2.format(x),
  pct: x => pctF(x),
  pctPlain: x => pctF(x, F1, false),
  num: x => !ok(x) ? '—' : F1.format(x),
  num2: x => !ok(x) ? '—' : F2.format(x),
  x: x => !ok(x) ? '—' : F2.format(x) + 'x',
  big: x => !ok(x) ? '—' : Math.abs(x) >= 1e9 ? F1.format(x / 1e9) + ' mlr' : Math.abs(x) >= 1e6 ? F1.format(x / 1e6) + ' mn' : F0.format(x),
  vol: x => !ok(x) ? '—' : Math.abs(x) >= 1e9 ? F2.format(x / 1e9) + ' Mr' : Math.abs(x) >= 1e6 ? F1.format(x / 1e6) + ' Mn' : Math.abs(x) >= 1e3 ? F1.format(x / 1e3) + ' B' : F0.format(x),
  date: s => s ? s.split('-').reverse().join('.') : '—',
};
export const cls = x => !ok(x) || x === 0 ? '' : x > 0 ? 'up' : 'down';
export const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
export const TREND = { up: ['Yükseliş', 'up'], down: ['Düşüş', 'down'], flat: ['Yatay', ''] };
// Uzun açıklamalar: varsayılan kapalı, "ⓘ Nasıl hesaplanır?" satırına dokununca açılır
export const info = (html, label = 'Nasıl hesaplanır?') => `<details class="info"><summary>ⓘ ${label}</summary><div>${html}</div></details>`;

/* ============================================================
   Arama
   ============================================================ */
// Türkçe harfleri sadeleştir: "türk hava" → "TURK HAVA" (İ/ı, Ş, Ğ, Ü, Ö, Ç)
export const norm = s => String(s ?? '').toLocaleUpperCase('tr-TR').normalize('NFD').replace(/[̀-ͯ]/g, '');

// Önce kodu sorguyla başlayanlar, sonra adı kelime başında eşleşenler, sonra adın herhangi bir yerinde geçenler
export function suggest(stocks, q, max = 8) {
  const n = norm(q).trim();
  if (!n) return [];
  const rank = s => {
    const t = s.t, nm = norm(s.name);
    if (t === n) return 0;
    if (t.startsWith(n)) return 1;
    if (nm.startsWith(n) || nm.includes(' ' + n)) return 2;
    if (nm.includes(n)) return 3;
    return 9;
  };
  return stocks.map(s => [rank(s), s]).filter(([r]) => r < 9)
    .sort((a, b) => a[0] - b[0] || a[1].t.localeCompare(b[1].t)).slice(0, max).map(([, s]) => s);
}
// Terim eşleştirme anahtarı: küçük harf, tek boşluk, sıralama okları ve iki nokta atılır
export const termKey = s => String(s ?? '').toLocaleLowerCase('tr-TR').replace(/[↑↓▲▼:]/g, '').replace(/\s+/g, ' ').trim();

/* ============================================================
   Yükleniyor iskeletleri: içerik gelene kadar sayfanın kabaca şekli (yazı yerine gri çubuklar)
   ============================================================ */
const bars = n => Array.from({ length: n }, (_, i) => `<i style="width:${[92, 78, 85, 64, 88, 70][i % 6]}%"></i>`).join('');
export const skel = (n = 3) => `<div class="skel" role="status" aria-label="Yükleniyor">${bars(n)}</div>`;
export const skelBlock = (h = 220) => `<div class="skel" role="status" aria-label="Yükleniyor"><b style="height:${h}px"></b></div>`;
export const skelCards = (n = 3) => `<div class="skel skelcards" role="status" aria-label="Yükleniyor">${Array.from({ length: n }, () => `<span>${bars(3)}</span>`).join('')}</div>`;
export const skelPage = () => `<div class="skel skelpage" role="status" aria-label="Yükleniyor"><i style="width:40%;height:26px"></i><i style="width:65%"></i>
  <div class="skelcards">${Array.from({ length: 3 }, () => `<span>${bars(3)}</span>`).join('')}</div><b style="height:260px"></b>${bars(4)}</div>`;

/* ============================================================
   Ortak yardımcılar: tarih, istatistik, ₺ ve R biçimleri
   ============================================================ */
export const MONTHS = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'];
export const DAYS = ['Pazar', 'Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi'];
// Bir önceki iş günü (hafta sonu atlanır): hak kullanımdan önceki gün = temettü hakkı olan son gün
export const prevBday = d => { const x = new Date(d + 'T12:00:00Z'); do x.setUTCDate(x.getUTCDate() - 1); while ([0, 6].includes(x.getUTCDay())); return x.toISOString().slice(0, 10); };
export function median(a) {
  const v = a.filter(ok).sort((x, y) => x - y);
  if (!v.length) return null;
  const m = v.length >> 1;
  return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2;
}
// İşaretli tutar (+1.250 ₺ / −830 ₺), kuruşsuz fiyat (125 ₺, 12,50 ₺), R (+1,25R)
export const sgnTl = x => !ok(x) ? '—' : `${x > 0 ? '+' : x < 0 ? '−' : ''}${fmt.big(Math.abs(x))} ₺`;
export const tlK = x => ok(x) ? fmt.price(x).replace(/,00$/, '') + ' ₺' : '—';
export const rFmt = x => !ok(x) ? '—' : (x > 0 ? '+' : '') + F2.format(x) + 'R';
