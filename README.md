# Tahta veri arşivi

Bu dal yalnızca veri içerir; iş akışı (`.github/workflows/update.yml`, `scripts/archive.py`) her başarılı veri güncellemesinden
sonra yazar. Elle düzenlemeyin.

- `sinyal/kayit.json` — canlı sinyal sicili: her sinyal ilk yayımlandığı hâliyle (`ilk` = yayın zamanı), sonuçlanınca `cikis`.
  Anahtar `strateji|periyot|hisse|sinyal tarihi`. `sonradan: true` = arşiv ilk kez gördüğünde zaten sonuçlanmıştı.
- `sinyal/gunluk/YYYY/YYYY-MM-DD.json.gz` — günün kapanışından sonra açık sinyaller ve hazırlanan kurulumlar.
- `ozet/YYYY/YYYY-MM-DD.json.gz` — günün kapanışından sonra hisse özeti (`cols` + `rows`) ve piyasa göstergeleri.
- `mali/donemler.json.gz` — İş Yatırım çeyreklik mali tablo kalemleri; eski dönemler birikir (kaynak yalnızca son 12 çeyreği verir).
- `fiyat/gunluk/` — günlük fiyatlar (`t,d,o,h,l,c,v,div,split`), Yahoo'dan indirildiği hâliyle: fiyatlar bölünmelere göre
  düzeltilmiş, temettüye göre düzeltilmemiş; Tahta'nın %11 kuralıyla yaptığı bedelsiz düzeltmesi uygulanmamış. 2010'dan beri.
- `fiyat/saatlik/` — saatlik çubuklar (`t,z,o,h,l,c,v`; `z` = TSİ saat, çubuğun başlangıcı), 4 saatlik sinyallerdeki likit
  hisseler, düzeltilmemiş. Yahoo yalnızca son 730 günü verir; öncesi yalnızca burada kalır.
  Her iki klasörde: biten ay `YYYY/YYYY-AA.csv.gz` (bir kez yazılır, değişmez), içinde bulunulan ayın günleri
  `YYYY/YYYY-AA/YYYY-AA-GG.csv.gz`. Okumak için `scripts/archive.py` içindeki `load_prices`.
  Not: biten aylar yazıldıkları hâliyle kalır; sonradan bir bölünme olursa Yahoo eski fiyatları geriye doğru düzeltir ama
  arşivdeki eski aylar düzeltilmez (`split` sütunu olayı gösterir).
- `onbellek/temettuhisseleri.json.gz` — temettü geçmişi (hisse → [tarih, net]); önbellek silinirse buradan geri yüklenir.
