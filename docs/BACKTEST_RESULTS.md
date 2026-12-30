# Backtest sonuçları

Tarih: 29 Aralık 2026. Bu sayfa bütün testlerin özetidir. Rakamlar geçmiş veri ve simülasyondur; demo veya canlı sonuç yoktur.

## 1. Güncel planın yıllara göre sonucu

100.000 $ hesap, işlem başına sabit 2.000 $ risk, 1,45 puan makas (fiyata ölçekli), F1, L1 ve 15× kaldıraç tavanı. Kâr yeniden yatırılmaz. FTMO'nun hesap kapatma kuralları bu tabloda yoktur; onlar 2. bölümdedir. T2 yalnız sınavı etkilediği için burada kullanılmaz.

Kâr faktörü = toplam kâr / toplam zarar. 1'in altı zarar demektir.

| Yıl | İşlem | Kazanma | Kâr faktörü | Net $ | OCEB $ | ORB MR $ | En büyük düşüş $ |
|---|---|---|---|---|---|---|---|
| 2011 | 247 | %37,2 | 1,31 | 35.006 | 24.762 | 10.243 | 17.976 |
| 2012 | 241 | %34,4 | 1,15 | 14.909 | 23.422 | −8.513 | 14.246 |
| 2013 | 225 | %35,6 | 1,18 | 16.064 | 15.632 | 432 | 14.425 |
| 2014 | 221 | %38,5 | 1,41 | 37.718 | 51.768 | −14.050 | 10.560 |
| 2015 | 214 | %35,5 | 1,25 | 23.356 | 6.324 | 17.031 | 22.764 |
| 2016 | 205 | %35,6 | 1,30 | 30.643 | 19.545 | 11.098 | 14.260 |
| 2017 | 208 | %32,2 | 1,22 | 17.341 | 24.203 | −6.862 | 13.262 |
| 2018 | 228 | %43,9 | 1,37 | 31.291 | 25.101 | 6.190 | 14.823 |
| 2019 | 221 | %42,1 | 1,53 | 47.929 | 55.676 | −7.746 | 8.765 |
| 2020 | 219 | %53,4 | 1,37 | 31.191 | 17.404 | 13.787 | 12.787 |
| 2021 | 205 | %42,9 | 1,11 | 10.859 | 18.010 | −7.151 | 21.938 |
| 2022 | 219 | %70,3 | 2,00 | 63.318 | 36.866 | 26.452 | 16.483 |
| 2023 | 237 | %43,5 | 1,07 | 7.245 | −1.889 | 9.133 | 21.499 |
| 2024 | 236 | %43,2 | 1,22 | 19.178 | 20.829 | −1.651 | 15.891 |
| 2025 | 228 | %53,9 | 1,64 | 53.819 | 29.540 | 24.280 | 11.456 |
| 2026 | 219 | %63,9 | 1,96 | 67.164 | 52.760 | 14.404 | 12.792 |
| **Toplam** | 3.573 | %44,1 | 1,36 | 507.029 | 419.952 | 87.077 | 27.302 |

- **Her yıl artıda, ama güç eşit dağılmıyor.** 2023'te net yalnız 7.245 $, 2026'da 67.164 $.
- **Kârın çoğu OCEB'den geliyor** (%83). OCEB yalnız 2023'te zarar etti.
- **ORB MR tek başına zayıf:** 16 yılın 6'sında zararda, kâr faktörü 1,13 ve tek başına en büyük düşüşü 33.728 $.
- **En büyük düşüş 27.302 $.** Bu, FTMO'nun 10.000 $ toplam kayıp sınırının çok üstünde. Yani uzun dönemde hesap yakmak beklenen bir durumdur.
- Düşüş, kapanan işlemlerden hesaplandı; işlem açıkken görülen en kötü an daha derin olabilir.
- 2026 sonucu 2 Aralık'ta biter.

Sayılar: [sonuç dosyası](../experiments/results/yearly_book.json). Bunu üreten strateji kodu paylaşılmıyor.

## 2. FTMO 2-Step 100K Swing simülasyonu

2011–2026 günlerinden 10.000 rastgele yol. Risk sınavda %2,5, fonlu hesapta %2.

| Kurulum | Tek sınavı geçme | 12 ay ort. / medyan $ | 12 ayı ≤ 0 bitirme | 24 ay ort. $ | 24 ayda alınan sınav |
|---|---|---|---|---|---|
| Makassız | %65,0 | 19.358 / 17.657 | %8,3 | 46.051 | 3,68 |
| 1,45 puan makasla | %58,9 | 16.237 / 14.192 | %12,3 | 38.773 | 4,13 |
| **Makas ve T2 ile** | **%61,0** | **16.604 / 14.590** | **%10,9** | **39.440** | **4,03** |

Farklı risk kurallarının sayıları: [sonuç dosyası](../experiments/results/challenge_risk_steps.json).

## 3. Yeniden kurulan modeller resmi sonuçlara uyuyor mu?

OCEB ve ORB MR kapalı kaynaklıdır. Modeller görünen test sonuçlarından yeniden kuruldu. 1 NQ, ücret öncesi:

| Strateji, dönem | Resmi $ | Model $ | Fark | Günlük korelasyon |
|---|---|---|---|---|
| OCEB, 2019-01 → 2025-06 | 180.937 | 187.793 | +%3,8 | 0,983 |
| OCEB, 2025-07 → 2026-11 | 135.175 | 138.583 | +%2,5 | 0,996 |
| ORB MR, 2025-07 → 2026-11 | 23.923 | 23.094 | −%3,5 | 0,998 |

