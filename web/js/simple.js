import { BY, DATA, loadHist } from './data.js';
import { destroyCharts } from './detail.js';
import { view } from './dom.js';
import { PRESETS, val } from './fields.js';
import { calendarHtml, longDate } from './home.js';
import { dayMonth, karneHtml, pctP, pctS, sfx, tl } from './karne.js';
import { route } from './main.js';
import { assetName, divReceived, divReceivedExt, isAsset, isCash, netInvested, pendingDivs, pfRows, qtyFmt, trNum, unitOf } from './pfcore.js';
import { pfFormHtml, txFormHtml } from './portfolio.js';
import { syncStatusHtml } from './sync.js';
import { MODULES, PROFILES, profile, profileAsked, setModule, setProfile, setTemp } from './profile.js';
import { loadSignals } from './signals.js';
import { persist, state, ui } from './store.js';
import { tedbirIcon } from './tedbir.js';
import { cls, esc, fmt, info, ok } from './util.js';

/* ============================================================
   Sade görünüm: Anasayfa, hisse karnesi, Sinyaller ve Tarama'nın düz dilli hâlleri
   Aynı veriler (summary.json, signals.json, cihazdaki portföy); R yerine ₺ ve %, skor yerine etiket.
   Her sayfada "Detaylı görünüm" düğmesi ayrıntılı sayfayı açar (bu oturum için; kalıcı ayar Ayarlar'da).
   ============================================================ */
const LIQ = 20e6; // günün hareketlerinde en düşük 20 günlük ortalama işlem hacmi
const sgnTl = x => !ok(x) ? '—' : `${x > 0 ? '+' : x < 0 ? '−' : ''}${fmt.big(Math.abs(x))} ₺`;
const tlK = x => ok(x) ? fmt.price(x).replace(/,00$/, '') + ' ₺' : '—';
const DISCLAIMER = 'Geçmiş sonuçlar geleceği garanti etmez · yatırım tavsiyesi değildir.';
// Stratejilerin düz dilde anlatımı (signals.json'daki kısa açıklamalar teknik terim içerir)
const PLAIN = {
  morningstar: 'Sert bir düşüşün ardından satışın durduğu bir gün ve ertesi gün güçlü bir yükseliş',
  risebaby: 'Dipte satıcıların tükendiği bir gün ve hemen ardından gelen yükseliş',
  donchian: 'Yükseliş eğilimindeki hissenin son haftaların en yüksek fiyatını aşması',
  sqzbrk: 'Uzun süre dar bir aralıkta sıkışan hissenin güçlü bir günle yukarı çıkması',
  fvgpb: 'Güçlü bir yükselişten sonraki ilk kısa geri çekilmenin bitip fiyatın yeniden yükselmesi',
  msbrk: 'Düşüşte olan hissenin düşüşü bırakıp kararsız bölgesinin üstüne çıkması',
  divrun: 'Yüksek temettü öncesindeki yükselişi yakalamak: temettüden 10 gün önce al, temettüden önce sat',
  rsrot: 'Her ay BIST 100\'ün son aylarda en istikrarlı yükselen 10 hissesinden oluşan portföy',
};
const TRUST = {
  balanced: ['İstikrarlı', 'pos', 'Kazanç çok sayıda işleme yayılmış'],
  tail: ['Büyük kazançlara dayalı', 'neu', 'İşlemlerin çoğu küçük zararla kapanır; kâr az sayıda büyük işlemden gelir'],
  fragile: ['Birkaç işleme bağlı', 'neg', 'Sonuç birkaç büyük işleme bağlı; temkinli yaklaşın'],
};
const EXIT = { stop: 'zarar kes', trail: 'kâr koruma', tp: 'hedef', chan: 'yükseliş bitti', cum: 'temettü öncesi satış', time: 'süre doldu' };
const prevBday = d => { const x = new Date(d + 'T12:00:00Z'); do x.setUTCDate(x.getUTCDate() - 1); while ([0, 6].includes(x.getUTCDay())); return x.toISOString().slice(0, 10); };
const whenTxt = d => d.startsWith(DATA.lastDate) ? `son kapanışta${d.includes(' ') && d.slice(11) !== '18:00' ? ` (${d.slice(11)})` : ''}` : `${dayMonth(d)}${d.includes(' ') ? ' ' + d.slice(11) : ''}`;
const footHtml = m => `<p class="sp-foot muted">Sade görünüm · <button type="button" class="linkbtn" data-spmode="${m}:detay">Detaylı görünüm</button> · Görünümü <a href="#/aktar">⚙ Ayarlar</a>'dan değiştirebilirsiniz. ${DISCLAIMER}</p>`;

/* ---------- Profil seçimi (ilk açılışta anasayfada, Ayarlar'da) ---------- */
const profCards = cur => `<div class="sp-pgrid">${Object.entries(PROFILES).map(([k, p]) => `<button type="button" class="sp-pcard" data-setprof="${k}" aria-pressed="${k === cur}">
    <b>${p.name}</b><small>${esc(p.who)}</small><small class="muted">${esc(p.what)}</small></button>`).join('')}</div>`;
