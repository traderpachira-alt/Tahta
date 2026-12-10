import { DIV_Y, MEDIANS } from './data.js';
import { isAsset, pfCalc } from './pfcore.js';
import { state } from './store.js';
import { F1, esc, fmt, ok, pctF } from './util.js';

/* ============================================================
   Hisse karnesi: bir hissenin durumu tek bakışta, düz dille (sayı yerine etiket, terim yok).
   Sade profilde hisse sayfasının kendisi, Yatırımcı profilinde ayrıntılı sayfanın üstünde özet.
   Bütün etiketler mevcut alanlardan türetilir (trend, oynaklık, değerleme skoru, F-skoru, temettü, açık sinyal).
   ============================================================ */
export const tl = x => ok(x) ? `${fmt.price(x)} ₺` : '—';
export const pctS = x => pctF(x);
export const pctP = x => ok(x) ? `%${F1.format(x * 100)}` : '—';
// Rakamdan sonra iyelik eki: 9 kontrolün 3'ü, 5 yılın 2'sinde
const POSS = ['ı', 'i', 'si', 'ü', 'ü', 'i', 'sı', 'si', 'i', 'u'];
const POSS10 = ['', 'u', 'si', 'u', 'ı', 'si', 'ı', 'i', 'i', 'ı']; // on, yirmi, otuz, kırk, elli, altmış, yetmiş, seksen, doksan
// Sayıdan sonra iyelik eki (%36'sı, %10'u, %100'ü)
export const sfx = n => { n = Math.abs(Math.round(n)); return n === 0 ? 'ı' : n % 10 ? POSS[n % 10] : n % 100 ? POSS10[(n / 10) % 10] : n % 1000 ? 'ü' : 'i'; };
const LOC = ['ında', 'inde', 'sinde', 'ünde', 'ünde', 'inde', 'sında', 'sinde', 'inde', 'unda'];
const MONTHS = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'];
export const dayMonth = iso => { const [y, m, d] = iso.slice(0, 10).split('-'); return `${+d} ${MONTHS[+m - 1]}${+y !== new Date().getFullYear() ? ' ' + y : ''}`; };

/* Satırlar: [ad, etiket, ton (pos | neu | neg | off), cümle, ayrıntı sekmesi] */
export function karneRows(s) {
  const rows = [];
  // 1. Fiyat eğilimi
  {
    const t = s.trend === 'up' ? ['Yükselişte', 'pos'] : s.trend === 'down' ? ['Düşüşte', 'neg'] : s.trend === 'flat' ? ['Yatay', 'neu'] : ['—', 'off'];
    const where = ok(s.distHi52) && s.distHi52 >= -0.03 ? 'Son bir yılın en yüksek fiyatına çok yakın.'
      : ok(s.distLo52) && s.distLo52 <= 0.05 ? 'Son bir yılın en düşük fiyatına yakın.'
      : ok(s.distHi52) ? `Son bir yılın en yüksek fiyatının ${pctP(-s.distHi52)} altında.` : '';
    rows.push(['Fiyat eğilimi', ...t, `Son 3 ayda ${pctS(s.chg3m)}, son 1 yılda ${pctS(s.chg1y)}. ${where}`, 'genel']);
  }
  // 2. Fiyat dalgalanması (yıllık oynaklık; günlük tipik hareket ATR yüzdesiyle)
  if (ok(s.volat)) {
    const t = s.volat < 0.35 ? ['Sakin', 'pos'] : s.volat < 0.55 ? ['Orta', 'neu'] : ['Hareketli', 'neg'];
    const day = ok(s.atrPct) ? `Tipik bir günde fiyat yaklaşık ${pctP(s.atrPct)} aralığında oynuyor.` : '';
    rows.push(['Fiyat dalgalanması', ...t, `${day} ${t[0] === 'Hareketli' ? 'Kısa sürede sert yükselip düşebilir.' : t[0] === 'Sakin' ? 'Fiyat görece istikrarlı.' : ''}`.trim(), 'genel']);
  }
  // 3. Değerleme (yüksek skor = göreli ucuz)
  {
    const v = s.valScore, med = MEDIANS[s.sector || '—'] || {};
    const t = !ok(v) ? ['Veri yetersiz', 'off'] : v >= 70 ? ['Göreli ucuz', 'pos'] : v >= 40 ? ['Makul', 'neu'] : ['Göreli pahalı', 'neg'];
    const pe = ok(s.pe) && s.pe > 0 ? `Fiyat/kazanç oranı ${F1.format(s.pe)}${ok(med.pe) ? ` (sektörde ortalama ${F1.format(med.pe)})` : ''}: hisse fiyatı, şirketin hisse başına yıllık kârının ${F1.format(s.pe)} katı.` : ok(s.pe) ? 'Şirket son 12 ayda zarar etti; fiyat/kazanç oranı hesaplanamıyor.' : '';
    const txt = !ok(v) ? 'Karşılaştırma için yeterli mali veri yok.'
      : `Sektörüne ve kendi geçmişine göre ${v >= 70 ? 'ucuz tarafta' : v >= 40 ? 'ortalama düzeyde' : 'pahalı tarafta'} fiyatlanıyor. ${pe}`;
    rows.push(['Değerleme', ...t, `${txt}${ok(v) ? ' <small class="muted">Ucuz olması fiyatın yükseleceği anlamına gelmez.</small>' : ''}`, 'temel']);
  }
  // 4. Mali sağlık (Piotroski F-skoru; bankalarda yok)
  {
    const f = s.fScore, fin = s.finGroup && s.finGroup !== 'XI_29';
    const t = !ok(f) ? ['—', 'off'] : f >= 7 ? ['Sağlam', 'pos'] : f >= 4 ? ['Orta', 'neu'] : ['Zayıf', 'neg'];
    const margin = ok(s.netMargin) ? ` Son 12 ayda her 100 ₺'lik satıştan ${F1.format(s.netMargin * 100)} ₺ net ${s.netMargin >= 0 ? 'kâr' : 'zarar'}.` : '';
    const txt = ok(f) ? `Kârlılık, borçluluk ve verimlilikle ilgili 9 kontrolün ${f}'${sfx(f)} olumlu.${margin}`
      : fin ? 'Banka ve finans şirketlerinde bu ölçü hesaplanmıyor.' : 'Mali tablo verisi yetersiz.';
    rows.push(['Mali sağlık', ...t, txt, 'temel']);
  }
  // 5. Temettü
  {
    const n = s.divYears5 ?? 0, up = (s.divUpcoming || [])[0];
    const t = n >= 4 ? ['Düzenli öder', 'pos'] : n >= 1 ? ['Ara sıra öder', 'neu'] : ['Ödemiyor', 'off'];
    let txt = n ? `Son 5 yılın ${n}'${LOC[n]} temettü ödedi.` : 'Son 5 yılda temettü ödemedi.';
    if (up && ok(up.net)) txt = `Açıklanan temettü: ${up.date ? dayMonth(up.date) + ' tarihinde ' : ''}hisse başına ${tl(up.net)} net (bugünkü fiyata göre ${pctP(up.net / s.last)}). ${txt}`;
    else if (s.divCur) txt = `${DIV_Y} yılında hisse başına ${tl(s.divCur)} ödedi (bugünkü fiyata göre ${pctP(s.divYield)}). ${txt}`;
    else if (s.divPrev) txt = `${DIV_Y - 1} yılında hisse başına ${tl(s.divPrev)} ödedi (bugünkü fiyata göre ${pctP(s.divYieldPrev)}). ${txt}`;
    rows.push(['Temettü', ...t, txt, 'temettu']);
  }
  // 6. Sinyal (strateji kurallarıyla oluşan alım sinyali)
  {
    const g = [...(s.sig || [])].sort((a, b) => b.d.localeCompare(a.d))[0];
    const txt = g ? `${dayMonth(g.d)}${g.d.includes(' ') ? ' ' + g.d.slice(11) : ''} tarihinde ${tl(g.e)} fiyattan alım sinyali oluştu${g.info?.ns ? '' : `; zarar kes seviyesi ${tl(g.s)} (girişin ${pctP(1 - g.s / g.e)} altı)`}. Şu an ${tl(s.last)}.`
      : 'Stratejilerimizin hiçbirinde şu an açık alım sinyali yok.';
    rows.push(['Alım sinyali', g ? (s.sig.length > 1 ? `${s.sig.length} sinyal var` : 'Var') : 'Yok', g ? 'pos' : 'off', txt, 'genel']);
  }
  return rows;
}

