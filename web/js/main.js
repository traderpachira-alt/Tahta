import { renderCompare } from './compare.js';
import { BY, DATA, HIST, loadSummary } from './data.js';
import { drawCharts, renderDetail } from './detail.js';
import { $, view } from './dom.js';
import { PRESETS } from './fields.js';
import { ASSETS, CASH, applyTx, isAssetCat, isCash, isCoin, isCrypto, num, numDec, pfId, toTl } from './pfcore.js';
import { alertMsg, coinSym, currentPrice, defaultFlow, pfReadForm, renderPf, txPreview, txReadForm, usdPrice } from './portfolio.js';
import { colsFor, filtered, moveCol, refreshCols, refreshResults, renderScreener, screenOf, setCols, sorted, tableHtml } from './screener.js';
import { persist, state, ui } from './store.js';
import { sync, syncConnect, syncDisconnect, syncNow, syncOn } from './sync.js';
import { renderGuide } from './guide.js';
import { renderHome } from './home.js';
import { isSimple, profile } from './profile.js';
import { renderHomeSimple, renderScreenerSimple, renderSignalsSimple, renderStockSimple } from './simple.js';
import { dispatchClick } from './actions.js';
import './search.js';
import './terms.js';
import { renderSignals } from './signals.js';
import { readBackupFile, renderTransfer } from './transfer.js';

addEventListener('online', () => { if (syncOn()) syncNow(); });
/* ============================================================
   Olaylar
   ============================================================ */