function askHtml() {
  return `<section class="panel sp-ask"><h2>Tahta'yı nasıl kullanacaksınız?</h2>
    <p>Size uygun ayrıntı düzeyini seçin. Veriler hepsinde aynıdır, yalnızca gösterim değişir; istediğiniz zaman ⚙ Ayarlar'dan değiştirebilirsiniz.</p>
    ${profCards(null)}</section>`;
}
export function profilePanelHtml() {
  const cur = profile(), mods = state.prefs?.mods || {};
  return `<section class="panel sp-profiles" id="profil"><h2>Görünüm</h2>
    <p class="muted" style="font-size:13px;margin:0 0 10px">Tahta'yı nasıl kullandığınıza göre ayrıntı düzeyini seçin. Veriler aynıdır, yalnızca gösterim değişir.</p>
    ${profCards(cur)}
    <details class="info sp-modsd"${Object.keys(mods).length ? ' open' : ''}><summary>Bölüm bazında ayarla</summary><div class="sp-mods">
      ${MODULES.map(([m, l]) => `<label>${l}<select data-modsel="${m}">${[['', `Profile göre (${PROFILES[cur].mods[m] === 'sade' ? 'sade' : 'detaylı'})`], ['sade', 'Sade'], ['detay', 'Detaylı']]
        .map(([v, t]) => `<option value="${v}"${(mods[m] || '') === v ? ' selected' : ''}>${t}</option>`).join('')}</select></label>`).join('')}
    </div></details></section>`;
}
// Siteyi önceden kullananlara bir kez: yeni görünümler
export const profileNoticeHtml = () => state.prefs || state.profNote ? '' : `<p class="note-ok sp-notice" id="spNotice"><b>Yeni:</b> Sade ve Yatırımcı görünümleri. Tahta'yı finans terimleriyle uğraşmadan kullanmak isteyenler için düz dilde anasayfa, hisse karnesi ve sinyaller.
  <a href="#/aktar">Görünümleri gör</a> <button type="button" class="linkbtn" data-profnote="1">Kapat</button></p>`;

