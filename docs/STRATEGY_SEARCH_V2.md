# Strategy Search v2 — tüm piyasa, günlük, ön kayıt

Tarih: 2026-11-27. Durum: **ÖN KAYIT** (kod yazılmadan, sonuç görülmeden). Bu belgenin 1–8. bölümleri koşulardan sonra değiştirilmez; değişiklik v3 olarak yeni belgeyle yapılır. Sonuçlar 9. bölüme EKLENİR.

v1 (`docs/STRATEGY_SEARCH_V1.md`, MNQ gün içi, 34 konfigürasyon) koşulmadı; bu belge onun yerine geçmez, ayrı bir hipotezdir. Gerekçe: MNQ trend-pullback (2019–2025 PF 0.99), Open Momentum v1 (PF 0.91), Flash ORB (PF 0.78) ve Gold Grid Bot (stopsuz grid, hayatta kalmadı) başarısız oldu. Kullanıcı 2026-11-27'de kapsamı tek enstrüman/tek prop firmadan **tüm piyasaya** genişletti; yer (prop firma, broker, kendi hesap) doğrulamadan sonra seçilir.

## 1. Hipotez ve ekonomik gerekçe

**Birincil hipotez (H1):** Çok varlıklı, volatiliteye göre ölçeklenmiş zaman serisi trend takibi, maliyet sonrası pozitif ve aşırı uyumsuz (overfit olmayan) getiri verir; hisse "al-tut" getirisiyle düşük korelasyonludur.

Kaynaklar (akademik; bu oturumda yeniden okunmadı, iddia düzeyinde):
- Moskowitz, Ooi, Pedersen (2012), "Time Series Momentum", *Journal of Financial Economics* 104(2).
- Hurst, Ooi, Pedersen (2017), "A Century of Evidence on Trend-Following Investing", *Journal of Portfolio Management* 44(1).
- Asness, Moskowitz, Pedersen (2013), "Value and Momentum Everywhere", *Journal of Finance* 68(3).

Önerilen mekanizma: yatırımcıların yeni bilgiye geç tepki vermesi, ardından aşırı tepki; hedge eden üreticilerin/riskten kaçanların prim ödemesi. Kanıt büyük fonların uzun dönem (onlarca yıl) verisinden; **bizim 10 yıllık verimiz bunu tek başına doğrulayamaz**, yalnızca bu veride ve bu maliyetlerle çalışıp çalışmadığını test eder.

**İkincil hipotez (H2):** Varlık sınıfı içinde kesitsel momentum (son 12 ayın kazananlarını al, kaybedenlerini sat) maliyet sonrası pozitiftir.

Kapsam dışı (veri yok veya bu turda değil): taşıma (carry; faiz verisi LSE'de yok), değer (value), gün içi aileler, ML/meta-etiketleme (önce temel strateji gerekir), opsiyonlar, tek hisseler (LSE'de yok).

## 2. Veri

