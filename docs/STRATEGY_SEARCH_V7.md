# Strategy Search v7 — Tokyo fixing / gotobi etkisi, USD/JPY — ön kayıt

Tarih: 2026-12-02. Durum: **ÖN KAYIT** (veri indirilmeden, kod yazılmadan ve sonuç görülmeden önce). Bölüm 1–6 sonuçlardan sonra değişmez; sonuçlar bölüm 7'ye eklenir.

## 1. Amaç ve gerekçe

OCEB rekonstrüksiyonunu tamamlayacak, farklı piyasa ve farklı saatte çalışan, literatüre dayalı bir strateji aramak.

**Kaynaklar** (erişim 2026-12-02):
- Ito, T. ve Yamada, M. (2017). "Puzzles in the Tokyo fixing in the forex market: Order imbalances and bank pricing." *Journal of International Economics* 109, 214–234. doi:10.1016/j.jinteco.2017.09.005. NBER WP 22820.
  - Bulgu: 9:55 JST fixing'inden önce dolar alım ağırlıklı emir akışı öngörülebilir bir fiyat örüntüsü üretiyor.
- Bessho, H., Sugimoto, T. ve Suzuki, T. (2023). "Forex Trading Strategy That Might Be Executed Due to the Popularity of Gotobi Anomaly." arXiv:2301.13204 (hakemsiz).
  - Bulgu: Gotobi günlerinde USD/JPY 9:55'e doğru yükseliyor, sonra düşüyor.
  - Veri: EBS, 2018–2020; spread düşülmüş.
  - Kuralları: H1 long 03:00 → 09:55 JST (PF 1,46, N = 185); H2 short 9:55 → 12:00 JST.
  - Zayıflık: Anlamlılık testi yok.
- **Roboquant'taki "Tokyo Effect"** (6J, 2017–2026, vitrin PF 1,93): kapalı kaynak, satın alınmadı, kuralları bilinmiyor. Yalnızca fikrin pazarda var olduğunun işareti.

**Önceden belirlenen beklenti:** Etki birkaç pip mertebesinde. Maliyetten sonra sıfıra yakın çıkabilir.

## 2. Veri

- **Kaynak:** London Strategic Edge, ücretsiz plan. Sembol `forex/USD_JPY`, 1 dakikalık barlar, 2016-11-30 → 2026-12-01.
- **Kayıt:** SHA-256 ve satır sayısı manifestte tutulur.
- **Bilinmeyen:** Fiyatın bid mi mid mi olduğu. Bu nedenle maliyet ayrı bir varsayım olarak eklenir.
- **Zaman:** JST = UTC+9 (yaz saati yok). Bar zaman damgası barın açılışıdır.

## 3. Kurallar

**Gotobi günü (JST takvim günü D):**
- Ayın 5, 10, 15, 20, 25. günü veya ayın son takvim günü.
- Bu gün Cumartesi, Pazar ya da Japonya resmi tatili ise (Python `holidays.Japan`) önceki iş gününe kayar.
- **Kontrol grubu:** Gotobi olmayan tüm Japon iş günleri.

**Konfigürasyonlar** (3 adet; giriş ve çıkış ilgili 1 dakikalık barın açılış fiyatından):

| Ad | Yön | Giriş (JST) | Çıkış (JST) |
|---|---|---|---|
| G_A | long USD/JPY | D günü 03:00 | D günü 09:55 |
| G_B | long USD/JPY | D günü 09:00 | D günü 09:55 |
| G_C | short USD/JPY | D günü 09:55 | D günü 12:00 |

- **Eksik bar:** Giriş ya da çıkış barı yoksa en yakın sonraki bar (en fazla 5 dakika) kullanılır. Yine yoksa işlem atlanır. (Pazartesi 03:00 JST = Pazar 18:00 UTC, piyasa kapalı; bu durumda G_A atlanır.)
- **Stop ve hedef:** Yok. Yalnız zaman çıkışı (makaledeki gibi).
- **Getiri:** `yön × (çıkış/giriş − 1) − maliyet/giriş`, 1× nominal.
- **Maliyet:** Gidiş-dönüş 0,8 pip (0,008 JPY). Hassasiyet: ×2 (1,6 pip).

## 4. Dönemler

| Dönem | Tarih |
|---|---|
| Eğitim | 2016-12-01 → 2020-12-31 |
| Doğrulama | 2021-01-01 → 2023-06-30 |
| **Test (kilitli, tek sefer, en fazla 2 aday)** | 2023-07-01 → 2026-11-30 |

## 5. Kabul kapıları (işlem başına net getiriler üzerinden)

