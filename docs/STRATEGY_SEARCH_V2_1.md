# Strategy Search v2.1 — veri kapısı değişikliği

Tarih: 2026-11-27. **Hiçbir strateji koşusundan ve hiçbir strateji metriği görülmeden önce** yapıldı. Yalnız `docs/STRATEGY_SEARCH_V2.md` bölüm 2.2'yi (veri kapıları) ve 2.1'deki asgari evren sayısını değiştirir. Aileler, parametreler, dönemler, maliyetler ve seçim protokolü (bölüm 3–8) aynen geçerlidir.

## Neden

İlk indirme (`data/raw/lse_v2_daily/manifest.json`, `tools/lse_daily_fetch.py`) ve ön kayıtlı kapılar:

1. **Sıçrama testi (|log getiri| > 8 × 60 günlük medyan) yanlış tasarlanmıştı.** Bilinen gerçek piyasa olaylarını veri hatası saydı: SPX 2018-02-05 (Volmageddon), Mart 2020 (COVID), BTC/ETH'nin olağan oynaklığı. 28 seriden 5'i kaldı.
2. Ara deneme olarak "ertesi gün ≥ %80 geri dönen sıçrama" testi denendi. Bu da Mart 2020 SPX dönüşlerini ve 2022-11-09 ETH (FTX) düşüşünü hata saydı. Bırakıldı.
3. **Eksik gün kuralı (%3) doğru çalıştı.** XAG, XCU, BCO, NATGAS'ta eksik günler tatil değil; hafta içi dağınık ve kümelenmiş boşluklar. Avrupa endeksleri, platin, mısır, buğday, şeker ve soya geç başlıyor (2021–2026). Bu seriler evren dışı kalır; yerlerine başka seri konmaz.

## Yeni kapılar (v2.1)

- **Kapsama (değişmedi):** 2017-12-01'den önce başlamalı; referans takvime göre eksik gün ≤ %3. Referans takvim, kripto dışı serilerin en az yarısında bar olan hafta içi günlerdir. Kripto için takvim günüdür.
- **OHLC tutarlılığı (yeni, nesnel):** high < low, ya da open/close [low, high] dışında olan barlar toplamın %0,5'ini aşarsa seri çıkarılır.
- **Sıçramalar:** yalnız raporlanır, eleme yapılmaz.
- **Tahvil vadelileri (roll):** her çeyrekte [Şub/May/Ağu/Kas'ın son 3 iş günü, Mar/Haz/Eyl/Ara'nın ilk 3 iş günü] penceresinde en büyük |gece boşluğu| olan gün roll günüdür. O gün yalnız gün içi getiri (close/open − 1) tutulur. Kanıt: 4 vadelide büyük gece boşlukları ilk iş günü civarında, %0,2–0,9 boyunda ve çoğunlukla negatif (taşıma farkı).
- **Asgari evren:** 18 → **15 enstrüman**, en az 5 sınıf.

## Sonuç (2026-11-27, 25 seri indirildi)

Geçen 13 seri: SPX, NDX, RUT, US2Y, US5Y, US10Y, US30Y, EUR_USD, GBP_USD, XAU/USD, WTICO/USD, BTCUSDT, ETHUSDT. USD_JPY, AUD_USD ve USD_CAD henüz yok: LSE günlük satır kotası (12,5 M) doldu, sıfırlanma 00:00 UTC. Bunlar gelince beklenen evren 16 enstrüman / 6 sınıf. **Asgari evren sağlanana kadar strateji koşusu yapılmaz.**

Bilinen etki: metal ve enerji sınıflarında tek enstrüman kalıyor (XAU, WTI). Sınıf başına eşit risk bütçesi nedeniyle her biri portföy riskinin 1/6'sını taşır. Tarım sınıfı yok.
