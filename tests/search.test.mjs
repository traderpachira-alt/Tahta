import { test } from 'node:test';
import assert from 'node:assert/strict';
import { norm, pctF, fmt, suggest } from '../web/js/util.js';

const S = [
  { t: 'THYAO', name: 'Türk Hava Yolları' }, { t: 'TUPRS', name: 'Tüpraş' }, { t: 'TTKOM', name: 'Türk Telekom' },
  { t: 'ISCTR', name: 'İş Bankası (C)' }, { t: 'GARAN', name: 'Garanti BBVA' }, { t: 'AGHOL', name: 'AG Anadolu Grubu Holding' },
];

test('norm: Türkçe harfler sadeleşir', () => {
  assert.equal(norm('türk hava'), 'TURK HAVA');
  assert.equal(norm('iş bankası'), 'IS BANKASI');
  assert.equal(norm('İŞ'), 'IS');
});

test('suggest: kod önce, sonra ad', () => {
  assert.deepEqual(suggest(S, 'tu').map(s => s.t), ['TUPRS', 'THYAO', 'TTKOM']);
  assert.deepEqual(suggest(S, 'türk hava').map(s => s.t), ['THYAO']);
  assert.deepEqual(suggest(S, 'is ban').map(s => s.t), ['ISCTR']);
  assert.deepEqual(suggest(S, 'garanti').map(s => s.t), ['GARAN']);
  assert.deepEqual(suggest(S, 'holding').map(s => s.t), ['AGHOL']);
  assert.deepEqual(suggest(S, '  '), []);
});

test('yüzde biçimi: işaret, %, sayı', () => {
  assert.equal(fmt.pct(0.157), '+%15,7');
  assert.equal(fmt.pct(-0.032), '−%3,2');
  assert.equal(fmt.pct(0), '%0,0');
  assert.equal(fmt.pctPlain(0.4), '%40,0');
  assert.equal(pctF(null), '—');
});