/* ---------- Anasayfa ---------- */
/* Piyasa Nabzı (0–100, scripts/breadth.py): puan, bant ve tek cümle; bant eşikleri PULSE_BANDS ile aynı */
const PULSE_TXT = [
  [80, 'Hisselerin büyük çoğunluğu yükseliş eğiliminde; yükseliş geniş tabanlı.', 'pos'],
  [60, 'Hisselerin çoğu yükseliş eğiliminde.', 'pos'],
  [40, 'Yükselen ve düşen hisseler dengede; piyasa yön arıyor.', 'neu'],
  [20, 'Hisselerin çoğu düşüş eğiliminde.', 'neg'],
  [0, 'Düşüş piyasanın geneline yayılmış.', 'neg'],
];
function pulseHtml() {
  const P = DATA.breadth?.pulse;
  if (!P || !ok(P.score)) return '';
  const [, text, tone] = PULSE_TXT.find(([lo]) => P.score >= lo);
  const dw = ok(P.w1) ? P.score - P.w1 : 0;
  const trend = dw >= 5 ? `Bir hafta önce ${P.w1} idi; toparlanıyor.` : dw <= -5 ? `Bir hafta önce ${P.w1} idi; zayıflıyor.` : `Bir hafta önce ${P.w1} idi.`;
  return `<section class="sp-wx ${tone}"><div class="sp-pulse"><span class="hlbl">Piyasa Nabzı</span>
      <b class="num">${P.score}<small>/100</small> <span class="sp-band">${esc(P.band)}</span></b>
      <span class="pulsebar sm" aria-hidden="true"><i style="left:${P.score}%"></i></span></div>
    <div><p>${text} ${ok(P.w1) ? trend : ''}</p>
      <small class="muted">Hisselerin kaçının kısa ve uzun vadeli ortalamasının üstünde olduğundan ve bunun yönünden hesaplanır: 0 en zayıf, 100 en güçlü.</small></div></section>`;
}
function todayHtml() {
  const all = DATA.stocks.filter(s => ok(s.chg1d)), up = all.filter(s => s.chg1d > 0).length, dn = all.filter(s => s.chg1d < 0).length;
  const ix = DATA.index;
  const fx = [['USD', 'Dolar'], ['EUR', 'Euro'], ['XAU', 'Gram altın']].filter(([k]) => DATA.assets?.[k]);
  return `<div class="hcard sp-today"><span class="hlbl">Bugün borsada</span>
    <b class="sp-t">${up} hisse yükseldi, ${dn} hisse düştü</b>
    <div class="hbar" aria-hidden="true"><i class="u" style="flex:${up}"></i><i class="f" style="flex:${all.length - up - dn}"></i><i class="d" style="flex:${dn}"></i></div>
    ${ix ? `<span><a href="#/h/XU100">BIST 100</a> bugün <b class="${cls(ix.chg1d)}">${pctS(ix.chg1d)}</b> · yılbaşından beri <b class="${cls(ix.ytd)}">${pctS(ix.ytd)}</b></span>` : ''}
    ${fx.length ? `<small class="muted">${fx.map(([k, l]) => `${l} ${tl(DATA.assets[k].last)} <span class="${cls(DATA.assets[k].chg1d)}">${pctS(DATA.assets[k].chg1d)}</span>`).join(' · ')}</small>` : ''}</div>`;
}
function pfCardHtml() {
  const rows = state.portfolio.length ? pfRows().filter(r => r.open) : [];
  if (!rows.length) return `<a class="hcard hcta" href="#/portfoy"><span class="hlbl">Portföyüm</span><b>Portföyünüzü ekleyin</b>
    <small class="muted">Elinizdeki hisseleri girin; değeri, kazancı ve temettüleri kendiliğinden izlensin.</small></a>`;
  const v = rows.reduce((a, r) => a + (r.value || 0), 0), d = rows.reduce((a, r) => a + (r.day || 0), 0);
  const known = rows.filter(r => ok(r.pl)), pl = known.reduce((a, r) => a + r.pl, 0), cost = known.reduce((a, r) => a + r.c.cost, 0);
  return `<a class="hcard sp-pf" href="#/portfoy"><span class="hlbl">Portföyüm · ${rows.length} varlık</span><b class="num">${fmt.big(v)} ₺</b>
    <span>Bugün <b class="${cls(d)}">${sgnTl(d)}</b> <span class="${cls(d)}">(${pctS(v - d ? d / (v - d) : null)})</span></span>
    ${cost > 0 ? `<span>Toplam ${pl >= 0 ? 'kazanç' : 'kayıp'} <b class="${cls(pl)}">${sgnTl(pl)}</b> <span class="${cls(pl)}">(${pctS(pl / cost)})</span></span>` : ''}</a>`;
}
/* Takip edilen hisselerde düz dilde olaylar (teknik gösterge kesişimleri yok) */
function plainEvents(s, qty) {
  const ev = [], add = (tone, text) => ev.push(`<span class="${tone}">${text}</span>`), last = DATA.lastDate;
  if ((s.sig || []).some(g => g.d.startsWith(last))) add('up', 'yeni alım sinyali');
  if (ok(s.chg1d) && Math.abs(s.chg1d) >= 0.095) add(s.chg1d > 0 ? 'up' : 'down', s.chg1d > 0 ? 'tavan' : 'taban');
  else if (ok(s.chg1d) && Math.abs(s.chg1d) >= 0.05) add(s.chg1d > 0 ? 'up' : 'down', `sert ${s.chg1d > 0 ? 'yükseliş' : 'düşüş'}`);
  if (ok(s.distHi52) && s.distHi52 >= -0.005) add('up', 'son 1 yılın en yüksek fiyatında');
  if (ok(s.distLo52) && s.distLo52 <= 0.005) add('down', 'son 1 yılın en düşük fiyatında');
  if (s.tedbir?.length) add('down', 'borsa tedbiri var');
  if (s.nextDivDate && s.nextDivDate >= last && (new Date(s.nextDivDate) - new Date(last)) / 864e5 <= 14) {
    const amt = ok(s.nextDivNet) ? (qty ? ` · ≈ ${fmt.big(s.nextDivNet * qty)} ₺` : ` · ${tl(s.nextDivNet)}/hisse`) : '';
    add('', `temettü ${dayMonth(s.nextDivDate)}${amt}`);
  }
  return ev;
}
function mineHtml() {
  const pf = state.portfolio.length ? pfRows().filter(r => r.open && r.s) : [];
  const qty = new Map(pf.map(r => [r.s.t, r.c.qty]));
  const list = [...new Set([...pf.map(r => r.s.t), ...state.watch])].map(t => BY.get(t)).filter(Boolean);
  if (!list.length) return '';
  const rows = list.map(s => ({ s, pf: qty.has(s.t), ev: plainEvents(s, qty.get(s.t)) }))
    .sort((a, b) => (b.pf - a.pf) || (b.ev.length - a.ev.length) || Math.abs(b.s.chg1d || 0) - Math.abs(a.s.chg1d || 0));
  return `<section class="hsec"><h2 class="hh">Takip ettikleriniz <small class="muted">portföy ve izleme listesi</small></h2>
    <div class="hcard hlist">${rows.slice(0, 10).map(({ s, pf, ev }) => `<a class="hrow" href="#/h/${s.t}"><b>${s.t}${pf ? ' <span class="chip up">portföy</span>' : ''}</b>
      <span class="hsub">${ev.length ? ev.join(' · ') : esc(s.name || '')}</span><span class="num">${tl(s.last)}</span><b class="num ${cls(s.chg1d)}">${pctS(s.chg1d)}</b></a>`).join('')}
    ${rows.length > 10 ? `<small class="muted">+${rows.length - 10} hisse daha · <a href="#/tarama" data-gopreset="watch">izleme listesi</a></small>` : ''}</div></section>`;
}
function moversHtml() {
  const liq = DATA.stocks.filter(s => ok(s.chg1d) && (s.turnover || 0) >= LIQ);
  const up = [...liq].sort((a, b) => b.chg1d - a.chg1d).slice(0, 5), dn = [...liq].sort((a, b) => a.chg1d - b.chg1d).slice(0, 5);
  const list = (title, arr) => `<div class="hcard hlist"><div class="hhead"><span class="hlbl">${title}</span></div>${arr.map(s => `<a class="hrow" href="#/h/${s.t}"><b>${s.t}</b>
    <span class="hsub">${esc(s.name || '')}</span><span class="num">${tl(s.last)}</span><b class="num ${cls(s.chg1d)}">${pctS(s.chg1d)}</b></a>`).join('')}</div>`;
  return `<section class="hsec"><h2 class="hh">Günün hareketleri <small class="muted">işlem hacmi yüksek hisseler</small></h2>
    <div class="hgrid2">${list('En çok yükselenler', up)}${list('En çok düşenler', dn)}</div></section>`;
}
function regimeWarn(S) {
  const now = S.regime?.now, st = S.regime?.stats?.find(x => x.lvl === now?.lvl);
  if (!now?.lvl || !st || st.n < 20 || st.avgR >= 0) return '';
  return `<p class="note-fx sp-warn"><b>Dikkat:</b> Piyasa şu an «${esc(now.name.toLocaleLowerCase('tr'))}». Geçmişte piyasa böyleyken oluşan sinyallerin yalnızca %${Math.round(st.win * 100)}'${sfx(Math.round(st.win * 100))} kârla kapandı; bu dönemde sinyallere temkinli yaklaşın.</p>`;
}
function oppCard(a, S) {
  const u = S.strategies.find(x => x.id === a.k), st = u?.stats?.[a.tf || '1D']?.['BIST TÜM']?.[u.defaultV];
  const s = BY.get(a.t), move = ok(a.c) ? a.c / a.e - 1 : null, stop = a.info?.ns ? null : a.armed ? a.s : a.s0;
  const exit = a.info?.exd ? `Çıkış: ${dayMonth(prevBday(a.info.exd))} kapanışında (temettüden önceki son gün)`
    : a.armed ? `Kâr koruma seviyesi: <b>${tl(stop)}</b> <span class="${cls(stop / a.e - 1)}">(${pctS(stop / a.e - 1)})</span>`
    : `Zarar kes: <b>${tl(stop)}</b> <span class="down">(${pctS(stop / a.e - 1)})</span>`;
  return `<a class="sp-opp" href="#/h/${a.t}">
    <div class="sp-opph"><b>${a.t}</b><span class="muted">${esc(s?.name || '')}</span><span class="chip up">Alım sinyali</span></div>
    <p><b>${tl(a.e)}</b> fiyattan · ${whenTxt(a.d)}${a.tf === '4H' ? ' · <span class="muted">kısa vadeli</span>' : ''}</p>
    <p>${exit}</p>
    ${ok(move) && Math.abs(move) >= 0.005 ? `<p class="muted">Şu an ${tl(a.c)}: sinyal fiyatına göre <span class="${cls(move)}">${pctS(move)}</span></p>` : ''}
    ${st?.n ? `<small class="muted">${esc(u.name)}: geçmişteki ${st.n} sinyalin %${Math.round(st.win * 100)}'${sfx(Math.round(st.win * 100))} kârla kapandı</small>` : ''}</a>`;
}
function oppsHtml(S) {
  const act = [...S.active].sort((a, b) => b.d.localeCompare(a.d));
  const fresh = act.filter(a => a.d.startsWith(DATA.lastDate));
  const lim = new Date(new Date(DATA.lastDate) - 7 * 864e5).toISOString().slice(0, 10);
  const list = fresh.length ? fresh : act.filter(a => a.d.slice(0, 10) >= lim);
  if (!list.length) return `${regimeWarn(S)}<div class="hcard"><b class="sp-t">Şu an yeni alım sinyali yok.</b><small class="muted">Sinyaller her kapanıştan sonra yenilenir. Açık sinyallerin tamamı <a href="#/sinyal">Sinyaller</a> sayfasında.</small></div>`;
  return `${regimeWarn(S)}<p class="hnote">${fresh.length ? 'Son kapanışta oluşan alım sinyalleri:' : 'Son kapanışta yeni sinyal oluşmadı; son günlerde oluşanlar:'}</p>
    <div class="sp-opps">${list.slice(0, 6).map(a => oppCard(a, S)).join('')}</div>
    ${list.length > 6 ? `<small class="muted">+${list.length - 6} sinyal daha · <a href="#/sinyal">tümü</a></small>` : ''}`;
}
export function renderHomeSimple() {
  destroyCharts();
  document.title = 'Tahta';
  const p = PROFILES[profile()];
  view.innerHTML = `<div class="sp-page">
  <section class="dhead hhead1"><div><h1>${longDate(DATA.lastDate)}</h1><p class="sub">Günün özeti · fiyatlar yaklaşık 15 dk gecikmeli</p></div>
    ${profileAsked() ? `<a class="btn dhead-act sp-profbtn" href="#/aktar" title="Görünümü değiştir">Görünüm: ${p.name}</a>` : ''}</section>
  ${profileAsked() ? '' : askHtml()}
  ${pulseHtml()}
  <div class="hgrid2">${pfCardHtml()}${todayHtml()}</div>
  <section class="hsec"><h2 class="hh">Bugünün fırsatları <a href="#/sinyal">Tüm sinyaller →</a></h2><div id="spOpps"><p class="muted">Yükleniyor…</p></div></section>
  ${mineHtml()}
  ${moversHtml()}
  ${calendarHtml()}
  ${footHtml('ana')}</div>`;
  loadSignals().then(S => { const el = view.querySelector('#spOpps'); if (el) el.innerHTML = oppsHtml(S); })
    .catch(() => { const el = view.querySelector('#spOpps'); if (el) el.innerHTML = '<p class="muted">Sinyal verisi yüklenemedi.</p>'; });
}