1. **Eğitim** (hepsi gerekir):
   - Net ortalama > 0 ve t ≥ 2,0. 3 konfigürasyon için kaba Bonferroni payı içerir.
   - Gotobi brüt ortalaması, aynı kuralın kontrol günlerindeki brüt ortalamasından büyük.
   - 2017–2020 takvim yıllarından en fazla 1'i negatif.
2. **Doğrulama:** Net ortalama > 0 ve t ≥ 1,0.
3. **Test:** Net ortalama > 0 ve t ≥ 1,0.
4. **Raporlananlar:**
   - İşlem sayısı, isabet, pip cinsinden ortalama.
   - İşlem başına Sharpe ve yıllıklandırılmış hali (√yıllık işlem sayısı ile).
   - Maliyet ×2 sonucu.
   - Kontrol günleri sonucu.
   - OCEB rekonstrüksiyonu günlük P&L korelasyonu.
5. **Hiçbiri geçmezse:** "Bulunamadı". Saatler, gün tanımı ve maliyet değiştirilmez.
6. **Geçen aday olursa:** OCEB + aday birleşik BEM Classic simülasyonu ayrı bir adımdır, kabul kapısı değildir.
   - **Bilinmeyen:** BEM'in USD/JPY spread'i ve Asya seansında işlem koşulları. Simülasyondan önce resmi sayfadan doğrulanır.

## 6. Kod

- `tools/lse_usdjpy_fetch.py`
- `bekos/gotobi.py`
- `tools/run_v7.py` (kilit dosyası `experiments/results/v7_test.lock`; doğrulama dosyası ve hash eşleşmesi zorunlu)
- `tests/test_gotobi.py`

## 7. Sonuçlar

(Koşulardan sonra eklenecek. Bu satırın üstü değişmez.)

### 7.1 Koşular — 2026-12-02 — **BULUNAMADI** (kilitli testte başarısız)

**Veri**
- `data/raw/lse_v7_usdjpy/USD_JPY_1m_2016-12-02_2026-12-01.parquet`: 3.670.818 satır, sha256 `79fb5452…`.
- **Sapma:** Ücretsiz planın 10 yıllık penceresi indirme günü 2016-12-02'de başladığı için eğitim 2016-12-01 yerine 2016-12-02'de başladı.
- Ayrıca `holidays` paketi `.venv`'e kuruldu.

**Koşu bilgileri**
- Testler: `tests/test_gotobi.py` 7/7 (sentetik veri + takvim kuralları).
- Sonuç dosyaları: `experiments/results/v7_{train_20261202T095943Z, validation_20261202T095953Z, test_20261202T100002Z}.json`.
- Kilit: `v7_test.lock`.

**Sonuçlar** (gidiş-dönüş 0,8 pip net; t işlem başına; kontrol = gotobi olmayan iş günleri, brüt pip)

| Konfig | Eğitim 2016-12–2020 | Doğrulama 2021–2023-06 | **Test 2023-07–2026-11** |
|---|---|---|---|
| G_A long 03:00→09:55 | n 251, +6,3 pip, t 3,03, isabet %65; kontrol −0,9 | n 154, +6,3 pip, t 3,13; kontrol +1,7 | **n 213, +1,3 pip, t 0,17**; maliyet ×2 negatif |
| G_B long 09:00→09:55 | n 286, +3,5 pip, t 3,34; kontrol +0,3 | n 179, +2,7 pip, t 1,47 | **n 243, +0,3 pip, t −0,38** |
| G_C short 09:55→12:00 | n 286, +3,2 pip, t 3,15; kontrol +2,2 | n 179, +2,3 pip, t 1,05 (seçilmedi) | açılmadı |

- **Test yılları (G_A, net getiri):** 2023 (Tem–Ara) −0,11%, 2024 −0,79%, 2025 +0,11%, 2026 +1,38%.
- **OCEB rekonstrüksiyonu ile korelasyon:** Tüm dönemlerde −0,04 ile +0,09 arasında.

**Yorum**
- Etki 2016–2023'te güçlü ve istikrarlıydı. Bu durum Ito & Yamada (2017) ve Bessho vd. (2023) ile tutarlı.
- 2023 ortasından sonra büyük ölçüde kayboldu.
- **Olası açıklamalar (kanıtlanmadı):**
  - Anomalinin yaygınlaşması: Bessho makalesi Ocak 2023'te yayımlandı; Roboquant'ta da aynı fikirle satılan bir strateji var.
  - 2024'te yen oynaklığının ve müdahalelerin artması.
- Ön kayıt gereği saat, gün tanımı ve maliyet değiştirilmez. v7 **"bulunamadı"**.
- Yalnızca 2026'daki toparlanma (+1,4%) bir sonraki ileriye dönük gözlemde izlenebilir. Bu bir kabul kanıtı değildir.