/* compact: Yatırımcı profilinde ayrıntılı sayfanın üstünde (Detay düğmesi o sekmeyi açar) */
// Hisse portföydeyse: adet, maliyet ve kâr/zarar (birden çok kategorideki aynı hisse toplanır)
export function posRow(s) {
  const cs = state.portfolio.filter(p => p.sym === s.t && !isAsset(p)).map(p => pfCalc(p)).filter(c => c.qty > 0);
  if (!cs.length || !ok(s.last)) return null;
  const qty = cs.reduce((a, c) => a + c.qty, 0), cost = cs.reduce((a, c) => a + c.cost, 0), value = qty * s.last, pl = value - cost;
  const sgn = pl > 0 ? '+' : pl < 0 ? '−' : '';
  return ['Sizin pozisyonunuz', pl > 0 ? 'Kârda' : pl < 0 ? 'Zararda' : 'Başa baş', pl > 0 ? 'pos' : pl < 0 ? 'neg' : 'neu',
    `${fmt.num(qty).replace(/,0$/, '')} hisse, ortalama maliyet ${tl(cost / qty)}. Bugünkü değeri ${fmt.big(value)} ₺: <b>${sgn}${fmt.big(Math.abs(pl))} ₺ (${pctS(cost ? pl / cost : null)})</b>.`];
}
export function karneHtml(s, compact = false) {
  const rows = karneRows(s), pos = posRow(s);
  return `<section class="panel karne${compact ? ' compact' : ''}"><h2>Hisse karnesi <span class="muted" style="font-weight:400;text-transform:none;letter-spacing:0">· tek bakışta</span></h2>
    ${pos ? `<div class="krow ${pos[2]} kpos"><div class="khead"><span class="kname">${pos[0]}</span><span class="klabel">${pos[1]}</span></div>
      <p>${pos[3]}</p><a class="linkbtn kgo" href="#/portfoy">Portföy →</a></div>` : ''}
    ${rows.map(([n, l, tone, txt, tab]) => `<div class="krow ${tone}"><div class="khead"><span class="kname">${n}</span><span class="klabel">${esc(l)}</span></div>
      <p>${txt}</p>${compact ? `<button type="button" class="linkbtn kgo" data-dtab="${tab}">Ayrıntı ↓</button>` : `<button type="button" class="linkbtn kgo" data-kdetay="${tab}">Detayı gör →</button>`}</div>`).join('')}
  </section>`;
}