/* ---------- Hisse karnesi ---------- */
const SP_RANGES = [['1A', 21, 'Son 1 ayda'], ['6A', 126, 'Son 6 ayda'], ['1Y', 252, 'Son 1 yılda'], ['5Y', 1260, 'Son 5 yılda']];
let spRange = '1Y';
function lineSvg(h) {
  const [, n, lab] = SP_RANGES.find(r => r[0] === spRange);
  const i0 = Math.max(0, h.c.length - n - 1);
  const c = h.c.slice(i0), d = h.d.slice(i0);
  if (c.filter(ok).length < 2) return { svg: '', txt: '' };
  const W = 600, H = 180, lo = Math.min(...c.filter(ok)), hi = Math.max(...c.filter(ok)), y = v => (H - 8 - (v - lo) / (hi - lo || 1) * (H - 16)).toFixed(1);
  const pts = c.map((v, i) => ok(v) ? `${(i / (c.length - 1) * W).toFixed(1)},${y(v)}` : null).filter(Boolean);
  const ret = c.at(-1) / c[0] - 1, tone = ret >= 0 ? 'up' : 'down';
  const svg = `<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="${lab} fiyat ${pctS(ret)}">
    <polygon class="${tone}" points="0,${H} ${pts.join(' ')} ${W},${H}"/><polyline class="${tone}" points="${pts.join(' ')}"/></svg>
    <div class="sp-axis muted"><span>${dayMonth(d[0])}</span><span>en düşük ${tl(lo)} · en yüksek ${tl(hi)}</span><span>${dayMonth(d.at(-1))}</span></div>`;
  return { svg, txt: `${lab} <b class="${tone}">${pctS(ret)}</b>` };
}
async function drawLine(t) {
  const el = view.querySelector('#spLine'), rt = view.querySelector('#spRet');
  if (!el) return;
  let h; try { h = await loadHist(t); } catch { el.innerHTML = '<p class="muted">Grafik verisi yüklenemedi.</p>'; return; }
  if (!view.contains(el)) return;
  const { svg, txt } = lineSvg(h);
  el.innerHTML = svg; if (rt) rt.innerHTML = txt;
}
export function renderStockSimple(t) {
  destroyCharts();
  const s = BY.get(t);
  if (!s) { view.innerHTML = `<p class="empty">"${esc(t)}" bulunamadı. <a href="#/">Anasayfaya dön</a></p>`; return; }
  document.title = `${t} · Tahta`;
  const inPf = state.portfolio.some(p => p.sym === t);
  view.innerHTML = `<div class="sp-page">
  <section class="dhead">
    <a class="back" href="#/" data-back="1">← Geri</a>
    <div><h1><button type="button" class="star" data-star="${t}" aria-pressed="${state.watch.includes(t)}" aria-label="İzleme listesi">★</button>${esc(t)}${tedbirIcon(s)}</h1>
      <p class="sub">${esc(s.name || '')}${s.sector ? ' · ' + esc(s.sector) : ''}${ok(s.mcap) ? ` · piyasa değeri ${fmt.big(s.mcap)} ₺` : ''}</p></div>
    <div class="px"><span class="price">${tl(s.last)}</span><span class="chg ${cls(s.chg1d)}">${pctS(s.chg1d)}</span><span class="date">${dayMonth(s.date)} kapanış</span></div>
    <div class="row"><button type="button" class="btn" data-pfaddsym="${t}">+ Portföye ekle${inPf ? ' <span class="chip up">var</span>' : ''}</button>
      <button type="button" class="btn" data-kdetay="genel">Detaylı görünüm</button></div>
  </section>
  ${s.tedbir?.length ? `<p class="note-fx" style="margin:0">⚠ Borsa İstanbul bu hisseye tedbir uyguluyor (${s.tedbir.map(m => esc(m.type)).join(', ')}). Tedbirli hisselerde alım-satım kısıtlı olabilir.</p>` : ''}
  <section class="panel sp-chart"><div class="sp-charthead"><span id="spRet" class="sp-ret"></span>
    <div class="seg" role="group" aria-label="Zaman aralığı">${SP_RANGES.map(([k]) => `<button type="button" data-sprange="${k}" aria-pressed="${spRange === k}">${k.replace('A', ' ay').replace('Y', ' yıl')}</button>`).join('')}</div></div>
    <div id="spLine" class="sp-line"><p class="muted">Yükleniyor…</p></div></section>
  ${karneHtml(s)}
  <p class="sp-foot muted">Karne, son kapanış verilerinden otomatik üretilir. ${DISCLAIMER} Görünümü <a href="#/aktar">⚙ Ayarlar</a>'dan değiştirebilirsiniz.</p></div>`;
  drawLine(t);
}

