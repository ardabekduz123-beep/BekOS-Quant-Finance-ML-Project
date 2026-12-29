# Strategy Search v5 — Noise Area (N2) başka vadeli piyasalarda — ön kayıt

Tarih: 2026-11-29. Durum: **ÖN KAYIT** (veri indirilmeden, sonuç görülmeden). Bölüm 1–6 koşulardan sonra değişmez; sonuçlar bölüm 7'ye eklenir.

## 1. Hipotez

v4'te MNQ'da iki örneklem dışı dönemi geçen N2 kuralı (Noise Area + VWAP takip stopu; `docs/STRATEGY_SEARCH_V4.md`), **hiçbir parametresi değiştirilmeden**, başka likit vadeli piyasalarda da pozitif net getiri üretir. Kaynak beyanı: yazarlar 33 vadelide ortalama Sharpe 0,60 bildiriyor (`docs/LITERATURE_SHORTLIST.md`). Kural bu piyasalarda hiç denenmediği için tüm dönemler kural açısından örneklem dışıdır.

## 2. Evren ve seans saatleri

Seans saatleri Baltussen vd. (2021, *JFE*) Tablo 1'den alınmıştır (ET):

| Kod | LSE sembolü | Seans | Kontrol saatleri (açılış + 30 dk'nın katları, kapanış − 30 dk'ya kadar) |
|---|---|---|---|
| ES | futures/SP500 | 09:30–16:00 | 10:00 … 15:30 |
| RTY | futures/RUSSELL2000 | 09:30–16:00 | 10:00 … 15:30 |
| YM | futures/DOW | 09:30–16:00 | 10:00 … 15:30 |
| GC | futures/GOLD | 08:20–13:30 | 08:50 … 13:00 |
| CL | futures/CRUDEOIL | 09:00–14:30 | 09:30 … 14:00 |
| TY | futures/US10Y | 08:20–15:00 | 08:50 … 14:30 |

- **Veri:** LSE 5m, 2019-05-01 → 2026-11-27. Kişisel kullanım; repo'ya konmaz.
- **Eksik bar:** seans bar sayısı tam olmayan günler işlem dışı.
- **Roll:** seans arası (18:00 ET civarı) yeniden açılış barında `|log(open/önceki close)|`, aynı enstrümanın önceki 60 yeniden açılış boşluğunun medyanının 5 katını aşarsa roll sayılır. Önceki kapanış bu oranla düzeltilir. Tespit sayısı raporlanır.
- **Değişiklik (2026-11-29, veri indirildikten sonra, strateji sonucu görülmeden):** 5× eşiği beklenen roll sayısının 3–5 katını yakaladı (ES 19,7/yıl, beklenen 4). Taranan k değerlerinde yıllık tespit:

  | Kod | Beklenen | k=5 | k=10 | k=20 |
  |---|---|---|---|---|
  | ES | 4 | 19,7 | 8,7 | 4,1 |
  | GC | 6 | 13,0 | 6,6 | 3,8 |
  | CL | 12 | 17,6 | 8,3 | 4,0 |
  | TY | 4 | 5,8 | 2,9 | 1,9 |

  Tek ve ortak eşik **k = 10** seçildi; piyasa başına eşik, veriye uydurma riski nedeniyle reddedildi. Etki yalnız ilgili günün bant tabanında birkaç binde birlik fark.
- **Korelasyon notu:** ES/RTY/YM, MNQ ile yüksek korelasyonlu; bağımsız piyasalar GC, CL, TY.

## 3. Kural (N2, değişmeden)

- **σ:** her kontrol zamanı için son 14 tam seans gününde `|close(t)/open(seans açılışı) − 1|` ortalaması.
- **Bantlar:**
  - `UB = max(open, roll düzeltmeli önceki seans kapanışı) × (1 + σ)`
  - `LB = min(open, roll düzeltmeli önceki seans kapanışı) × (1 − σ)`
- **Giriş:** kapanış UB üstündeyse long, LB altındaysa short.
- **Çıkış:** long için `max(UB, VWAP)`, short için `min(LB, VWAP)` kırılırsa düz pozisyona geçer. Aynı kontrolde yeniden giriş yok. Seans sonunda kapanış. VWAP yalnız seans hacmiyle, tipik fiyat üzerinden.
- **Yürütme:** dolum sonraki bar açılışında, kaldıraç 1×.