Model 2022 ve 2024'te OCEB için %12–16 iyimser. 2011–2018 dönemi resmi sonuçlarla gün gün karşılaştırılmadı.

## 4. Elenen veya plana alınmayan fikirler

Sharpe, getirinin oynaklığa oranıdır; yüksek olması iyidir.

| Fikir | Dönem | Sonuç | Karar |
|---|---|---|---|
| Altında üç ICT/SMC kuralı | 2025-06 → 2026-05 | İşlem başına −0,10 … +0,05 R; birinde 30'dan az işlem | Basit kırılımı geçemedi |
| [Günlük trend, CFD finansmanıyla](STRATEGY_SEARCH_V3.md) | 2024 → 2026-11 | Sharpe 0,23, yıllık %0,70 | Çok zayıf |
| Noise Area (N2), MNQ | 2023–2024 / 2025 → 2026-11 | Sharpe 1,81 / 0,97 | İki dönemi geçti |
| [Aynı N2, eski dönem](N2_OOS_2011_2016.md) | 2011–2016 | Sharpe −0,77 | Rafa kalktı |
| [N2, altı başka piyasa](STRATEGY_SEARCH_V5.md) | 2019 → 2026 | 6 piyasanın 1'i artıda | Genelleşmedi |
| [Açılış hareketine ters işlem](STRATEGY_SEARCH_V6.md) | 2019–2022 | Sharpe −1,19 … −0,37 | Elendi |
| [Tokyo fixing, USD/JPY](STRATEGY_SEARCH_V7.md) | 2023-07 → 2026-11 | Kilitli testi geçemedi | Elendi |
| [Üç ayaklı seans kırılımı](STRATEGY_SEARCH_V8.md) | 2019–2022 | MNQ 0,41 / 0,37; altın ve petrol eksi | Elendi |
| [Gün ortası devam hareketi](STRATEGY_SEARCH_V9.md) | 2016-12 → 2021-10 | Sharpe 0,43 (eşik 0,50) | Elendi |
| [Ay dönümü](STRATEGY_SEARCH_V10.md) | 2016-12 → 2026-11 | +10.619 $, en kötü açık zarar −4.325 $ (1 MNQ) | Prop kurallarına uymuyor |
| [Londra fixing dönüşü](STRATEGY_SEARCH_V11.md) | 2016-12 → 2026-12 | Ay sonu +0,79 pip brüt, −0,32 pip net | Maliyet yiyor |
| [Altında gün ortası yükselişi](STRATEGY_SEARCH_V12.md) | 2019-06 → 2026-11 | −12.402 $ (1 MGC) | Elendi |
| [Gece kayması](STRATEGY_SEARCH_V13.md) | 2016 → 2026 | −494 $ (1 MNQ) | Elendi |
| ONR MR | 2011–2016 | Kâr faktörü 0,98 / 1,03 | Çıkarıldı |
| Sigma Band | 2011–2026 | 12 ay ort. 16.237 → 23.826 $, 2011–2018 kanıtı zayıf | Plana alınmadı |

## 5. Makas ölçümü

Kaynak: FTMO'nun [halka açık fiyat sayfası](https://ftmo.com/en/symbols/), US100.cash. Hesap kullanılmadı.

| Tarih | New York saati | Fiyat sayısı | Makas (puan) |
|---|---|---|---|
| 23 Aralık 2026 | 14:08–14:10 | 114 | hep 1,45 |
| 29 Aralık 2026 | 09:30–09:40 | ölçülmedi | yok |
| 29 Aralık 2026 | 09:40–09:55 dilimleri | 2.953 | hep 1,45 |
| 29 Aralık 2026 | 10:00–10:25 dilimleri | 4.744 | hep 1,45 |
| 30 Aralık 2026 | 09:30 dilimi (yalnız son 33 saniye) | 56 | hep 1,45 |
| 30 Aralık 2026 | **09:35 dilimi (OCEB girişi)** | 714 | **hep 1,45** |
| 30 Aralık 2026 | 09:40–09:55 dilimleri (kesintili) | 911 | hep 1,45 |
| 30 Aralık 2026 | 10:00–10:25 dilimleri | 4.623 | hep 1,45 |

- 29 Aralık'ta kayıt geç başladı. 30 Aralık'ta 09:35 dilimi eksiksiz ölçüldü; 09:40–10:00 arasında ise fiyat akışı toplam yaklaşık 12 dakika kesildi.
- Simülasyonlarda kullanılan makas da 1,45 puan. Ölçülen saatler için bu varsayım değişmedi.
- Makasın hiç değişmemesi, sayfanın sabit makas gösterdiği anlamına gelebilir. Sınav hesabındaki makasla aynı olduğu doğrulanmadı.
- Üç ölçüm de tatil dönemine denk geldi.

Veriler: [29 Aralık](../experiments/results/ftmo_us100_spread_2026-12-29.json), [30 Aralık](../experiments/results/ftmo_us100_spread_2026-12-30.json).

## 6. Bu rakamlar neden iyimser olabilir?

- Stratejiler geçmişe bakılarak seçildi ve çok sayıda fikir denendi.
- Makas, emir kayması ve gecikme gerçek hesapta ölçülmedi. 09:30–09:34 arasındaki makas hiç ölçülmedi.
- Rastgele yollar geçmiş günlerden kuruluyor; geçmişte görülmeyen bir piyasa bunlarda yok.
