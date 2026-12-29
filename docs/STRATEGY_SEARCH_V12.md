# v12 — Altın gün ortası yükselişi (GC/MGC) — ön kayıt, 2026-12-03 (kod ve sonuçtan önce)
Kaynak (zayıf, hakemsiz): Copenhagen Business School yüksek lisans tezi, 15 Mayıs 2019 (research.cbs.dk/files/59803241/651553_Thesis_Contract_13383.pdf), erişim 2026-12-03, yalnız arama özeti okundu: altın 11:00–14:00 New York saatinde ortalama yükseliyor (yıllık ~+%18,6). Tez verisi 2019 öncesi; 2019-06 → 2026-11 bizim için örneklem dışı.
- Kural (tek konfig): her tam seans günü 11:00 ET 5m barı açılışında long, 13:55 barı kapanışında çık. Stop yok.
- Veri: LSE GOLD 5m (`data/raw/lse_v5_5m/GOLD_5m_2019-05_2026-11.parquet`), 11:00–14:00 arası 36 bar eksiksiz günler.
- Maliyet MGC: taraf başı 0,75 $ + 2 tick (0,10); ×2 hassasiyet.
- Kapı: 2019-06→2026-11 işlem başı net ortalama > 0 ve t ≥ 2,0; 2019-06→2022-12 ve 2023→2026-11 ikisinde de net > 0; maliyet ×2'de net > 0. Tek koşu, kural değişmez.
- Geçerse Midday 1 MNQ ile birleşik BEM Classic / One Only simülasyonu ve korelasyon (bilgi amaçlı).
## Sonuç
Tek koşu 2026-12-03 (`experiments/v12_gold_midday.py`, `experiments/results/v12_gold_midday.json`): **BULUNAMADI**.
- 1.900 işlem, 1 MGC net −12.402 $, işlem başı −6,53 $ (t −2,27), isabet %47, Sharpe −1,06; 2019–2026'nın her yılı negatif. Maliyetsiz bile işlem başı yaklaşık −1 $ (5,5 $ maliyet geri eklenince).
- Tezdeki 11:00–14:00 yükselişi 2019 sonrası veride görülmüyor. Kural değişmez; "tersini yap" denenmez.
