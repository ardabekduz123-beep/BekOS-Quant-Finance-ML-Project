# v9 — Midday Continuation (MNQ) — ön kayıt, 2026-12-02 (kod ve sonuçtan önce)
Kaynak: Roboquant ücretsiz listesi "MNQ Midday Continuation" (sird), herkese açık açıklama, erişim 2026-12-02. Kodu kullanılmadı.
- Kural: 10:30 ET'de yön = 10:30 öncesi son 5m kapanış − 09:30 açılışı. |hareket| ≥ 0,2 × önceki 20 tam RTH gününün ortalama (yüksek−düşük) aralığı ise 10:30 bar açılışında o yöne gir. Stop = giriş ± 1 × aynı ortalama (stop önce, boşlukta açılış). Çıkış 15:55 (15:50 barının kapanışı). Eksik barlı/erken kapanışlı gün atlanır. Tek konfigürasyon.
- Maliyet: MNQ taraf başı 0,75 $ + 2 tick. Hassasiyet ×2.
- Birincil dönem (satıcı vitrininden önce): 2016-12-05 → 2021-10-31 (NQ verisi 2019-05-03'e kadar, sonra MNQ). Tek koşu. MNQ 2019–2021 başka kurallarla daha önce görüldü.
- Kapı: günlük % getiri Sharpe ≥ 0,50; net > 0; 2017–2021'de en çok 1 negatif yıl. 2021-11 sonrası yalnız bilgi (satıcı örneklemi).
- Geçerse BEM Classic simülasyonu 1/2/3/4 MNQ; sonuçlanmayan başarısız; kullanılabilir: geçme ≥ %70, ihlal ≤ %20, medyan ≤ 120 gün. Geçmezse BEM açılmaz, kural değişmez.
## Sonuç
Tek koşu 2026-12-02 (`experiments/v9_midday.py`, `experiments/results/v9_midday.json`): **GEÇMEDİ** (Sharpe 0,43 < 0,50).
- Birincil 2016-12→2021-10: 642 işlem, Sharpe 0,43, PF 1,11, 1 MNQ +3.624 $, maks. DD −2.084 $; 2017 negatif, diğer tam yıllar pozitif. Maliyet ×2: Sharpe 0,11.
- Satıcı dönemi 2021-11→2026-11 (bilgi): 751 işlem, Sharpe 1,32, PF 1,37, +27.548 $, DD −3.306 $; maliyet ×2 Sharpe 1,20.
- BEM simülasyonu açılmadı. Kural değişmez. Not: NQ 2016–2019 verisinde MNQ maliyeti kullanıldı; düşük fiyat seviyesinde maliyet oransal olarak ağırdır.