Kaynak: London Strategic Edge v3 API, free plan (10 yıl geçmiş, kişisel kullanım; veri paylaşılmaz, repo'ya konmaz). Erişim/katalog kontrolü 2026-11-27: `futures` 33, `commodities` 18, `forex` 60, `crypto` 56, `indices` 93 sembol; `equities/etfs/bonds/rates` yok (HTTP 404).

Kullanılabilir dönem: ~2016-12 → 2026-11 (free plan sınırı). Günlük bar; zaman damgası ve gün kapanış saati (UTC) ilk indirmede ölçülüp buraya değil, `experiments/results/v2_data_report.json` dosyasına yazılır.

### 2.1 Evren (kilitli, 28 enstrüman, 7 sınıf)

| Sınıf | Seri (LSE market / sembol) |
|---|---|
| Hisse endeksleri (6) | indices: SPX, NDX, RUT, BUK100P, BDE40P, BEZ50P |
| Tahvil (4) | futures: US2Y, US5Y, US10Y, US30Y |
| Döviz (5) | forex: EUR_USD, GBP_USD, USD_JPY, AUD_USD, USD_CAD |
| Metaller (4) | commodities: XAU/USD, XAG/USD, XCU/USD, XPT/USD |
| Enerji (3) | commodities: BCO/USD, WTICO/USD, NATGAS/USD |
| Tarım (4) | commodities: CORN/USD, WHEAT/USD, SOYBN/USD, SUGAR/USD |
| Kripto (2) | crypto: BTCUSDT, ETHUSDT |

Japon endeksi katalogda yok; Asya yerine Euro Stoxx 50 (BEZ50P) alındı. Endekslerde fiyat (P) serisi kullanılır, temettü dahil (N) değil — temettüsüz getiri tutucu taraftır. BUK100P/BDE40P/BEZ50P'nin tam olarak FTSE 100 / DAX 40 / Euro Stoxx 50 olduğu katalog adıyla ilk indirmede doğrulanır; değilse veri kapısında kaydedilir.

Kripto 2 enstrümanla sınırlı: diğer coinlerin geçmişi kısa ve hayatta kalma yanlılığı yüksek. Sınıf risk bütçesinde "kripto" ayrı sınıftır (7 sınıf). Toplam: 6+4+5+4+3+4+2 = **28 enstrüman**.

### 2.2 Veri kapıları (strateji koşusundan ÖNCE, sonuç bakmadan)

1. **Roll/kopukluk kontrolü:** her seride |günlük log getiri| > 8 × (60 günlük kayan medyan mutlak getiri) olan günler listelenir. Vadeli serilerde (tahviller) bu günler roll takvimiyle (Mar/Haz/Eyl/Ara) eşleşirse seri "ham roll" kabul edilir ve **getiriler roll günlerinde sıfırlanarak** (o günün getirisi 0 sayılır) panama-ayarlı seri üretilir. Açıklanamayan kopukluk sayısı > 3 olan seri evrenden çıkarılır; çıkarma kaydedilir.
2. **Kapsama:** 2017-12-01'den önce başlamayan veya iş günlerinin > %3'ü eksik olan seri çıkarılır.
3. **Hash:** her ham Parquet için SHA-256, satır sayısı, ilk/son zaman damgası kaydedilir.
4. En az 5 sınıf ve 18 enstrüman kalmazsa koşu yapılmaz; v3 gerekir.

## 3. Dönem bölünmesi (kilitli)

| Dönem | Tarih | Kullanım |
|---|---|---|
| Isınma | 2016-12 → 2017-11 | Yalnız gösterge/volatilite ısınması; performans sayılmaz |
| Eğitim | 2017-12-01 → 2021-12-31 | Tüm konfigürasyonlar |
| Doğrulama | 2022-01-01 → 2023-12-31 | Yalnız eğitimden geçenler |
| **Test (kilitli)** | 2024-01-01 → veri sonu | **Tek sefer**, en sonda, en fazla 2 aday |

Bulaşma notu: 2024–2026 altın/hisse yükselişi ve 2026 altın düşüşü sohbette görüldü. Bu yüzden test sonucu tek başına karar ölçütü değildir; en az 3 ay ileri (paper) test zorunludur.

## 4. Ortak yürütme kuralları

- Sinyal gün t kapanışında hesaplanır, yalnız ≤ t verisi kullanılır. Pozisyon **t+1 açılışında** değişir (açılış fiyatıyla dolum). Kripto için gün sınırı 00:00 UTC.
- **Volatilite ölçeklemesi:** enstrüman günlük volatilitesi σ = 60 gün EWMA (yalnız geçmiş), yıllığa çevrilir. Enstrüman hedef riski: portföy hedefi **%10 yıllık** / (sınıf sayısı × sınıftaki enstrüman sayısı), yani sınıflar eşit risk bütçesi alır. Enstrüman başına brüt kaldıraç tavanı 4×, portföy brüt tavanı 6×.
- **Ölü bant (buffer):** hedef pozisyon mevcut pozisyondan %10'dan az farklıysa işlem yok (devir hızını düşürmek için).
- **Maliyet (işlem başına, nominal üzerinden, tek yön):** FX 1 bp; hisse endeksi 2 bp; tahvil 1.5 bp; metal 3 bp; enerji 5 bp; tarım 8 bp; kripto 10 bp. Artı **finansman**: CFD tarzı uygulama varsayımıyla tutulan brüt nominalin yıllık %2'si (günlük tahakkuk). Hassasiyet: maliyet ×2 senaryosu da raporlanır; kabul kapıları **temel** maliyetle, ama ×2'de net getiri negatifse aday "kırılgan" işaretlenir.
- Ölçüm para birimi USD; FX çevrimi yok sayılır (tüm seriler USD kote veya getirisi USD'ye eşdeğer kabul edilir; USD_JPY ve USD_CAD için getiri işareti ters çevrilir ki "USD karşısında yabancı para" yönü tutarlı olsun).

## 5. Aileler ve konfigürasyonlar (toplam 11)

### T1 — Zaman serisi momentumu (TSMOM) — 3
- Sinyal = sign(son L günlük getiri), L ∈ {63, 126, 252}. Pozisyon = sinyal × risk hedefi / σ.

### T2 — EWMA kesişimi (sürekli trend) — 3
- Sinyal = (EWMA_hızlı − EWMA_yavaş) / (fiyat × σ_günlük), ±2'de kırpılır, /2 ile ölçeklenir → [−1, 1]. (hızlı, yavaş) ∈ {(16,64), (32,128), (64,256)}.

### T3 — Donchian kırılımı — 2
- N günlük en yüksek kapanış kırılırsa long, en düşük kırılırsa short; N/2 günlük ters kanalda çıkış. N ∈ {50, 100}.

### T4 — Birleşik trend (BİRİNCİL ADAY) — 1
- T1'in 3 + T2'nin 3 konfigürasyonunun sinyallerinin eşit ağırlıklı ortalaması (önceden tanımlı; parametre seçimi yok). H1'in asıl testi budur.

### T5 — Sınıf içi kesitsel momentum (H2) — 2
- Her ay sonu, sınıf içinde son 12 ay getirisi (son 21 gün hariç) sıralanır; ≥ 4 enstrümanlı sınıflarda en iyi 1 long, en kötü 1 short, eşit risk. Kripto ve enerji (< 4) hariç. Varyant: geri bakış ∈ {126, 252} gün.

## 6. Seçim protokolü

Çoklu test: 11 konfigürasyon denenir; **deflated Sharpe ratio** (Bailey & López de Prado, 2014) deneme sayısı N=11 ve konfigürasyonlar arası Sharpe varyansıyla hesaplanır.

1. **Eğitim (tamamı raporlanır):** aday olmak için net yıllık Sharpe ≥ 0.40, maks. düşüş ≤ %25 (%10 hedef volatilitede), yıl bazında en fazla 2 negatif yıl (4 yıldan), ve **eşit riskli long-only karşılaştırmasıyla** günlük getiri korelasyonu ≤ 0.50.
2. **Komşu sağlamlığı:** T1/T2/T3'te parametresi bir adım değişen komşuların en az biri Sharpe ≥ 0.25. T4 parametre içermediği için muaf.
3. **Sınıf dağılımı:** adayın eğitim P&L'inin %60'ından fazlası tek bir sınıftan geliyorsa "yoğun" işaretlenir; T4 dışında yoğun aday elenir.
4. **Doğrulama:** Sharpe ≥ 0.20 ve net > 0; maks. düşüş ≤ %25.
5. **Seçim:** doğrulamayı geçenlerden en fazla 2 aday; T4 geçtiyse o, diğeri doğrulama Sharpe'ına göre farklı aileden.
6. **Test (tek sefer):** kabul = net > 0, Sharpe ≥ 0.20, deflated Sharpe olasılığı (eğitim+doğrulama üzerinde, N=11) ≥ 0.80 raporlanır.
7. **Hiçbiri geçmezse:** "bulunamadı" olarak kaydedilir; eşikler gevşetilmez.

Sonrası (bu ön kaydın kabul kapısı değil): kabul edilen aday için uygulama fizibilitesi (sermaye, min lot/kontrat, hangi yer), ardından ≥ 3 ay paper/demo ileri test. Canlı emir yok; kullanıcı ayrıca yetkilendirmeden hesap bağlantısı yok.

## 7. Raporlanacaklar (her konfigürasyon, her dönem)

Yıllık getiri, volatilite, Sharpe, Sortino, maks. düşüş ve süresi, yıllık devir hızı, maliyet ve finansman payı, takvim yılı getirileri, sınıf bazında P&L katkısı, long-only karşılaştırması ile korelasyon, ×2 maliyet sonucu. Veri hash'leri, kod commit/hash'i, parametreler. Deterministik (seed gerekmez); rastgelelik eklenirse seed kaydedilir.

## 8. Kod planı (yeni dosyalar; mevcut dosyalar değişmez)

```
tools/lse_daily_fetch.py        # 28 seri, günlük, LSE_API_KEY .env'den (yazdırılmaz); ham Parquet + hash
bekos/macro/
  data.py        # yükleme, veri kapıları (2.2), roll sıfırlama, takvim hizalama
  signals.py     # T1–T5; yalnız geçmiş veri
  portfolio.py   # vol ölçekleme, risk bütçesi, ölü bant, kaldıraç tavanları, t+1 açılış dolumu
  costs.py       # sınıf maliyeti + finansman
  report.py      # metrikler, deflated Sharpe, long-only karşılaştırması
tools/run_v2.py                 # --period train|validation|test (test için --unlock)
tests/test_macro.py             # sentetik: ileriye bakmama, t+1 dolum, roll sıfırlama, ölü bant, dönem kilidi
experiments/results/v2_*.json
```

Tahmini iş: veri + kapılar 1 oturum; aileler + portföy + testler 1–2 oturum; koşular ve rapor 1 oturum. LSE çağrısı ~30 (limit: 60/dk), satır sayısı ~28 × 2 600 (limitin çok altında).

## 9. Sonuçlar

(Koşulardan sonra eklenecek. Bu satırın üstü değişmez.)

### 9.1 Eğitim koşusu — 2026-11-27 — SONUÇ: BULUNAMADI

- Değişiklik notu: `docs/STRATEGY_SEARCH_V2_1.md` (veri kapısı; strateji koşusundan önce). Veri: 25 seri LSE, 3 FX (USD_JPY, AUD_USD, USD_CAD) demo broker MT5 demo D1, kullanıcı izniyle salt okuma (`tools/mt5_daily_fx.py`). Hash'ler `experiments/results/v2_train_20261127T131120Z.json` içinde.
- Kod incelemesi: Codex 9 bulgu (3 kritik: roll seçiminde ileriye bakma, kaldıraç tavanı, test kilidi). Hepsi koşudan önce düzeltildi; `tests/test_macro.py` 12/12, tüm paket 69/69. İkinci tur Codex incelemesi kullanım limiti nedeniyle yapılamadı.
- Eğitim evreni (2021-12-31'e kadar veriyle): 17 enstrüman.
- **Hiçbir konfigürasyon eğitim kapılarını geçmedi** (Sharpe ≥ 0,40 + komşu + yoğunlaşma). Ön kayıt gereği doğrulama ve test **açılmadı**.

| Konfig | Net Sharpe | Yıllık net | Maks DD | Brüt Sharpe* | Maliyet sonrası* | Finansman/yıl* |
|---|---|---|---|---|---|---|
| T1_L63 | 0,05 | %0,1 | %6,3 | 0,93 | 0,75 | %3,1 |
| T1_L126 | 0,12 | %0,4 | %7,3 | 0,99 | 0,84 | %3,2 |
| T1_L252 | −0,27 | −%1,3 | %13,5 | 0,50 | 0,42 | %3,1 |
| T2_16_64 | 0,42 | %1,6 | %5,2 | 1,03 | 0,97 | %2,2 |
| T2_32_128 | 0,18 | %0,7 | %5,6 | 0,86 | 0,82 | %2,6 |
| T2_64_256 | −0,18 | −%0,8 | %11,4 | 0,53 | 0,50 | %2,8 |
| T3_N50 | 0,47 | %1,9 | %6,4 | 1,09 | 1,03 | %2,4 |
| T3_N100 | 0,08 | %0,2 | %5,6 | 0,68 | 0,64 | %2,3 |
| T4_blend | 0,22 | %0,8 | %6,1 | 0,88 | 0,79 | %2,1 |
| T5_L126 | −2,49 | −%4,1 | %16,8 | 0,06 | −0,08 | %4,0 |
| T5_L252 | −3,36 | −%5,5 | %21,4 | −0,63 | −0,73 | %4,5 |
| Long-only | 0,26 | %1,1 | %12,1 | | | |

\* Teşhis, karar ölçütü değil: `experiments/v2_train_diagnostics.py` → `experiments/results/v2_train_diagnostics.json`.

Yorum (kanıt / çıkarım ayrımı):
- Kanıt: T1–T4 trend sinyallerinin eğitimde maliyet öncesi Sharpe'ı 0,5–1,1; işlem maliyeti küçük (yılda %0,1–0,8). Net sonucu belirleyen, ön kayıttaki simetrik %2 finansman varsayımı (brüt nominal × %2). Gerçekleşen portföy oynaklığı ~%4 (hedef %10; çeşitlendirme nedeniyle). Gerçekleşen brüt kaldıraç en çok 2,4–3,0× (T5: 4,5×); 6× tavanı hiç bağlamadı.
- Kanıt: T5 kesitsel momentum maliyet öncesi de ~0 ya da negatif → H2 bu veride desteklenmedi.
- Çıkarım: H1'in sinyali var, uygulama biçimi (CFD finansmanı) onu yiyor. Bu bir v3 hipotezidir. v2 kararı değişmez: **bulunamadı**.
- Kısıt: eğitim verisi artık görüldü. Bir sonraki hipotez yalnız el değmemiş doğrulama (2022–2023) ve test (2024→) verisiyle değerlendirilebilir; parametre seçimi eğitim sonuçlarına bakarak yapılmamalı (T3_N50'yi "en iyi" diye seçmek seçim yanlılığı olur).