/* ---------- Sinyaller ---------- */
function yearCards(S) {
  const Y = S.year;
  if (!Y?.rows?.length) return '';
  const rows = [...Y.rows].sort((a, b) => b.lim.final - a.lim.final);
  const card = r => {
    const u = S.strategies.find(x => x.id === r.id), tr = TRUST[u?.robust?.[r.tf]?.profile], ch = r.lim.final / Y.capital - 1;
    return `<div class="hcard sp-strat"><div class="sp-sth"><b>${esc(r.name)}</b>${r.tf === '4H' ? ' <span class="chip tf4" title="4 saatlik mumlar: daha kısa vadeli">kısa vadeli</span>' : ''}</div>
      <small class="muted">${esc(PLAIN[r.id] || u?.short || '')}</small>
      <p class="sp-big"><b class="num ${cls(ch)}">${tlK(r.lim.final)}</b> <span class="${cls(ch)}">${pctS(ch)}</span></p>
      <small>${r.n} işlem${r.closed ? ` · %${Math.round(r.win / r.closed * 100)}'${sfx(Math.round(r.win / r.closed * 100))} kârlı` : ''}${tr ? ` · <span class="${tr[1] === 'pos' ? 'up' : tr[1] === 'neg' ? 'down' : ''}" title="${esc(tr[2])}">${tr[0]}</span>` : ''}</small></div>`;
  };
  const b = Y.bench, pf = Y.pf;
  return `<section class="hsec"><h2 class="hh">${Y.year}'de ne kazandırdı? <small class="muted">1 Ocak'ta ${tlK(Y.capital)} ile başlansaydı, bugün</small></h2>
    <div class="sp-strats">${rows.map(card).join('')}
      ${pf ? `<div class="hcard sp-strat"><div class="sp-sth"><b>${esc(pf.name)}</b></div><small class="muted">${esc(PLAIN.rsrot)}</small>
        <p class="sp-big"><b class="num ${cls(pf.final - Y.capital)}">${tlK(pf.final)}</b> <span class="${cls(pf.final - Y.capital)}">${pctS(pf.final / Y.capital - 1)}</span></p><small>aylık yenilenir</small></div>` : ''}</div>
    ${b ? `<p class="hnote">Karşılaştırma: aynı parayla BIST 100'ü alıp bekleseydiniz bugün <b class="${cls(b.final - Y.capital)}">${tlK(b.final)}</b> (${pctS(b.final / Y.capital - 1)}).</p>` : ''}</section>`;
}
function recentHtml(S) {
  const rec = [...S.recent].sort((a, b) => (b.xd || '').localeCompare(a.xd || '')).slice(0, 10);
  if (!rec.length) return '';
  const name = id => S.strategies.find(x => x.id === id)?.name || id;
  return `<section class="hsec"><h2 class="hh">Son kapanan işlemler</h2><div class="hcard hlist">
    ${rec.map(a => { const r = a.x / a.e - 1; return `<a class="hrow" href="#/h/${a.t}"><b>${a.t}</b><span class="hsub">${esc(name(a.k))} · ${dayMonth(a.xd)} · ${EXIT[a.st] || ''}</span>
      <span class="num">${tl(a.e)} → ${tl(a.x)}</span><b class="num ${cls(r)}">${pctS(r)}</b></a>`; }).join('')}</div></section>`;
}
const HOW = `<b>Alım sinyali</b>: Bir hisse, stratejinin önceden belirlenmiş kurallarını karşıladığında o günün kapanış fiyatından oluşur. Kurallar bilgisayarla, her gün aynı şekilde uygulanır.
  <br><b>Zarar kes</b>: Fiyat bu seviyenin altına inerse işlem kapatılır; kaybı sınırlamak içindir. <b>Kâr koruma</b>: Fiyat yükseldikçe zarar kes seviyesi de yukarı taşınır, böylece kazancın bir kısmı korunur.
  <br><b>Hesap</b>: Her strateji ayrı bir hesapta, 1 Ocak'ta 100.000 ₺ ile test edilir. Her işlemde paranın yalnızca küçük bir kısmı (en fazla %0,5–2'si) kaybedilecek şekilde alım yapılır; alım-satım masrafları düşülmüştür.
  <br><b>Güven</b>: <i>İstikrarlı</i> stratejilerde kazanç çok sayıda işleme yayılmıştır. <i>Büyük kazançlara dayalı</i> olanlarda işlemlerin çoğu küçük zararla kapanır, kâr az sayıda büyük işlemden gelir. <i>Birkaç işleme bağlı</i> olanlarda sonuç birkaç şanslı işleme bağlıdır.
  <br>Sonuçlar geçmiş verilerle yapılmış testtir; geçmiş başarı geleceği garanti etmez. Yatırım tavsiyesi değildir.`;
