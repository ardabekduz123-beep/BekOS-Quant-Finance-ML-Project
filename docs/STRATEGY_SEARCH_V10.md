# v10 — Ay dönümü (turn-of-the-month), NQ/MNQ — ön kayıt, 2026-12-03 (kod ve sonuçtan önce)
Kaynak: Lakonishok & Smidt (1988, RFS) ve McConnell & Xu (2008, Financial Analysts Journal): ABD hisse getirisi ayın son işlem gününden sonraki ilk birkaç işlem gününde yoğunlaşıyor. Künyeler bu oturumda yeniden doğrulanmadı; kural literatürdeki standart pencere, parametre seçimi yok.
- Kural (tek konfigürasyon): ayın son tam RTH işlem gününün 15:55 barı açılışında long; yeni ayın 3. tam RTH işlem gününün 15:55 barı kapanışında çık. Stop yok. 1 MNQ. Gece/hafta sonu taşır.
- Maliyet: taraf başı 0,75 $ + 2 tick; ×2 hassasiyet. Veri: LSE NQ 5m 2016-12→2019-05, MNQ 2019-05→2026-11 (vadeli, roll ayın ortasında olduğu için pencereyle çakışması beklenmez; çakışan pencere atlanır).
- Dönemler: A 2016-12→2021-06, B 2021-07→2026-11. Tek koşu.
- Kapı: A ve B'de net > 0; tüm dönemde işlem başı t ≥ 1,5; maliyet ×2'de net > 0. Geçerse Midday 1 MNQ ile BEM Classic ve One Only simülasyonu (bilgi amaçlı; sonuçlanmayan başarısız). Geçmezse kural değişmez.
## Sonuç
Tek koşu 2026-12-03 (`experiments/v10_tom.py`, `experiments/results/v10_tom.json`): kapı **GEÇTİ (kıl payı)**, BEM için **KULLANILAMAZ**.
- Tüm dönem 118 işlem, 1 MNQ +10.619 $, işlem başı t 1,57, isabet %59, PF 1,39; maliyet ×2 +10.206 $.
- A (2016-12→2021-06) t 1,65, +5.198 $, DD −1.015 $. B (2021-07→2026-11) t 0,61, +5.421 $, DD −4.746 $. Etki son dönemde zayıf ve gürültülü.
- En kötü açık zarar −4.325 $ (2024-07-31 → 08-05, yen taşıma çözülmesi); 2026-07-02 bir günde −2.489 $.
- BEM: çok günlük taşımada açık zarar günlük limite sayıldığı için TOM tek başına Classic ve One Only'de neredeyse her başlangıçta ihlal; Midday 1 + TOM 1 One Only 2021-11+ 1 yılda %59 geçme, %40 ihlal. Kullanılabilirlik şartları sağlanmadı. Midday ile korelasyon −0,03.
