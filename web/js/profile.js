import { FRESH, persist, state, ui } from './store.js';

/* ============================================================
   Görünüm profilleri: aynı veri, farklı ayrıntı düzeyi
   - Sade: sonuç odaklı, terim yok (R yerine ₺ ve %, skor yerine etiket)
   - Yatırımcı: uzun vade; hisse sayfası ayrıntılı (temel, temettü), sinyaller ve anasayfa sade
   - Trader: bütün ayrıntı (önceki arayüzün aynısı)
   Her bölüm (anasayfa, hisse, sinyaller, tarama, portföy) Ayarlar'dan ayrıca sade ya da detaylı seçilebilir.
   Siteyi önceden kullananlar (cihazda kayıt var) Trader'da açılır; ilk kez açan Sade'de başlar ve anasayfada profil sorulur.
   ============================================================ */
export const MODULES = [['ana', 'Anasayfa'], ['hisse', 'Hisse sayfası'], ['sinyal', 'Sinyaller'], ['tarama', 'Tarama'], ['portfoy', 'Portföy']];
export const PROFILES = {
  sade: { name: 'Sade', who: 'Finans terimleriyle uğraşmadan sonuca bakmak isteyenler',
    what: 'Piyasanın havası, fırsatlar ve portföyün; her hisse için tek bakışta karne. Ayrıntı bir dokunuş uzağında.',
    mods: { ana: 'sade', hisse: 'sade', sinyal: 'sade', tarama: 'sade', portfoy: 'sade' } },
  yatirimci: { name: 'Yatırımcı', who: 'Uzun vadeli, şirketin değerine ve temettüsüne bakanlar',
    what: 'Hisse sayfasında karne ile birlikte değerleme, mali tablolar ve temettü ayrıntısı; anasayfa ve sinyaller sade.',
    mods: { ana: 'sade', hisse: 'detay', sinyal: 'sade', tarama: 'detay', portfoy: 'detay' } },
  trader: { name: 'Trader', who: 'Grafik, gösterge ve strateji ayrıntısıyla çalışanlar',
    what: 'Bütün tablolar, göstergeler, R cinsinden sonuçlar, kurulumlar ve test ayrıntıları.',
    mods: { ana: 'detay', hisse: 'detay', sinyal: 'detay', tarama: 'detay', portfoy: 'detay' } },
};
// İlk kez açan ziyaretçi: Sade, profil sorusu anasayfada bekler
if (FRESH && !state.prefs) state.prefs = { profile: 'sade', asked: false };
const valid = p => (p && PROFILES[p.profile] ? p : null);
export const profile = () => valid(state.prefs)?.profile || 'trader';
export const profileAsked = () => !state.prefs || state.prefs.asked !== false;
// Bölümün görünümü: geçici seçim (bu oturum, "Detaylı görünüm" düğmesi) > Ayarlar'daki bölüm seçimi > profilin varsayılanı
export const modeOf = m => ui.tmpMode?.[m] || state.prefs?.mods?.[m] || PROFILES[profile()].mods[m];
export const isSimple = m => modeOf(m) === 'sade';
export const profileDefault = m => state.prefs?.mods?.[m] || PROFILES[profile()].mods[m];
export function setProfile(p) {
  if (!PROFILES[p]) return;
  state.prefs = { profile: p, asked: true, mods: {} };
  if (p !== 'trader') state.introDone = true; // sade görünümlerde tarama tanıtımına gerek yok
  ui.tmpMode = {};
  persist();
}
export function setModule(m, v) {
  if (!MODULES.some(([k]) => k === m)) return;
  state.prefs = { profile: profile(), asked: true, mods: { ...(state.prefs?.mods || {}) } };
  if (v === 'sade' || v === 'detay') state.prefs.mods[m] = v; else delete state.prefs.mods[m];
  if (ui.tmpMode) delete ui.tmpMode[m];
  persist();
}
// Bu oturumda tek bölümü geçici olarak değiştir (kalıcı ayar değişmez)
export function setTemp(m, v) { ui.tmpMode = { ...(ui.tmpMode || {}) }; if (v) ui.tmpMode[m] = v; else delete ui.tmpMode[m]; }
// Sade görünüme dönüş düğmesi: bölümün kalıcı ayarı sade iken geçici olarak detaylı açıldıysa
export const backToSimpleBtn = m => ui.tmpMode?.[m] === 'detay' && profileDefault(m) === 'sade'
  ? `<button type="button" class="btn sp-back" data-spmode="${m}:">← Sade görünüm</button>` : '';
