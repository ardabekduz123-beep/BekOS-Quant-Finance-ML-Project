# Strategy Search v6 — açılış hareketine karşı işlem (opening fade), MNQ — ön kayıt

Tarih: 2026-11-30. Durum: **ÖN KAYIT** (kod ve sonuçtan önce). Bölüm 1–6 koşulardan sonra değişmez; sonuçlar bölüm 7'ye eklenir.

## 1. Amaç ve gerekçe

Prop kuralları için N2'yi (v4) tamamlayacak, onunla korelasyonsuz ve isabeti daha yüksek bir gün içi strateji aramak. N2 tek başına BEM Classic'te yavaş ya da riskli (`experiments/results/n2_bem_sizing.json`).

- **Fikir kaynağı:** Grant, Wolf, Yu (2005), *J. Banking & Finance* 29(5). ABD endeks vadelilerinde açılıştaki büyük hareketlerden sonra gün içi geri dönüş, 1987–2002. Yazarlar maliyetle anlamlılığın keskin düştüğünü belirtiyor. Kesin kurallar ücretli tam metinde olduğu için **kurallar bizim tasarımımızdır**; makalenin replikasyonu değildir.
- **Önceden belirlenen beklenti:** zayıf ya da maliyet sonrası sıfıra yakın sonuç olası. Bu yüzden konfigürasyon sayısı 4 ile sınırlı.

## 2. Veri ve dönemler

v4 ile aynı: LSE MNQ 5m, roll düzeltmeli önceki RTH kapanışı (`bekos/intramom.load_days`), 78 barlık tam günler.

| Dönem | Tarih |
|---|---|
| Eğitim | 2019-05-06 → 2022-12-31 |
| Doğrulama | 2023-01-01 → 2024-12-31 |
| **Test (kilitli, tek sefer)** | 2025-01-01 → veri sonu |

Bulaşma notu: MNQ'nun tüm dönemi daha önce v4'te kullanıldı; piyasa davranışı biliniyor.

## 3. Kurallar

- **Açılış hareketi:** `m = close(09:45) / close_{t−1} − 1`. close(09:45), 09:40 barının kapanışıdır; `close_{t−1}` roll düzeltmeli önceki RTH kapanışı. Gece boşluğu ve ilk 15 dakika dahildir.
- **Ölçek:** σ_m, önceki 60 tam günün `m` değerlerinin standart sapmasıdır (yalnız geçmiş, en az 40 gün).
- **Giriş:** `|m| ≥ k·σ_m` ise hareketin **tersine** (m > 0 → short, m < 0 → long), 09:45 barının açılışında. Günde en fazla 1 işlem.
- **Stop:** girişten `|m| × giriş fiyatı` kadar ters yönde. Yani açılış hareketi bir kez daha aynı büyüklükte devam ederse çıkılır. Bar içinde stop ve hedef aynı barda ise **önce stop** sayılır. Bar stopun ötesinde açılırsa açılış fiyatından dolar.
- **Çıkış varyantları:**
  - **A — hedef:** hedef `close_{t−1}` (boşluğun tamamen kapanması). Limit dolumu yalnız fiyat hedefi 1 tick (0,25) geçerse sayılır. Hedefe ulaşmazsa 15:55 barının kapanışında çıkış.
  - **B — zaman:** hedef yok, 11:55 barının kapanışında (12:00) çıkış.
- **Parametre ızgarası:** k ∈ {1,0; 1,5} × çıkış ∈ {A, B} = **4 konfigürasyon** (F_k10_A, F_k10_B, F_k15_A, F_k15_B).
- **Boyut:** 1× nominal (öz sermaye yüzdesi olarak getiri, v4 ile aynı).
- **Maliyet:** v4 ile aynı (taraf başı 1,75 $ / MNQ, yüzdeye çevrilir), hedef dolumu dahil. Hassasiyet: ×2.

## 4. Kabul kapıları

1. **Eğitim:**
   - net Sharpe ≥ 0,40, net > 0, maks. DD ≤ %25.
   - 2020–2022'den en fazla 1 negatif yıl.
   - **N2 ile günlük getiri korelasyonu ≤ 0,30** (tamamlayıcılık şartı).
2. **Doğrulama:** net Sharpe ≥ 0,30 ve net > 0.
3. **Test:** en fazla 2 aday, tek sefer; net Sharpe ≥ 0,20 ve net > 0.
4. **Raporlananlar:**
   - Deflated Sharpe (N = 4).
   - İsabet oranı.
   - Maliyet ×2 sonucu.
   - N2 korelasyonu.
   - Kabul edilirse: N2 + aday birleşik BEM Classic simülasyonu (tampon kuralıyla). Bu ayrı bir adımdır, kabul kapısı değildir.
5. **Hiçbiri geçmezse:** "bulunamadı"; eşik ya da k değiştirilmez.

## 5. Kod

- `bekos/openfade.py`
- `tools/run_v6.py` (kilit `experiments/results/v6_test.lock`, doğrulama dosyası ve hash eşleşmesi zorunlu)
- `tests/test_openfade.py`

## 6. Sınırlar

- Kurallar bizim; makaleden doğrulanmış bir parametre yok.
- Tek piyasa (MNQ).
- Bar içi sıra bilinmiyor; muhafazakâr varsayım "önce stop".

## 7. Sonuçlar

(Koşulardan sonra eklenecek. Bu satırın üstü değişmez.)

### 7.1 Eğitim — 2026-11-30 — BULUNAMADI

- Dosya: `experiments/results/v6_train_20261130T093703Z.json`. Testler: `tests/test_openfade.py` 6/6 (sentetik).

| Konfig | Sharpe | Yıllık | Maks. DD | İşlem günü | İsabet | N2 korelasyonu | Yıllar 2019/20/21/22 |
|---|---|---|---|---|---|---|---|
| F_k10_A | −1,19 | −%12,0 | %38,7 | 255 | %42 | −0,29 | −4,2 / −21,9 / −5,9 / −11,1 |
| F_k10_B | −0,74 | −%5,9 | %25,7 | 255 | %40 | −0,26 | −3,2 / −7,6 / −8,4 / −2,2 |
| F_k15_A | −1,05 | −%9,0 | %32,9 | 123 | %39 | −0,20 | −2,4 / −18,7 / −3,5 / −7,5 |
| F_k15_B | −0,37 | −%2,6 | %20,5 | 123 | %37 | −0,18 | −2,5 / −1,1 / −4,6 / −1,4 |

- Kapılar: hiçbiri geçmedi. Tüm konfigürasyonlarda her yıl negatif. Ön kayıt gereği doğrulama ve test **açılmadı**.
- **Kanıt:** 2019–2022 MNQ'da büyük açılış hareketleri ortalamada **tersine dönmüyor, devam ediyor**. İsabet %37–42, kayıp maliyetten değil yönden (maliyet ×2 farkı küçük).
- **Çıkarım:**
  - Grant vd.'nin 1987–2002 bulgusu bu dönemde ve bu piyasada geçerli değil; tersine, momentum baskın. N2'nin çalışmasıyla tutarlı.
  - Negatif N2 korelasyonu (−0,18 / −0,29) beklendiği gibi; ama zarar eden bir stratejiyle çeşitlendirme anlamsız.
- **Sonuç:** v6 "bulunamadı". k ya da çıkış değiştirilmeyecek.

