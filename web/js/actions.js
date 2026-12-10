/* ============================================================
   Tıklama eylemleri: her modül kendi düğmelerinin eylemlerini burada kaydeder (data-* adı ya da #id),
   main.js sayfadaki tek dinleyiciyle tıklamayı ilgili eyleme yollar.
   ============================================================ */
const H = new Map();
// onClick({ preset: (v, b, e) => …, '#saveBtn': (v, b, e) => … }) — v: data-* değeri (id eylemlerinde boş)
export function onClick(map) {
  for (const [k, f] of Object.entries(map)) {
    if (H.has(k)) throw new Error(`Eylem iki kez kaydedildi: ${k}`);
    H.set(k, f);
  }
}
// Öğenin id'si, sonra data-* nitelikleri sırayla denenir; ilk eşleşen eylem çalışır
export function dispatchClick(b, e) {
  const byId = b.id && H.get('#' + b.id);
  if (byId) { byId('', b, e); return true; }
  for (const k in b.dataset) {
    const f = H.get(k);
    if (f) { f(b.dataset[k], b, e); return true; }
  }
  return false;
}
export const hasAction = k => H.has(k);
