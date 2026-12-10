/* ============================================================
   Üst arama kutusu: kod veya ada göre öneri listesi
   ============================================================ */
import { BY, DATA } from './data.js';
import { $ } from './dom.js';
import { cls, esc, fmt, norm, suggest } from './util.js';

const input = $('#search'), box = $('#searchSug');
let hits = [], cur = -1;

const close = () => { box.hidden = true; box.innerHTML = ''; hits = []; cur = -1; input.setAttribute('aria-expanded', 'false'); };
const go = t => { location.hash = `#/h/${t}`; input.value = ''; close(); input.blur(); };
const paint = () => {
  box.innerHTML = hits.map((s, i) => `<li role="option" id="sug${i}" data-sug="${s.t}" aria-selected="${i === cur}">
    <b class="code">${s.t}</b><span class="sname">${esc(s.name || '')}</span>
    <span class="num">${fmt.price(s.last)}</span><span class="num ${cls(s.chg1d)}">${fmt.pct(s.chg1d)}</span></li>`).join('');
  box.hidden = !hits.length;
  if (hits.length) { // girişin altına, ekrana sığacak şekilde
    const r = input.getBoundingClientRect(), vw = document.documentElement.clientWidth, w = Math.min(380, vw - 24);
    Object.assign(box.style, { top: `${r.bottom + 4}px`, width: `${w}px`, left: `${Math.max(12, Math.min(r.left, vw - 12 - w))}px` });
  }
  input.setAttribute('aria-expanded', String(!!hits.length));
  if (cur >= 0) input.setAttribute('aria-activedescendant', `sug${cur}`); else input.removeAttribute('aria-activedescendant');
};

input.addEventListener('input', () => {
  if (!DATA) return;
  hits = suggest(DATA.stocks, input.value);
  if ('XU100'.startsWith(norm(input.value).trim()) && input.value.trim().length >= 2) hits.unshift({ t: 'XU100', name: 'BIST 100 endeksi', last: DATA.index?.last, chg1d: DATA.index?.chg1d });
  hits = hits.slice(0, 8); cur = -1; paint();
});
input.addEventListener('keydown', e => {
  if (box.hidden) return;
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    e.preventDefault();
    cur = (cur + (e.key === 'ArrowDown' ? 1 : -1) + hits.length + 1) % (hits.length + 1);
    if (cur === hits.length) cur = -1;
    paint();
  } else if (e.key === 'Escape') close();
});
input.addEventListener('blur', () => setTimeout(close, 150));
// Dokunma: pointerdown, odak kaybolmadan önce seçer
box.addEventListener('pointerdown', e => {
  const li = e.target.closest('[data-sug]');
  if (li) { e.preventDefault(); go(li.dataset.sug); }
});
$('#searchForm').addEventListener('submit', e => {
  e.preventDefault();
  if (!DATA) return;
  if (cur >= 0 && hits[cur]) return go(hits[cur].t);
  const q = norm(input.value).trim();
  if (!q) return;
  const hit = BY.has(q) || q === 'XU100' ? q : suggest(DATA.stocks, q, 1)[0]?.t;
  if (hit) go(hit);
});
