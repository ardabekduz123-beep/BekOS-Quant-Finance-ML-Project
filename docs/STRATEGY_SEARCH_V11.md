# v11 — Londra 16:00 fixing sonrası dönüş (forex) — ön kayıt, 2026-12-03 (veri ve sonuçtan önce)
Kaynak: Evans, M.D.D. (2018), "Forex trading and the WMR Fix", J. Banking & Finance 87, 233–247 (MPRA 81583 sürümü okundu). Veri 2004–2013; fixing öncesi ve sonrası fiyat değişimi negatif ilişkili; Tablo 6: ay sonu fixing'inde, önceki h dakikada fiyat düştüyse 16:00'da long (yükseldiyse short), h dakika tut. En güçlü: AUD/USD, USD/CAD, EUR/GBP; EUR/USD, USD/JPY, GBP/USD zayıf/negatif. Yazar dönüşü kısmen 2015 öncesi banka işbirliğine bağlıyor; etkinin sürmesi beklenmez.
- Kural: Londra saatiyle 16:00. Ön değişim = açılış(16:00 barı) − açılış(15:55 barı). Ön değişim < 0 ise long, > 0 ise short, 16:00 barı açılışında; çıkış 16:05 barı açılışı (h = 5). Sıfırsa işlem yok.
- Pariteler: AUD/USD, USD/CAD, EUR/GBP (makalenin en güçlü üç majör/çaprazı; sonuç görülmeden seçildi). LSE 1m, 2016-12-03 → 2026-12-02.
- Konfig 1 (birincil): yalnız ayın son işlem günü. Konfig 2 (ikincil): diğer tüm iş günleri.
- Maliyet: gidiş-dönüş 1,1 pip (BEM komisyonu ~0,6 + varsayılan spread 0,5); ×2 hassasiyet. Makale girişte sıfır maliyet varsaydı; biz varsaymıyoruz.
- Kapı (her konfig ayrı, üç paritenin birleşik işlemleri): ortalama net > 0 ve t ≥ 2,0; maliyet ×2'de ortalama > 0; 2016–2021 ve 2022–2026 alt dönemlerinin ikisinde de ortalama > 0. Tek koşu; kural değişmez.
## Sonuç
Tek koşu 2026-12-03 (`experiments/v11_fix.py`, `experiments/results/v11_fix.json`, veri `data/raw/lse_v11_fx/manifest.json`): **BULUNAMADI**.
- Etki hâlâ var ama maliyetten küçük. Brüt (maliyetsiz): ay sonu 363 işlem +0,79 pip, t 2,89, isabet %58; diğer günler 7.282 işlem +0,32 pip, t 7,06.
- 1,1 pip maliyetle: ay sonu −0,32 pip (t −1,16), diğer günler −0,78 pip (t −17,5). Yalnız AUD/USD ay sonu +0,46 pip (t 1,34), anlamlı değil.
- Kural değişmez; parite ya da süre seçimiyle "kurtarma" yapılmaz.