export async function renderSignalsSimple() {
  destroyCharts();
  document.title = 'Sinyaller · Tahta';
  view.innerHTML = '<p class="empty">Yükleniyor…</p>';
  let S;
  try { S = await loadSignals(); } catch { view.innerHTML = '<p class="empty">Sinyal verisi henüz yok; bir sonraki güncellemede oluşacak.</p>'; return; }
  if (!location.hash.startsWith('#/sinyal')) return;
  const now = S.regime?.now, act = [...S.active].sort((a, b) => b.d.localeCompare(a.d));
  const lvCls = ['', 'lv1', 'lv2', 'lv3', 'lv4', 'lv5'][now?.lvl || 0];
  view.innerHTML = `<div class="sp-page">
  <section class="dhead"><div><h1>Alım sinyalleri</h1><p class="sub">Önceden belirlenmiş kurallarla otomatik oluşan alım fırsatları ve bu kuralların geçmiş sonuçları</p></div>
    <button type="button" class="btn dhead-act" data-spmode="sinyal:detay">Detaylı görünüm</button></section>
  ${now?.lvl ? `<section class="sp-wx sp-rg ${lvCls}"><span class="rgmeter" aria-hidden="true">${[1, 2, 3, 4, 5].map(i => `<i class="${i <= now.lvl ? lvCls : ''}"></i>`).join('')}</span>
    <div><span class="hlbl">Sinyaller için piyasa</span><b>${esc(now.name)} <small class="muted">(${now.lvl}/5)</small></b><p>${esc(now.text)}</p></div></section>` : ''}
  ${regimeWarn(S)}
  <section class="hsec"><h2 class="hh">Açık sinyaller · ${act.length} <small class="muted">en yeniler önce</small></h2>
    ${act.length ? `<div class="sp-opps">${act.map(a => oppCard(a, S)).join('')}</div>` : '<div class="hcard"><b class="sp-t">Şu an açık alım sinyali yok.</b></div>'}</section>
  ${yearCards(S)}
  ${recentHtml(S)}
  ${info(HOW, 'Sinyaller nasıl çalışır?')}
  ${footHtml('sinyal')}</div>`;
}

/* ---------- Tarama ---------- */
const SP_LISTS = [
  ['signal', 'Alım sinyali olanlar', 'Stratejilerimizden birinde açık alım sinyali olan hisseler'],
  ['uptrend', 'Yükselişte olanlar', 'Fiyatı kısa ve uzun vadeli ortalamalarının üstünde; yükseliş eğiliminde'],
  ['high52', 'Zirvesine yakın olanlar', 'Fiyatı son bir yılın en yüksek seviyesine yakın'],
  ['low52', 'Dibine yakın olanlar', 'Fiyatı son bir yılın en düşük seviyesine yakın (bu, ucuzladığı anlamına gelmez)'],
  ['divSoon', 'Yakında temettü ödeyecekler', 'Temettüsü açıklanmış, henüz ödenmemiş hisseler'],
  ['divReg', 'Her yıl temettü ödeyenler', 'Son 5 yılın her birinde temettü ödemiş hisseler'],
  ['divHigh', 'Yüksek temettü verenler', 'Bu yıl ya da geçen yıl temettü verimi %6 ve üstü'],
  ['fStrong', 'Mali yapısı sağlam olanlar', 'Kârlılık, borç ve verimlilik kontrollerinin çoğundan geçen şirketler'],
  ['quality', 'Kârlı ve büyüyen şirketler', 'Yüksek kârlılık ve dolar bazında artan satışlar'],
  ['value', 'Göreli ucuz görünenler', 'Sektörüne ve kendi geçmişine göre ucuz fiyatlanıyor; ucuz olması yükseleceği anlamına gelmez'],
  ['watch', '★ İzleme listem', 'Yıldızla eklediğiniz hisseler'],
];
const SP_IDX = [['30', 'En büyük 30 şirket'], ['100', 'En büyük 100 şirket'], ['', 'Tüm hisseler']];
const inIdx = (s, k) => !k || (k === '30' ? s.idx === '30' : ['30', '50', '100'].includes(s.idx));
const EXTRA = {
  signal: ['Sinyal', s => { const g = [...(s.sig || [])].sort((a, b) => b.d.localeCompare(a.d))[0]; return g ? dayMonth(g.d) : '—'; }],
  divSoon: ['Temettü', s => s.nextDivDate ? `${dayMonth(s.nextDivDate)}${ok(s.nextDivNet) ? ' · ' + pctP(s.nextDivNet / s.last) : ''}` : 'tarih bekleniyor'],
  divReg: ['Temettü verimi', s => pctP(Math.max(s.divYield || 0, s.divYieldPrev || 0) || null)],
  divHigh: ['Temettü verimi', s => pctP(Math.max(s.divYield || 0, s.divYieldPrev || 0) || null)],
  high52: ['1 yılda', s => `<span class="${cls(s.chg1y)}">${pctS(s.chg1y)}</span>`],
  low52: ['1 yılda', s => `<span class="${cls(s.chg1y)}">${pctS(s.chg1y)}</span>`],
};
export function renderScreenerSimple() {
  destroyCharts();
  document.title = 'Tarama · Tahta';
  const cur = SP_LISTS.find(x => x[0] === state.spList) || SP_LISTS[0], idx = state.spIdx ?? '';
  const p = PRESETS.find(x => x.id === cur[0]);
  const base = DATA.stocks.filter(s => cur[0] === 'watch' || inIdx(s, idx));
  const count = l => { const q = PRESETS.find(x => x.id === l[0]); return q ? base.filter(q.test).length : 0; };
  let rows = p ? base.filter(p.test) : [];
  const sk = p?.sort?.[0], dir = p?.sort?.[1] ?? -1;
  rows.sort((a, b) => { const x = sk ? val(a, sk) : null, y = sk ? val(b, sk) : null;
    if (x == null && y == null) return (b.turnover || 0) - (a.turnover || 0); if (x == null) return 1; if (y == null) return -1; return x < y ? -dir : x > y ? dir : 0; });
  const ex = EXTRA[cur[0]] || ['1 yılda', s => `<span class="${cls(s.chg1y)}">${pctS(s.chg1y)}</span>`];
  const lim = ui.spMore ? rows.length : 40;
  view.innerHTML = `<div class="sp-page">
  <section class="dhead"><div><h1>Hisse bul</h1><p class="sub">Bir liste seçin; hisseye dokununca karnesi açılır</p></div>
    <button type="button" class="btn dhead-act" data-spmode="tarama:detay">Detaylı tarama</button></section>
  <div class="sp-lists" role="group" aria-label="Listeler">${SP_LISTS.map(l => `<button type="button" data-splist="${l[0]}" aria-pressed="${l === cur}">${esc(l[1])}${l[0] === 'watch' ? '' : ` <span class="n">${count(l)}</span>`}</button>`).join('')}</div>
  ${cur[0] === 'watch' ? '' : `<div class="seg sp-idx" role="group" aria-label="Hangi hisseler">${SP_IDX.map(([k, l]) => `<button type="button" data-spidx="${k}" aria-pressed="${idx === k}">${l}</button>`).join('')}</div>`}
  <section class="panel"><h2>${esc(cur[1])} · ${rows.length}</h2><p class="muted" style="font-size:13px;margin:0 0 6px">${esc(cur[2])}</p>
    ${rows.length ? `<div class="sp-rows"><div class="sp-row sp-rowh muted"><span>Hisse</span><span>${ex[0]}</span><span>Fiyat</span><span>Bugün</span></div>
      ${rows.slice(0, lim).map(s => `<a class="sp-row" href="#/h/${s.t}"><span><b>${s.t}</b><small class="muted">${esc(s.name || '')}</small></span><span class="num">${ex[1](s)}</span>
        <span class="num">${tl(s.last)}</span><b class="num ${cls(s.chg1d)}">${pctS(s.chg1d)}</b></a>`).join('')}</div>
      ${rows.length > lim ? `<button type="button" class="btn" data-spmore="1" style="margin-top:8px">${rows.length - lim} hisse daha göster</button>` : ''}`
    : `<p class="muted">${cur[0] === 'watch' ? 'İzleme listeniz boş. Hisse sayfasındaki ★ ile ekleyebilirsiniz.' : 'Bu listede şu an hisse yok.'}</p>`}
  </section>
  ${footHtml('tarama')}</div>`;
}