## 4. Maliyet

Taraf başına 2 tick kayma + 2,50 $ komisyon / kontrat, fiyata oranlanır.

| Kod | Tick | Değer / puan |
|---|---|---|
| ES | 0,25 | 50 $ |
| RTY | 0,10 | 50 $ |
| YM | 1 | 5 $ |
| GC | 0,10 | 100 $ |
| CL | 0,01 | 1 000 $ |
| TY | 1/64 | 1 000 $ |

Hassasiyet: maliyet ×2.

## 5. Değerlendirme ve kabul

- **Enstrüman başına:** tüm dönem (2019-05 → 2026-11) net Sharpe, yıllık getiri, maks. düşüş, yıllar, maliyet ×2. v4 bölünmesiyle de raporlanır (eğitim 2019-05 → 2022, doğrulama 2023–2024, test 2025→).
- **Portföy:** 6 yeni enstrüman, risk paritesi. Ağırlık `w_i = min(4, 0,01 / σ_i)`; σ_i, enstrümanın son 20 tam seans günlük getirisinin standart sapması (yalnız geçmiş). Ağırlıklar toplam ağırlığa bölünür.
  - İkincil: eşit ağırlık (her biri 1×, ortalama).
  - Ayrıca MNQ N2 (v4) eklenmiş 7'li versiyon raporlanır.
- **Kabul ("etki genelleşiyor"):**
  1. Risk paritesi portföyünün tüm dönem net Sharpe'ı ≥ 0,50,
  2. 6 enstrümandan en az 4'ünde tüm dönem net getiri > 0,
  3. Portföy maliyet ×2'de net getiri > 0.
- Hiçbiri geçmezse "genelleşmiyor" kaydedilir; parametre değiştirilmez. Kuralı başka bir piyasaya göre ayarlamak yasaktır.
- **Deflated Sharpe:** program genelindeki deneme sayısıyla raporlanır (v4: 6, v5: 6 enstrüman + 2 portföy).

## 6. Kod

- `bekos/intramom.py` genelleştirilir: seans saati, kontrol saatleri, tick/maliyet ve roll eşiği parametreli.
- MNQ davranışı değişmeden kalır: v4 sonuçları aynı kodla yeniden üretilmeli ve test edilir.
- `tools/lse_intraday_fetch.py`: 2 parçalı indirme, hash.
- `tools/run_v5.py`: koşucu.
- `tests/test_intramom.py`: yeni testler.

## 7. Sonuçlar

(Koşulardan sonra eklenecek. Bu satırın üstü değişmez.)

### 7.1 Ara sonuç (4/6 enstrüman) — 2026-11-29

- Veri: `tools/lse_intraday_fetch.py` ile SP500, GOLD, CRUDEOIL, US10Y (her biri ~536k 5m bar, 2019-04-30 → 2026-11-27; hash `data/raw/lse_v5_5m/manifest.json`). RUSSELL2000 ve DOW, LSE günlük satır kotası nedeniyle indirilemedi (her sembol ~2,7 M alt 1m satır okuyor).
- Kod: `bekos/noise_multi.py`; MNQ'da v4 N2 ile birebir aynı (`tests/test_noise_multi.py` 3/3, 1 866 gün fark < 1e-12). Koşu: `tools/run_v5.py` → `experiments/results/v5_20261129T203405Z.json`.

| Kod | Tüm dönem Sharpe | Yıllık | Maks. DD | Maliyet ×2 yıllık | Eğitim / Doğrulama / Test Sharpe | Roll |
|---|---|---|---|---|---|---|
| ES | 0,31 | %1,9 | %12,9 | −%3,6 | 0,52 / 0,55 / −0,35 | 66 |
| GC | −0,57 | −%3,7 | %27,4 | −%7,5 | −0,40 / −0,51 / −0,90 | 50 |
| CL | −1,06 | −%19,9 | %84,6 | −%30,9 | −1,10 / −0,48 / −1,75 | 63 |
| TY | −5,63 | −%12,5 | %63,7 | −%23,5 | −4,94 / −5,57 / −7,26 | 22 |
| (MNQ, v4) | 1,05 | %9,2 | %9,0 | %6,2 | 0,82 / 1,81 / 0,97 | 17 |

