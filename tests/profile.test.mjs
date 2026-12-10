// Görünüm profilleri ve hisse karnesi testleri
import { test, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import { setData } from '../web/js/data.js';
import { state, ui } from '../web/js/store.js';
import { isSimple, modeOf, profile, profileAsked, setModule, setProfile, setTemp } from '../web/js/profile.js';
import { karneRows, posRow, sfx } from '../web/js/karne.js';

beforeEach(() => { delete state.prefs; ui.tmpMode = {}; });

test('kaydı olan eski kullanıcı Trader: bütün bölümler detaylı, profil sorulmaz', () => {
  assert.equal(profile(), 'trader');
  assert.equal(profileAsked(), true);
  for (const m of ['ana', 'hisse', 'sinyal', 'tarama']) assert.equal(isSimple(m), false);
});

test('profil varsayılanları ve bölüm bazında seçim', () => {
  setProfile('sade');
  assert.deepEqual(state.prefs, { profile: 'sade', asked: true, mods: {} });
  assert.equal(modeOf('hisse'), 'sade');
  setProfile('yatirimci');
  assert.equal(modeOf('ana'), 'sade'); assert.equal(modeOf('hisse'), 'detay'); assert.equal(modeOf('tarama'), 'detay');
  setModule('ana', 'detay');
  assert.equal(modeOf('ana'), 'detay');
  setModule('ana', '');               // profile göre
  assert.equal(modeOf('ana'), 'sade');
  setProfile('bilinmeyen');           // geçersiz profil yok sayılır
  assert.equal(profile(), 'yatirimci');
});

test('geçici görünüm kalıcı ayarı değiştirmez; profil değişince sıfırlanır', () => {
  setProfile('sade');
  setTemp('hisse', 'detay');
  assert.equal(modeOf('hisse'), 'detay');
  assert.equal(state.prefs.mods.hisse, undefined);
  setTemp('hisse', null);
  assert.equal(modeOf('hisse'), 'sade');
  setTemp('sinyal', 'detay'); setProfile('sade');
  assert.equal(modeOf('sinyal'), 'sade');
});

test('ilk ziyarette sorulmamış profil', () => {
  state.prefs = { profile: 'sade', asked: false };
  assert.equal(profileAsked(), false);
  assert.equal(isSimple('ana'), true);
});

test('sayıdan sonra Türkçe iyelik eki', () => {
  const out = [1, 2, 3, 6, 9, 10, 20, 36, 40, 55, 60, 100].map(n => `${n}'${sfx(n)}`).join(' ');
  assert.equal(out, "1'i 2'si 3'ü 6'sı 9'u 10'u 20'si 36'sı 40'ı 55'i 60'ı 100'ü");
});

test('karne etiketleri mevcut alanlardan', () => {
  setData({ stocks: [] });
  const s = { t: 'AAAA', sector: 'X', last: 100, trend: 'up', chg3m: 0.1, chg1y: 0.3, distHi52: -0.01, distLo52: 0.5, volat: 0.6, atrPct: 0.04,
    valScore: 75, pe: 6, fScore: 8, netMargin: 0.12, finGroup: 'XI_29', divYears5: 5, divCur: 4, divYield: 0.04,
    sig: [{ k: 'x', d: '2026-12-01', e: 95, s: 90 }] };
  const r = Object.fromEntries(karneRows(s).map(([n, l, tone]) => [n, [l, tone]]));
  assert.deepEqual(r['Fiyat eğilimi'], ['Yükselişte', 'pos']);
  assert.deepEqual(r['Fiyat dalgalanması'], ['Hareketli', 'neg']);
  assert.deepEqual(r['Değerleme'], ['Göreli ucuz', 'pos']);
  assert.deepEqual(r['Mali sağlık'], ['Sağlam', 'pos']);
  assert.deepEqual(r['Temettü'], ['Düzenli öder', 'pos']);
  assert.deepEqual(r['Alım sinyali'], ['Var', 'pos']);
  const bank = Object.fromEntries(karneRows({ t: 'B', last: 10, finGroup: 'UFRS', divYears5: 0 }).map(([n, l, tone, txt]) => [n, [l, tone, txt]]));
  assert.equal(bank['Mali sağlık'][1], 'off');
  assert.match(bank['Mali sağlık'][2], /Banka/);
  assert.deepEqual(bank['Temettü'].slice(0, 2), ['Ödemiyor', 'off']);
  assert.deepEqual(bank['Alım sinyali'].slice(0, 2), ['Yok', 'off']);
});

test('karnede pozisyon satırı: portföydeki adet ve kâr/zarar toplanır', () => {
  const s = { t: 'THYAO', last: 300 };
  const keep = state.portfolio;
  state.portfolio = [];
  assert.equal(posRow(s), null);
  state.portfolio = [
    { id: 'a', cat: 'trend', sym: 'THYAO', txs: [{ id: 'x', type: 'buy', date: '2025-01-01', qty: 100, price: 250, fee: 0 }] },
    { id: 'b', cat: 'temettu', sym: 'THYAO', txs: [{ id: 'y', type: 'buy', date: '2025-02-01', qty: 50, price: 280, fee: 0 }, { id: 'z', type: 'sell', date: '2025-03-01', qty: 50, price: 290, fee: 0 }] },
  ];
  const r = posRow(s);
  assert.equal(r[1], 'Kârda'); assert.equal(r[2], 'pos');
  assert.match(r[3], /100 hisse, ortalama maliyet 250,00 ₺/);
  assert.match(r[3], /\+5\.000 ₺ \(\+%20,0\)/);
  state.portfolio = keep;
});