view.addEventListener('click', e => {
  const b = e.target.closest('button, tr[data-t]');
  if (!b || dispatchClick(b, e)) return; // eylemler modüllerde kayıtlı (actions.js)
  if (b.dataset.t) location.hash = `#/h/${b.dataset.t}`;
});
// Açılır menüler (<details class="dd">): dışarı tıklanınca kapanır
document.addEventListener('click', e => { document.querySelectorAll('details.dd[open]').forEach(x => { if (!x.contains(e.target)) x.open = false; }); });
// Bilgisayarda başlığı sürükleyip bırakarak sütun sırası
export let dragCol = null;
view.addEventListener('dragstart', e => {
  const th = e.target.closest?.('th[data-col]'); if (!th) return;
  dragCol = th.dataset.col; th.classList.add('dragging');
  e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', dragCol);
});
view.addEventListener('dragover', e => {
  const th = e.target.closest?.('th[data-col]'); if (!th || !dragCol) return;
  e.preventDefault();
  const r = th.getBoundingClientRect(), after = e.clientX > r.left + r.width / 2;
  view.querySelectorAll('th.drop-before, th.drop-after').forEach(x => x.classList.remove('drop-before', 'drop-after'));
  if (th.dataset.col !== dragCol) th.classList.add(after ? 'drop-after' : 'drop-before');
});
view.addEventListener('dragend', () => { dragCol = null; view.querySelectorAll('th.dragging, th.drop-before, th.drop-after').forEach(x => x.classList.remove('dragging', 'drop-before', 'drop-after')); });
view.addEventListener('drop', e => {
  const th = e.target.closest?.('th[data-col]'); if (!th || !dragCol) return;
  e.preventDefault();
  const target = th.dataset.col, k = dragCol; dragCol = null;
  if (target === k) return;
  const r = th.getBoundingClientRect(), after = e.clientX > r.left + r.width / 2;
  const rest = colsFor(state.view).filter(x => x !== k), i = rest.indexOf(target);
  moveCol(k, after ? i + 1 : i); refreshCols();
});
view.addEventListener('change', e => {
  if (e.target.id === 'backupFile') { readBackupFile(e.target.files?.[0]); return; }
  if (e.target.id === 'indexSel') { state.index = e.target.value; persist(); renderScreener(); return; }
  if (e.target.id === 'hideTedbir') { state.hideTedbir = e.target.checked; persist(); refreshResults(); return; }
  const ms = e.target.closest('.ms');
  if (ms && e.target.type === 'checkbox') {
    const k = ms.dataset.ms, v = e.target.value;
    if (k === 'cols') {
      const cur = colsFor(state.view);
      if (!e.target.checked && cur.length <= 1) { e.target.checked = true; return; } // en az bir sütun kalsın
      setCols(state.view, e.target.checked ? [...cur, v] : cur.filter(x => x !== v));
      refreshCols(); return;
    }
    state[k] = e.target.checked ? [...new Set([...state[k], v])] : state[k].filter(x => x !== v);
    persist(); refreshResults(); return;
  }
  if (e.target.id === 'txFlow') { txReadForm(); const el = $('#txAmt'); if (el) el.innerHTML = txPreview(ui.txForm); return; }
  if (e.target.id === 'pfSym' && isAssetCat(ui.pfForm?.cat)) { pfReadForm(); ui.pfForm.cost = ui.pfForm.sym === 'TRY' ? '' : coinSym(ui.pfForm) ? usdPrice(ui.pfForm.sym) : currentPrice(ui.pfForm); ui.pfForm.flow = defaultFlow(ui.pfForm.sym, false); renderPf(); return; }
  const row = e.target.closest('.frow');
  if (!row) return;
  const f = state.filters[+row.dataset.i];
  f[e.target.dataset.f] = e.target.value;
  persist(); renderScreener();
});
// Değer yazarken anında süz (odak kaybolmasın diye yalnızca tablo ve sayaç yenilenir)
view.addEventListener('input', e => {
  if (e.target.closest?.('#txForm')) { txReadForm(); const el = $('#txAmt'); if (el) el.innerHTML = txPreview(ui.txForm); }
  if (e.target.classList.contains('ms-q')) {
    const q = e.target.value.trim().toLocaleLowerCase('tr');
    const list = e.target.closest('.ms').querySelector('.ms-list');
    list.querySelectorAll('label').forEach(l => { l.hidden = q && !l.textContent.toLocaleLowerCase('tr').includes(q); });
    // Eşleşen satırı kalmayan grup başlıklarını da gizle
    let grp = null, any = false;
    const close = () => { if (grp) grp.hidden = !any; };
    for (const el of list.children) {
      if (el.classList.contains('ms-grp')) { close(); grp = el; any = false; } else if (!el.hidden) any = true;
    }
    close();
    return;
  }
  if (e.target.dataset.f !== 'value') return;
  state.filters[+e.target.closest('.frow').dataset.i].value = e.target.value;
  persist();
  const rows = sorted(filtered());
  view.querySelector('.tablewrap').innerHTML = rows.length ? tableHtml(rows, colsFor(state.view)) : '<p class="empty">Bu koşullara uyan hisse yok.</p>';
  view.querySelector('.count b').textContent = rows.length;
});
view.addEventListener('submit', e => {
  if (e.target.id === 'cmpForm') {
    e.preventDefault();
    const q = $('#cmpAdd').value.trim().toUpperCase();
    const hit = BY.has(q) ? q : DATA.stocks.find(s => s.t.startsWith(q))?.t;
    if (!hit) { $('#cmpAdd').setCustomValidity('Bu kodla hisse bulunamadı'); $('#cmpAdd').reportValidity(); return; }
    if (!state.compare.includes(hit)) state.compare.unshift(hit);
    persist(); renderCompare(); return;
  }
  if (e.target.id === 'pfForm') {
    e.preventDefault(); pfReadForm();
    const f = ui.pfForm, asset = isAssetCat(f.cat), msg = $('#pfMsg');
    if (f.id) { // yalnızca kategori ve not
      const p = state.portfolio.find(x => x.id === f.id);
      if (p) { p.cat = f.cat; p.note = (f.note || '').trim() || null; }
      ui.pfForm = null; persist(); renderPf(); return;
    }
    const cash = asset && f.sym === 'TRY';
    const qty = ASSETS[f.sym]?.crypto ? numDec(f.qty) : num(f.qty), price = cash ? 1 : num(f.cost), fee = f.fee ? num(f.fee) : 0;
    if (!asset && !BY.has(f.sym)) { msg.textContent = `"${f.sym}" kodunda hisse bulunamadı.`; return; }
    if (!(qty > 0)) { msg.textContent = 'Miktar sıfırdan büyük bir sayı olmalı.'; return; }
    if (!(price > 0)) { msg.textContent = 'Fiyat sıfırdan büyük bir sayı olmalı.'; return; }
    if (!(fee >= 0)) { msg.textContent = 'Komisyon geçerli bir sayı olmalı.'; return; }
    const tx = { id: pfId(), type: 'buy', date: f.date || null, qty, price, fee: cash ? 0 : fee };
    if (coinSym(f)) { const err = toTl(tx, f.flow, price, fee); if (err) { msg.textContent = err; return; } }
    let pos = cash ? CASH() : state.portfolio.find(x => x.cat === f.cat && x.sym === f.sym);
    const isNew = !pos;
    if (isNew) pos = { id: pfId(), cat: f.cat, sym: f.sym, note: null, txs: [] };
    const err = applyTx(pos, tx, cash ? 'ext' : f.flow);
    if (err) { msg.textContent = err; return; }
    if (isNew && !state.portfolio.includes(pos)) state.portfolio.push(pos);
    if (f.note?.trim()) pos.note = f.note.trim();
    ui.pfForm = null; persist(); renderPf(); return;
  }
  if (e.target.id === 'txForm') {
    e.preventDefault(); txReadForm();
    const f = ui.txForm, p = state.portfolio.find(x => x.id === f.pid), msg = $('#txMsg');
    if (!p) { ui.txForm = null; renderPf(); return; }
    const fixed = isCash(p);
    const qty = isCrypto(p) ? numDec(f.qty) : num(f.qty), price = fixed ? 1 : num(f.price), fee = !fixed && f.fee ? num(f.fee) : 0;
    if (!f.date) { msg.textContent = 'Tarih girin.'; return; }
    if (!(qty > 0)) { msg.textContent = 'Miktar sıfırdan büyük bir sayı olmalı.'; return; }
    if (!(price > 0)) { msg.textContent = 'Fiyat sıfırdan büyük bir sayı olmalı.'; return; }
    if (!(fee >= 0)) { msg.textContent = 'Komisyon geçerli bir sayı olmalı.'; return; }
    const tx = { id: pfId(), type: f.type, date: f.date, qty, price, fee };
    if (isCoin(p)) { const e2 = toTl(tx, f.flow, price, fee); if (e2) { msg.textContent = e2; return; } }
    const err = applyTx(p, tx, fixed ? 'ext' : f.flow);
    if (err) { msg.textContent = err; return; }
    ui.txForm = null; persist(); renderPf(); return;
  }
  if (e.target.id !== 'saveForm') return;
  e.preventDefault();
  const name = $('#saveName').value.trim();
  if (!name) return;
  const i = state.saved.findIndex(s => s.name === name);
  const sv = { name, ...screenOf() };
  if (i >= 0) state.saved[i] = sv; else state.saved.push(sv); // aynı ad varsa üzerine yaz
  ui.savingOpen = false; persist(); renderScreener();
});
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => {
  const t = location.hash.slice(4);
  if (location.hash.startsWith('#/h/') && HIST.has(t)) drawCharts(HIST.get(t));
});
/* ============================================================
   Yönlendirme
   ============================================================ */
