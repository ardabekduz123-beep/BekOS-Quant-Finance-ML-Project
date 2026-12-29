# v13 — Gece kayması (overnight drift), NQ/MNQ — ön kayıt, 2026-12-03 (kod ve sonuçtan önce)
Kaynak: Boyarchenko, Larsen, Whelan, "The Overnight Drift", Review of Financial Studies 36(9), 2023, 3502–3547 (NY Fed SR 917): ABD hisse vadelilerinde getiri 02:00–03:00 ET'de (Avrupa açılışı) yoğun; satış günlerinden sonra belirgin, yükseliş günlerinden sonra zayıf. NY Fed Liberty Street, Temmuz 2026: 2021–25'te Avrupa açılışında getiri düz, NQ ve YM'de de. Beklenti: son dönemde zayıf.
- Konfig A (birincil): önceki tam RTH gününün getirisi (16:00 kapanış / 09:30 açılış − 1) < 0 ise ertesi sabah 02:00 ET 5m barı açılışında long, 02:55 barı kapanışında çık.
- Konfig B (bilgi): koşulsuz, her gün aynı pencere.
- Veri: LSE NQ 5m 2016-12→2019-05, MNQ 2019-05→2026-11. 02:00–03:00 arasında 12 bar eksiksiz günler; pazartesi sabahı önceki gün cuma RTH.
- Maliyet 1 MNQ: taraf başı 0,75 $ + 2 tick; ×2 hassasiyet.
- Kapı (A): 2016-12→2020 ve 2021→2026-11 ikisinde de net > 0; tüm dönem işlem başı t ≥ 2; maliyet ×2'de net > 0. Tek koşu, kural değişmez.
- Geçerse OCEB (resmi deneme) + Midday ile BEM simülasyonu (bilgi amaçlı).
## Sonuç
Tek koşu 2026-12-03 (`experiments/v13_overnight.py`, `experiments/results/v13_overnight.json`): **BULUNAMADI**.
- A (satış günü sonrası): 1.163 işlem, 1 MNQ net −494 $, işlem başı t −0,24; brüt ortalama +3,08 $ (maliyetin ~1,75 $ üstünde ama gürültü içinde). 2016–2020 −1.114 $, 2021–2026 +620 $ (yalnız 2026 +1.854 $). Maliyet ×2: −4.564 $.
- B (koşulsuz): −3.408 $, t −1,26.
- Not: 2016–2019 NQ verisinde gece barları seyrek/sabit olabilir; isabetin düşük olması (%40) maliyetle sıfır hareketli günlerden olabilir. NY Fed'in 2021–25 düzleşme bulgusuyla tutarlı. Kural değişmez.
