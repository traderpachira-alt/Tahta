# Araştırma betikleri

Sitedeki stratejilerin, piyasa kademesinin ve taramaların arkasındaki deneyler. **Site bu klasörü kullanmaz.** Çalışan kod `scripts/` altındadır. Buradaki betikler yalnızca o koda bakar, hiçbirini değiştirmez.

## Nasıl çalıştırılır

- Betikleri repo kökünden çalıştırın: `python research/mstar.py`. Yollar köke göredir (`scripts`, `research/_veri`).
- Ara veriler (`.pkl`, indirilen arşiv, `veri/` kopyası) `research/_veri/` altına yazılır. Bu klasör repoya girmez (`.gitignore`).
- Önce gereken veriyi indiren betiği çalıştırın: `mum/getdata.py`, `mum/h4data.py`, `reg/getdata*.py`, `dl_*.py`, `ch_load.py`, `tiers_data.py`.
- Gereken paketler: `pandas`, `numpy`, `yfinance` ve `scripts/requirements.txt`.
- Betikler o günkü sorunun cevabı için yazıldı. Bazıları başka bir betiğin ürettiği `.pkl` dosyasını bekler. Hata olursa ilgili veri betiğini çalıştırın.

## Aileler

| Konu | Betikler | Sonuç / sitedeki karşılığı |
|---|---|---|
| Morning Star | `mstar*.py`, `msgrid.py`, `ms_chan.py` | Sitedeki **Morning star** stratejisi. Kademe (tier), eşik ve çıkış seçimleri buradan geldi. `mstar_intl.py` yurt dışı hisselerle sağlama yapar. |
| Donchian / kanal kırılımı | `ch_*.py` | **Donchian Break**. 20 günlük kanal, ATR stopu. Sıkışma (kutu/Bollinger) kırılımı ayrı strateji oldu (**Squeeze Break**). |
| Temettü koşusu | `div_*.py`, `reg/bt8.py` | **Temettü Rallisi**. Hak kullanım öncesi koşu, stop varyantları. |
| FVG geri çekilme | `fvg*.py`, `pb.py` | **FVG Push**. Trend içi geri çekilme ve fiyat boşluğu testi. |
| Piyasa yapısı | `exp6.py`, `exp*.py` | **Structure Break** ve elenen fikirler (düşüşten dönüş, ilk itki, rallileri kaçırma analizi). |
| Göreli güç rotasyonu | `rs_rot*.py`, `rs_dbg.py` | **Göreli güç rotasyonu**. Her ay en güçlü N hisse, eşit ağırlık. |
| Rise Baby | `rise.py`, `rb_engine.py`, `rb_limit.py`, `mum/` | **Rise Baby**. Günlükte çekiç + onay ile 0,5 ATR seçildi. Ayrıntı aşağıda. |
| Piyasa kademesi | `reg/`, `band.py`, `lit*.py` | Sinyaller sayfasındaki 1–5 kademe ve kademeye göre pozisyon boyutu. |
| Tarama testi | `reg/screen_bt.py`, `reg/getfin*.py`, `reg/mkcache.py` | Ay sonu taramaya giren hisselerin sonraki getirisi. |
| Hesap simülasyonu | `acct_tl.py`, `factory*.py`, `pf_sim.py`, `pf2.py`, `combo*.py`, `conc.py`, `cap.py` | Strateji yılları tablosundaki tek hesap (limitli) sonuçlar. Kıyas için rastgele giriş. |
| Erken işaretler | `precursor*.py`, `rank.py`, `feat*.py`, `ignite.py`, `cover*.py`, `gap*.py` | Rallilerden önce görülen ve sinyal anında bilinen özellikler. Ayrı strateji çıkmadı. |
| Çıkış / yeniden giriş | `trail.py`, `reentry.py`, `loss.py`, `re_eval.py`, `stair.py` | İz süren stop ve stop sonrası yeniden giriş denemeleri. |
| Kripto / dış piyasa | `crypto_bt.py`, `run_c20.py`, `run_cb.py`, `run_ext*.py`, `dl_*.py`, `fx_daily.py`, `mum/runx.py`, `mum/getx.py` | Aynı stratejilerin kripto, emtia ve döviz üzerinde denenmesi. Kalıcı bir kenar bulunmadı. |
| Yardımcı / hata ayıklama | `dbg*.py`, `ab.py`, `cmp.py`, `light_cmp.py`, `prof.py`, `winc.py`, `parse_idx.py`, `hi52f.py`, `lab.py`, `dcf.py`, `friend.py`, `base.py`, `ay.py`, `h1.py`, `h4.py`, `sig_bt.py`, `tiers_data.py` | Tek seferlik karşılaştırmalar ve deney düzeneği (`lab.py`). |

## Mum formasyonları ve Rise Baby zaman dilimleri (`mum/`)

- `mum/pat.py`: üç formasyon (yutan boğa, çekiç + onay, içeride mum kırılımı). `mum/run.py`: 2010+ BIST günlük test.
  - Yutan boğa: geçmedi.
  - İçeride mum: zayıf.
  - Çekiç + onay: geçti. Günlükte 0,5 ATR seçildi.
- `mum/run4h.py`: 4 saatlik, 0,8 ATR → işlem başına yaklaşık +0,25R.
- `mum/run1h.py`: 1 saatlik → kullanılabilir kenar yok.
- `mum/runx.py`: kripto 4 saatlik eksi. Emtia vadelileri sıfır civarı.
- Risk: işlem başına %2 risk 877 bin ₺, %1 risk 388 bin ₺ (aynı dönem, aynı başlangıç).
- Veri notu: Yahoo'nun 2010–2015 BIST günlük verisinde Açılış = Kapanış olan çubuklar var. O dönemdeki mum formasyonu sonuçlarına temkinli bakın.
