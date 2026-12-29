# Strategy Search v8 — üç ayaklı seans kırılımı (MNQ, altın, petrol) — ön kayıt

Tarih: 2026-12-02. Durum: ÖN KAYIT (kod ve sonuçtan önce). Bölüm 1–5 sonuçlardan sonra değişmez.

## 1. Amaç ve kaynak
BEM için farklı piyasa ve saatlerde çalışan, gece BEM gün sınırını (22:00 UTC) geçmeyen üç kırılım ayağı. Genel ORB fikri: Zarattini & Aziz, "Can Day Trading Really Be Profitable?" (concretumgroup.com, erişim 2026-12-02); replikasyon değildir. Saatler, stop ve çıkışlar bizim tasarımımız. OCEB kodu, sabitleri, işlem listesi kullanılmadı; yine de OCEB kuralları bu oturumda görüldüğü için tam habersizlik iddia edilmez.

## 2. Veri ve bulaşma
LSE 5m: MNQ, GC, CL (2019-05 → 2026-11; v5 ile aynı dosyalar). Bu dönem v4–v6'da başka kurallarla görüldü; test kilitli ama piyasa davranışı tamamen yeni değildir.

## 3. Kurallar (günde en fazla 1 işlem)
| Ayak | Aralık (ET) | Giriş penceresi | Kapanış |
|---|---|---|---|
| MNQ | 09:30–10:00 | 10:00–12:00 | 16:00 |
| GC | 19:00–02:00 | 02:00–05:00 | 08:00 |
| CL | 09:00–09:30 | 09:30–11:00 | 14:30 |
- Giriş: pencere içinde 5m kapanış aralık dışına çıkarsa bir sonraki barın açılışı. Stop: aralığın karşı ucu; boşlukta bar açılışı; stop önce.
- Varyant T: zaman çıkışı. Varyant R2: hedef 2R (hedefi 1 tick geçmeli). 3 ayak × 2 = 6 konfigürasyon.
- Pencerede eksik bar olan gün atlanır. Risk R = |giriş − stop|; sonuç net R cinsinden, işlemsiz gün 0.
- Maliyet, mikro kontrat: taraf başı 0,75 $ + 2 tick (MNQ 2 $/puan, 0,25; MGC 10 $, 0,10; MCL 100 $, 0,01). Hassasiyet ×2.

## 4. Kapılar (yıllıklandırma √252, tüm geçerli seanslar)
- Eğitim 2019-06-01 → 2022-12-31: Sharpe ≥ 0,50; net > 0; 2020–2022'de en çok 1 negatif yıl.
- Doğrulama 2023–2024: Sharpe ≥ 0,30; net > 0.
- Test 2025-01-01 → veri sonu, tek sefer: ayak başına doğrulama Sharpe'ı en yüksek konfigürasyon; Sharpe ≥ 0,20; net > 0.
- Geçen yoksa "bulunamadı"; saat/stop/eşik değişmez, test açılmaz.

## 5. Birleşim
Testi geçen ayaklar işlem başına eşit 150 / 250 / 400 $ risk ile BEM Classic 50K simülasyonuna girer (kesirli boyut; iyimser basitleştirme). Sonuçlanmayan deneme başarısız sayılır. Kullanılabilir: geçme ≥ %70, ihlal ≤ %20, medyan ≤ 120 gün.

## 6. Sonuçlar
(Koşudan sonra.)

### 6.1 Eğitim — 2026-12-02 — BULUNAMADI
Dosya `experiments/results/v8_train.json`; testler 5/5 (sentetik). İlk koşu sonuç üretmeden tarih indeksi hatasıyla durdu, kural değişmeden düzeltildi.

| Konfig | Sharpe | Net R | PF | Maks. DD (R) | Maliyet ×2 Sharpe | 2019/20/21/22 (R) |
|---|---|---|---|---|---|---|
| MNQ_T | 0,41 | +22,1 | 1,07 | −23,8 | 0,07 | 4,9/−10,0/8,3/18,9 |
| MNQ_R2 | 0,37 | +19,1 | 1,06 | −22,8 | 0,02 | 6,0/−10,9/9,5/14,4 |
| GC_T | −1,85 | −66,1 | 0,71 | −70,5 | −3,13 | dört yıl negatif |
| GC_R2 | −1,75 | −63,0 | 0,72 | −66,9 | −3,01 | dört yıl negatif |
| CL_T | −0,79 | −53,4 | 0,88 | −68,0 | −1,96 | 2,1/−50,4/−9,1/4,0 |
| CL_R2 | −1,05 | −64,3 | 0,86 | −68,4 | −2,34 | −1,0/−51,5/−2,7/−9,1 |

Doğrulama, test ve BEM birleşimi açılmadı. MNQ eşiğe (0,50) yakın ama geçmedi; eşik değiştirilmez. Sonuç bu kurallara özgüdür, genel olarak altın/petrol kırılımı çalışmaz demek değildir.
