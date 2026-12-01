# Tahta veri arşivi

Bu dal yalnızca veri içerir; iş akışı (`.github/workflows/update.yml`, `scripts/archive.py`) her başarılı veri güncellemesinden
sonra yazar. Elle düzenlemeyin.

- `sinyal/kayit.json` — canlı sinyal sicili: her sinyal ilk yayımlandığı hâliyle (`ilk` = yayın zamanı), sonuçlanınca `cikis`.
  Anahtar `strateji|periyot|hisse|sinyal tarihi`. `sonradan: true` = arşiv ilk kez gördüğünde zaten sonuçlanmıştı.
- `sinyal/gunluk/YYYY/YYYY-MM-DD.json.gz` — günün kapanışından sonra açık sinyaller ve hazırlanan kurulumlar.
- `ozet/YYYY/YYYY-MM-DD.json.gz` — günün kapanışından sonra hisse özeti (`cols` + `rows`) ve piyasa göstergeleri.
- `mali/donemler.json.gz` — İş Yatırım çeyreklik mali tablo kalemleri; eski dönemler birikir (kaynak yalnızca son 12 çeyreği verir).
