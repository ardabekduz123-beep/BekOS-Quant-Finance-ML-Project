# A2 — Aday strateji kuralları (ön kayıt)

Durum: 2026-11-12, **sonuçlar görülmeden önce** yazıldı. Değişiklik yalnız yeni tarihli bölümle ve gerekçeyle yapılır; seçim protokolü DECISIONS.md "Strateji seçim protokolü".

Kavram kaynakları: OpenMobius-skill `knowledge_base/concepts` @6b060a5658c0 (yerel, Apache-2.0) — `silver_bullet_strategy.json`, `fair_value_gap.json`, `liquidity_sweep_asia_high_low.json`, `two_stage_smt.json`. Bilgi bankası kavram anlatır; aşağıdaki sayısal eşikler BekOS kararıdır, kaynak iddiası değildir.

## Ortak kurallar (tüm adaylar)

- Veri: MT5 M5 BID barları (`bekos/a1_data.py` çıktısı). Saatler **America/New_York** (DST'li) olarak yazılır, UTC'den dönüştürülür.
- Bilinme anı: bar `i` bilgisi `known_at_utc[i]` (bar kapanışı). Sinyal bar `i`'de oluşursa **giriş bar `i+1` açılışında** (market). Alış = bid açılış + spread; satış = bid açılış.
- **FVG (3 mum, bar `i` üçüncü mum):** yükseliş: `low[i] > high[i-2]`; düşüş: `high[i] < low[i-2]`. Boyut = boşluk genişliği ($). Orta mum yönü FVG yönüyle aynı olmalı (yükselişte `close[i-1] > open[i-1]`).
- Stop: sweep uç noktasının 0.20 $ ötesi. Stop mesafesi < 1.00 $ ise işlem yok (spread gürültüsü).
- Çıkış: alış pozisyonu bid ile, satış ask (= bid + bar spread) ile kontrol edilir. Bar içinde hem stop hem hedef değerse **stop** sayılır. Stop gap ile aşılırsa dolum = bar açılışı (daha kötü olan).
- Gün sonu: açık pozisyon NY 15:55 bar açılışında kapatılır. Strateji başına günde en fazla 1 işlem; aynı anda tek pozisyon.
- Lot, maliyet ve tüm ret kararları `bekos/risk.py` (FundedNext profili + onaylı tampon). Komisyon iki yönlü %0.0016 × nominal.
- Hedef R çarpanı = (hedef − giriş) / (giriş − stop). Hedef seviyesi R'den önce gelirse o seviye kullanılır (adaya göre).

## 1. Silver Bullet (SB)

- Aralık: NY 09:00–09:55 barlarının en yüksek/düşük değeri (R_high, R_low).
- Pencere: NY 10:00–10:55.
- Yükseliş: pencerede bir bar `low < R_low` (sweep); ardından pencere içinde kapanan yükseliş FVG'si, FVG barının kapanışı `> R_low`. Stop = sweep sonrası en düşük − 0.20. Hedef = R_high. Hedef/risk < 1.5 ise işlem yok.
- Düşüş: simetrik (`high > R_high`, düşüş FVG, kapanış `< R_high`, hedef R_low).
- **Izgara:** asgari FVG boyutu ∈ {0.50, 1.00, 2.00} $.

## 2. Asya aralığı sweep + FVG (AS)

- Asya aralığı: NY 20:00 (önceki gün) – 23:55.
- Pencere (Londra): NY 02:00–04:55.
- Yükseliş: pencerede `low < Asia_low`; ardından yükseliş FVG'si (asgari 1.00 $), FVG barı kapanışı `> Asia_low`. Stop = sweep sonrası en düşük − 0.20. Hedef = giriş + k·risk.
- Düşüş simetrik.
- **Izgara:** k ∈ {1.5, 2.0, 3.0}.

## 3. Altın/gümüş SMT + FVG (SMT)

- İki sembol: XAUUSD (işlem), XAGUSD (teyit). Her ikisi için aynı Asya aralığı (NY 20:00–23:55).
- Pencere: NY 02:00–10:55.
- Yükseliş SMT: XAU `low < XAU_Asia_low` iken aynı bar zamanına kadar XAG `low ≥ XAG_Asia_low` (gümüş süpürmedi). Ardından en fazla 6 bar içinde XAU yükseliş FVG'si (asgari 1.00 $). Stop = XAU sweep sonrası en düşük − 0.20. Hedef = giriş + k·risk.
- Düşüş simetrik (XAU üstü süpürür, XAG süpürmez).
- Barlar `ts_utc` ile eşlenir; XAG barı yoksa o bar için sinyal yok.
- Not: bilgi bankasındaki "two-stage SMT" daha karmaşıktır; burada tek aşamalı basit sürüm test edilir.
- **Izgara:** k ∈ {1.5, 2.0, 3.0}.

## 4. Referans: açılış aralığı kırılımı (ORB, ICT değil)

- Aralık: NY 08:00–08:25 (6 bar).
- Pencere: NY 08:30–10:55.
- Yükseliş: ilk bar kapanışı `> aralık_yüksek` → sonraki bar açılışında alış. Stop = aralık orta noktası. Hedef = giriş + k·risk.
- Düşüş simetrik.
- **Izgara:** k ∈ {1.5, 2.0, 3.0}.

## FundedNext simülasyonu

- Her **pazartesi 00:00 UTC** yeni 10K challenge başlar (dönem içindeki her hafta).
- Bar içi en kötü equity (alışta bar low, satışta bar high + spread) ile firma limitleri ölçülür: günlük %4 (gün başı max(bakiye, equity) referansı), toplam %8 statik. Gün sınırı UTC 00:00 (FundedNext reset saati bilinmiyor).
- Başarı: Faz-1 +%8 ve en az 2 işlem günü, firma ihlali olmadan. Tampon durması (%3 gün / %6 toplam) o gün/challenge için işlem açmayı durdurur; firma ihlali = başarısız.
- Sonuç: başarı oranı, ihlal oranı, başarıya kadar medyan gün, açık kalan (sonuçsuz) oran.

## Ek ön kayıt — 2026-11-12 (geliştirme sonuçları görüldükten SONRA, test hâlâ kilitli)

Durum: İlk geliştirme koşusunda (12 aday×parametre) hiçbir ICT adayı ORB'yi geçmedi. Kullanıcı B seçeneğini seçti: test saklanır, filtre katmanları eklenir. **Geliştirme verisi yeniden kullanıldığı için aşırı uyum riski artar**; bu nedenle filtreler ızgarasız, tek tanımlıdır ve denenen toplam varyant sayısı raporlanır (ilk koşu 12 + bu bölüm).

Filtreler yalnız şu dört taban üzerinde değerlendirilir (ilk koşuda en iyi komşuluk): ORB k=2.0, ORB k=1.5, SMT k=3.0, AS k=3.0.

### F1 — Üst zaman dilimi trend filtresi (HTF)
- H1 barları M5'ten kurulur (UTC saat başı; bir H1 barı ancak tüm 12 M5 barı kapandıktan sonra bilinir).
- Sinyal barı `i` için yalnız `known_at_utc ≤ known_at_utc[i]` olan **tamamlanmış** H1 barları kullanılır.
- EMA(50) H1 kapanışları üzerinde. Alış yalnız son tamamlanmış H1 kapanışı > EMA50 ise; satış yalnız < EMA50 ise. EMA için en az 50 tamamlanmış H1 barı yoksa sinyal yok.

### F2 — Kronos yön filtresi
- Model: NeoQuasar/Kronos-small + Kronos-Tokenizer-base (HuggingFace, yalnız ağırlık indirme; Comet kapalı; fine-tune yok).
- Girdi: sinyal barı `i` dahil son 400 M5 bar (open, high, low, close, tick_volume→volume; amount yok → 0). Gelecek bar kullanılmaz.
- Tahmin: `pred_len=12` (1 saat), `T=1.0`, `top_p=0.9`, `sample_count=5`, torch seed 42.
- Kural: tahmin edilen 12 kapanışın ortalaması > `close[i]` ise yalnız alış; < ise yalnız satış.
- Tahminler sinyal başına önceden hesaplanıp dosyaya yazılır (girdi hash'i ile); backtest yalnız okur.

- Ek (2026-11-17, F2 sonuçları görülmeden): Sinyalden önce 400 bar yoksa tahmin üretilmez ve F2 sinyali reddeder (F1'in <50 saat kuralıyla aynı muhafazakâr davranış). Dev döneminde etkilenen: 1 sinyal (2025-06-18 12:30 UTC).

### F3 — F1 ve F2 birlikte (ikisi de onaylarsa işlem).

Değerlendirme ölçütleri ve min lot duyarlılığı (0.05 ve 0.01) ilk koşuyla aynı. "Tıkanmış" challenge = dönem sonunda bakiye < başlangıç ve ≤ 9 500 $.