- **Portföyler (4 yeni enstrüman):** risk paritesi Sharpe −3,07; eşit ağırlık −1,62; MNQ eklenmiş risk paritesi −2,08.
- **Korelasyon:** ES–MNQ 0,69. Diğerleri birbiriyle ve MNQ ile ~0.
- **Teşhis (karar değil), brüt / net Sharpe:**
  - ES 1,14 / 0,31
  - GC 0,06 / −0,57
  - CL −0,30 / −1,06
  - TY 0,03 / −5,65
- **Kanıt:**
  - Emtia ve tahvilde **brüt sinyal yok**; kayıp maliyetten değil, etkinin yokluğundan.
  - ES'te brüt sinyal güçlü, ama ön kayıtlı maliyet (2 tick + 2,5 $; taraf başı %0,012) MNQ varsayımının (%0,006) iki katı ve getirinin ~%75'ini götürüyor.
  - TY'de günlük hareket çok küçük (medyan |günlük getiri| %0,21), maliyet baskın.
- **Çıkarım:** Noise Area etkisi bu veride **hisse endeksine özgü**. Bu, gamma hedge mekanizmasıyla uyumlu: endeks opsiyonu piyasa yapıcıları. Yazarların "33 vadelide ortalama Sharpe 0,60" beyanı bizim 2019–2026 emtia ve tahvil verimizde doğrulanmadı.
- **Karar durumu:** ara. 6/6 gerekli. RTY ve YM (hisse endeksleri) eklense bile en fazla 3/6 pozitif olabilir; kabulün 2. koşulu (≥ 4/6) matematiksel olarak sağlanamaz. Nihai kayıt RTY/YM indirilince yapılacak.

### 7.2 Nihai sonuç (6/6 enstrüman) — 2026-11-30 — GENELLEŞMİYOR

- RUSSELL2000 ve DOW indirildi (535 080 / 535 391 bar). Koşu: `experiments/results/v5_20261130T093221Z.json`.

| Kod | Tüm dönem Sharpe | Yıllık | Maks. DD | Eğitim / Doğrulama / Test | Brüt Sharpe (teşhis) |
|---|---|---|---|---|---|
| ES | 0,31 | %1,9 | %12,9 | 0,52 / 0,55 / −0,35 | 1,14 |
| RTY | −1,31 | −%11,8 | %64,5 | −1,67 / −1,23 / −0,62 | −0,64 |
| YM | −0,28 | −%2,1 | %25,1 | −0,28 / −0,66 / −0,01 | 0,21 |
| GC | −0,57 | −%3,7 | %27,4 | −0,40 / −0,51 / −0,90 | 0,06 |
| CL | −1,06 | −%19,9 | %84,6 | −1,10 / −0,48 / −1,75 | −0,30 |
| TY | −5,63 | −%12,5 | %63,7 | −4,94 / −5,57 / −7,26 | 0,03 |
| (MNQ, v4) | 1,05 | %9,2 | %9,0 | 0,82 / 1,81 / 0,97 | 1,37 |

- **Portföyler:** risk paritesi Sharpe −2,49; eşit ağırlık −1,76; MNQ dahil risk paritesi −1,83.
- **Kabul:** 6'da 1 pozitif (koşul ≥ 4), portföy Sharpe −2,49 (koşul ≥ 0,50) → **"GENELLEŞMİYOR"**. Parametre değiştirilmedi.
- **Kanıt:**
  - Brüt sinyal yalnız Nasdaq-100 (1,37) ve S&P 500'de (1,14) güçlü. Dow'da zayıf (0,21), Russell'da negatif (−0,64). Emtia ve tahvilde yok.
  - Korelasyon ES–MNQ 0,69, YM–ES 0,66, RTY–ES 0,46.
- **Çıkarım (test edilmedi):** etki, opsiyon piyasası en derin olan endekslerde (SPX/NDX, özellikle 0DTE) görülüyor; gamma hedge mekanizmasıyla uyumlu.
- **N2 için anlamı:**
  - Strateji tek bir piyasaya (Nasdaq) bağlı. Çeşitlendirme bu kuralla yapılamaz.
  - MNQ sonucunun bir kısmı piyasaya özgü şans olabilir. Bu, demo ileri testin önemini artırıyor.
  - Yazarların "33 vadelide ortalama Sharpe 0,60" beyanı bizim verimizde doğrulanmadı.