export let lastScroll = 0;
let prevHash = '#/';
// Menü: Sade profilde Karşılaştır gizli; tarama sade ise adı "Hisse bul"
function navSync() {
  const sade = profile() === 'sade', find = isSimple('tarama');
  document.querySelectorAll('[data-nav="karsilastir"]').forEach(a => { a.hidden = sade; });
  document.querySelectorAll('[data-nav="tarama"]').forEach(a => { const t = [...a.childNodes].findLast(n => n.nodeType === 3); if (t) t.textContent = find ? 'Hisse bul' : 'Tarama'; });
}
navSync(); // veri gelmeden de menü profile göre
// Hisse sayfasındaki "← Geri": hangi sayfadan gelindiyse oraya (doğrudan açıldıysa taramaya)
document.addEventListener('click', e => {
  const a = e.target.closest?.('a[data-back]');
  if (a) { e.preventDefault(); location.hash = prevHash; }
  const g = e.target.closest?.('[data-gopreset]');
  if (g) { state.preset = g.dataset.gopreset; ui.pgroup = undefined; const p = PRESETS.find(x => x.id === g.dataset.gopreset); if (p?.sort) state.sort = { key: p.sort[0], dir: p.sort[1] }; persist(); }
});
export function route() {
  if (!DATA) return;
  const h = location.hash;
  const onScreener = !!view.querySelector('.toolbar');
  if (onScreener) lastScroll = view.querySelector('.tablewrap')?.scrollTop || 0;
  const m = h.match(/^#\/h\/([A-Z0-9]+)$/i);
  const section = m ? 'hisse' : h.startsWith('#/karsilastir') ? 'karsilastir' : h.startsWith('#/aktar') ? 'aktar' : h.startsWith('#/portfoy') ? 'portfoy' : h.startsWith('#/rehber') ? 'rehber' : h.startsWith('#/sinyal') ? 'sinyal' : h.startsWith('#/tarama') ? 'tarama' : 'ana';
  if (section !== 'hisse') prevHash = h || '#/';
  document.querySelectorAll('[data-nav]').forEach(a => a.toggleAttribute('aria-current', a.dataset.nav === section));
  navSync();
  // Görünüm profili: bölüm sade ise düz dilli sayfa (endeks sayfası her zaman ayrıntılı)
  if (m) (isSimple('hisse') && m[1].toUpperCase() !== 'XU100' ? renderStockSimple : renderDetail)(m[1].toUpperCase());
  else if (section === 'karsilastir') renderCompare();
  else if (section === 'aktar') renderTransfer(h.startsWith('#/aktar/') ? h.slice(8) : null);
  else if (section === 'portfoy') renderPf();
  else if (section === 'rehber') renderGuide();
  else if (section === 'sinyal') (isSimple('sinyal') && !h.startsWith('#/sinyal/arsiv') ? renderSignalsSimple : renderSignals)();
  else if (section === 'ana') (isSimple('ana') ? renderHomeSimple : renderHome)();
  else if (isSimple('tarama')) renderScreenerSimple();
  else {
    renderScreener();
    const tw = view.querySelector('.tablewrap');
    if (tw) tw.scrollTop = lastScroll;
    return;
  }
  window.scrollTo(0, 0);
}
window.addEventListener('hashchange', route);
/* Yana kayan satırlarda (sekmeler, hazır taramalar, kartlar) devamı olduğunu sağ kenarı soldurarak göster */
const FADE = '.dtabs, .presets:not(.sub), .today, .controls .seg';
function fadeCheck(el) { el.classList.toggle('fade-r', el.scrollWidth - el.clientWidth - el.scrollLeft > 4); }
function fadeScan() {
  view.querySelectorAll(FADE).forEach(el => {
    if (!el.dataset.fade) { el.dataset.fade = '1'; el.addEventListener('scroll', () => fadeCheck(el), { passive: true }); }
    fadeCheck(el);
  });
}
let fadeT = 0;
new MutationObserver(() => { cancelAnimationFrame(fadeT); fadeT = requestAnimationFrame(fadeScan); }).observe(view, { childList: true, subtree: true });
addEventListener('resize', fadeScan);
(async () => {
  try {
    await loadSummary();
    route();
    if (syncOn()) syncNow();
  } catch (e) {
    view.innerHTML = `<p class="empty">Veri yüklenemedi. GitHub Actions'taki "Veriyi güncelle ve yayınla" iş akışı henüz çalışmamış olabilir.<br>Yerelde denemek için: <code>scripts/dev.sh</code></p>`;
  }
})();
// Uygulama dosyaları güncellenince service worker haber verir; kullanıcı tek dokunuşla yeniler.
if ('serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost')) {
  // Sayfa açıkken yeni service worker devralırsa (yeni sürüm yayınlandı) yenileme uyarısı göster
  const hadController = !!navigator.serviceWorker.controller;
  navigator.serviceWorker.addEventListener('controllerchange', () => { if (hadController) $('#updateBar').hidden = false; });
  navigator.serviceWorker.addEventListener('message', e => {
    if (e.data?.type === 'update') $('#updateBar').hidden = false;
  });
  navigator.serviceWorker.register('sw.js').then(reg => {
    // Yeni bir service worker devreye girdiğinde de uyar
    reg.addEventListener('updatefound', () => {
      const w = reg.installing;
      w?.addEventListener('statechange', () => { if (w.state === 'activated' && hadController) $('#updateBar').hidden = false; }); // ilk kurulumda gösterme
    });
  }).catch(() => {});
}
$('#reloadBtn').addEventListener('click', () => location.reload());
document.addEventListener('click', async e => {
  const b = e.target.closest?.('[data-sync]');
  if (!b) return;
  const act = b.dataset.sync;
  if (act === 'connect') {
    const msg = $('#syncMsg'), token = $('#syncToken').value;
    if (!token.trim()) { msg.className = 'down'; msg.textContent = 'Erişim anahtarını girin.'; return; }
    b.disabled = true; msg.className = 'muted'; msg.textContent = 'Bağlanılıyor…';
    try {
      const r = await syncConnect(token, $('#syncGist').value);
      if (location.hash.startsWith('#/aktar')) renderTransfer();
      if (r === 'created') alertMsg('Bağlandı: özel Gist oluşturuldu ve verileriniz yedeklendi.');
      else if (sync.state === 'idle') alertMsg('Bağlandı: veriler buluttakiyle eşitlendi.');
    } catch (err) { msg.className = 'down'; msg.textContent = err.message; b.disabled = false; }
    return;
  }
  if (act === 'now') { await syncNow(); return; }
  if (act === 'disconnect') { syncDisconnect(); if (location.hash.startsWith('#/aktar')) renderTransfer(); return; }
  if (act === 'keeplocal') { sync.state = 'idle'; await syncNow('local'); return; }
  if (act === 'takeremote') { sync.state = 'idle'; await syncNow('remote'); return; }
});