/* ---------- Portföy ---------- */
function holdHtml(r) {
  const s = r.s, cash = isCash(r.p);
  const head = isAsset(r.p) ? `<span class="sp-hname"><b>${esc(assetName(r.p))}</b></span>`
    : `<a class="sp-hname" href="#/h/${r.p.sym}"><b>${r.p.sym}</b>${s ? tedbirIcon(s) : ''}<span>${esc(s?.name || '')}</span></a>`;
  const sub = cash ? 'Hesabınızdaki Türk lirası' : `${qtyFmt(r.c.qty, r.p)} ${unitOf(r.p)} · ortalama maliyet ${tlK(r.c.avg)}${r.q && ok(r.q.chg1d) ? ` · bugün <span class="${cls(r.q.chg1d)}">${pctS(r.q.chg1d)}</span>` : ''}`;
  const ev = s ? plainEvents(s, r.c.qty) : [];
  return `<div class="sp-hold">
    <div class="sp-htop">${head}<div class="sp-hval"><b class="num">${r.value != null ? fmt.big(r.value) + ' ₺' : '—'}</b>
      ${cash || !ok(r.pl) ? '' : `<span class="num ${cls(r.pl)}">${sgnTl(r.pl)} (${pctS(r.plPct)})</span>`}</div></div>
    <small class="muted">${sub}</small>${ev.length ? `<small class="sp-hev">${ev.join(' · ')}</small>` : ''}
    <div class="sp-hact"><button type="button" class="btn sm" data-pftx="buy:${r.p.id}">${cash ? 'Para yatır' : 'Al'}</button><button type="button" class="btn sm" data-pftx="sell:${r.p.id}">${cash ? 'Para çek' : 'Sat'}</button></div>
  </div>`;
}
// Ödenen temettüyü onaylama: tutar düzeltilebilir; nakit hesabı tutuluyorsa ona eklenir
function divPendHtml(pend) {
  const flow = state.portfolio.some(isCash) ? 'cash' : 'ext';
  return `<section class="hcard sp-divpend"><span class="hlbl">Temettü ödendi · onayınız bekleniyor</span>
    ${pend.map(x => { const k = `${x.p.id}|${x.date}`; return `<div class="sp-dp" data-divkey="${k}">
      <span><b>${x.p.sym}</b> ${dayMonth(x.date)} tarihinde hisse başı ${tl(x.per)} temettü dağıttı. ${qtyFmt(x.qty)} hisse için hesabınıza geçen net tutar:</span>
      <label class="sp-dpin"><input class="divnet" inputmode="decimal" value="${trNum(Math.round(x.net * 100) / 100)}" aria-label="${x.p.sym} net tutar"> ₺</label><input type="hidden" class="divflow" value="${flow}">
      <div class="sp-hact"><button type="button" class="btn sm primary" data-divok="${k}">Aldım, kaydet</button><button type="button" class="btn sm" data-divno="${k}">Almadım</button></div></div>`; }).join('')}
    <small class="muted">Tutar %15 stopajla tahmin edildi; hesabınıza geçen tutar farklıysa düzeltin.</small></section>`;
}
export function renderPortfolioSimple() {
  destroyCharts();
  document.title = 'Portföy · Tahta';
  const all = pfRows(), rows = all.filter(r => r.open).sort((a, b) => (b.value || 0) - (a.value || 0));
  const nClosed = all.filter(r => !r.open && r.c.txs.length).length;
  const value = rows.reduce((a, r) => a + (r.value || 0), 0), day = rows.reduce((a, r) => a + (r.day || 0), 0);
  const inv = netInvested(), ret = value - inv + divReceivedExt();
  const known = rows.filter(r => ok(r.pl) && !isCash(r.p)), pl = known.reduce((a, r) => a + r.pl, 0), cost = known.reduce((a, r) => a + r.c.cost, 0);
  // Toplam kazanç: para giriş/çıkışı tutuluyorsa yatırılana göre, tutulmuyorsa elde tutulanların maliyetine göre
  const [gain, base] = inv > 0 ? [ret, inv] : [pl, cost];
  const pend = pendingDivs(), pendNet = pend.reduce((a, x) => a + x.net, 0), got = divReceived();
  const upcoming = rows.filter(r => r.s?.nextDivDate && r.s.nextDivDate >= DATA.lastDate && ok(r.s.nextDivNet)).sort((a, b) => a.s.nextDivDate.localeCompare(b.s.nextDivDate));
  view.innerHTML = `<div class="sp-page">
  <section class="dhead"><div><h1>Portföyüm</h1><p class="sub" data-syncstatus>${syncStatusHtml()}</p></div>
    <div class="row"><button type="button" class="btn primary" data-pfadd="temettu">+ Hisse ekle</button><button type="button" class="btn" data-pfadd="emtia">+ Altın, döviz, kripto</button></div></section>
  ${ui.pfForm ? pfFormHtml() : ''}
  ${ui.txForm ? txFormHtml() : ''}
  ${pend.length ? divPendHtml(pend) : ''}
  ${rows.length ? `<section class="hcard sp-pfsum">
    <span class="hlbl">Toplam değer · ${rows.length} varlık</span><b class="num sp-big">${fmt.big(value)} ₺</b>
    <div class="sp-pfline"><span>Bugün <b class="${cls(day)}">${sgnTl(day)}</b> <span class="${cls(day)}">(${pctS(value - day ? day / (value - day) : null)})</span></span>
      ${base > 0 ? `<span>Toplam ${gain >= 0 ? 'kazanç' : 'kayıp'} <b class="${cls(gain)}">${sgnTl(gain)}</b> <span class="${cls(gain)}">(${pctS(gain / base)})</span></span>` : ''}
      ${got > 0 ? `<span>Alınan temettü <b>${tl(got)}</b></span>` : ''}${pendNet > 0 ? `<span>Onay bekleyen temettü <b>${tl(pendNet)}</b></span>` : ''}</div>
    ${upcoming.length ? `<small class="muted">Sıradaki temettü: ${upcoming.slice(0, 3).map(r => `<b>${r.p.sym}</b> ${dayMonth(r.s.nextDivDate)} · ≈ ${fmt.big(r.s.nextDivNet * r.c.qty)} ₺ net`).join(' · ')}</small>` : ''}
  </section>
  <section class="hsec"><h2 class="hh">Varlıklarım</h2><div class="sp-holds">${rows.map(holdHtml).join('')}</div>
    ${nClosed ? `<small class="muted">Tamamı satılan ${nClosed} varlığın geçmişi <button type="button" class="linkbtn" data-spmode="portfoy:detay">detaylı görünümde</button>.</small>` : ''}</section>`
  : ui.pfForm || ui.txForm ? '' : `<section class="panel pfempty"><h2>Portföyünüz boş</h2>
    <ol class="steps"><li><b>+ Hisse ekle</b> ile elinizdeki hisseyi, adedini ve alış fiyatını girin. Hisse sayfasındaki <b>Portföye ekle</b> düğmesi de aynı işi görür.</li>
      <li>Değer, kazanç ve temettüler her gün kendiliğinden hesaplanır; temettü ödendiğinde size sorulur.</li>
      <li>Aldıkça ya da sattıkça varlığın altındaki <b>Al</b> / <b>Sat</b> düğmesiyle kaydedin.</li></ol>
    <p class="muted" style="font-size:12px;margin:0">Kayıtlar yalnızca bu cihazda saklanır. Başka cihazdaki portföyünüzü <a href="#/aktar">⚙ Ayarlar</a>'dan getirebilirsiniz.</p></section>`}
  <p class="muted" style="font-size:12px">Fiyatlar gecikmelidir. Altın ve gümüş gram fiyatı ons fiyatı × dolar kurundan hesaplanır.</p>
  ${footHtml('portfoy')}</div>`;
}

/* ---------- Olaylar ---------- */
view.addEventListener('click', e => {
  const b = e.target.closest('button');
  if (!b) return;
  const d = b.dataset;
  if (d.setprof) { setProfile(d.setprof); route(); window.scrollTo(0, 0); return; }
  if (d.spmode != null) { const [m, v] = d.spmode.split(':'); setTemp(m, v || null); route(); window.scrollTo(0, 0); return; }
  if (d.kdetay) {
    state.dtab = d.kdetay; persist(); setTemp('hisse', 'detay'); route();
    if (d.kdetay !== 'genel') requestAnimationFrame(() => view.querySelector('.dtabs')?.scrollIntoView({ block: 'start' }));
    return;
  }
  if (d.sprange) { spRange = d.sprange; view.querySelectorAll('[data-sprange]').forEach(x => x.setAttribute('aria-pressed', x === b)); drawLine(decodeURIComponent(location.hash.slice(4)).toUpperCase()); return; }
  if (d.splist) { state.spList = d.splist; ui.spMore = false; persist(); renderScreenerSimple(); return; }
  if (d.spidx != null) { state.spIdx = d.spidx; ui.spMore = false; persist(); renderScreenerSimple(); return; }
  if (d.spmore) { ui.spMore = true; renderScreenerSimple(); return; }
  if (d.profnote) { state.profNote = true; persist(); view.querySelector('#spNotice')?.remove(); }
});
view.addEventListener('change', e => {
  const m = e.target.dataset?.modsel;
  if (m) { setModule(m, e.target.value); route(); }
});
