# Strategy Search v3 — CFD trend, gerçekçi finansman — ön kayıt

Tarih: 2026-11-27. Durum: **ÖN KAYIT** (doğrulama ve test verisi görülmeden). Bölüm 1–6 koşulardan sonra değişmez; sonuçlar bölüm 7'ye eklenir.

## 1. Neden v3

v2 (`docs/STRATEGY_SEARCH_V2.md` §9.1) eğitimde "bulunamadı" ile kapandı. Teşhis: trend sinyallerinin brüt Sharpe'ı 0,5–1,1. Sonucu sıfırlayan, her pozisyona simetrik uygulanan yıllık %2 finansman varsayımıydı. Kullanıcı 2026-11-27'de uygulama biçimi olarak **CFD'yi korumayı** seçti ve broker swap verisi yerine kaynaklı sabit oranlar istedi (MT5 okuması yok).

Bilinen bulaşma: eğitim dönemi (2017-12 → 2021) v2'de görüldü. Bu yüzden v3'te **parametre seçimi yoktur**. Tek aday, v2'de önceden "birincil" olarak tanımlanmış **T4_blend**'dir (T1 L∈{63,126,252} + T2 {(16,64),(32,128),(64,256)} sinyal ortalaması). Karar yalnız el değmemiş **doğrulama (2022–2023)** ve **test (2024 → veri sonu)** ile verilir. Eğitim ve diğer 10 konfigürasyon bilgi amaçlı raporlanır.

## 2. Değişmeyenler (v2 + v2.1)

Evren ve veri kapıları (`STRATEGY_SEARCH_V2_1.md`, dönem sonuna kadarki veriyle), sinyaller, volatilite hedefi (%10 / sınıf × enstrüman), kaldıraç tavanları (4× / 6×), ölü bant, sonraki bar açılışında dolum, dönem sınırları, işlem maliyeti bp'leri. Tek fark: tahvil maliyeti, vadeli tabanlı CFD'nin geniş spread'i nedeniyle 1,5 → **3,0 bp**.

## 3. Finansman modeli (yalnız bu değişir)

Kaynak: IG International, "Overnight funding", erişim 2026-11-27, https://www.ig.com/en/learn-to-trade/overnight-funding:
- Nakit CFD'lerde ücret, yönetim ücreti artı/eksi ilgili bankalar arası faizdir.
- Örnek formül `(3,5% ± SOFR) ÷ 360`; ABD piyasalarında 360 gün böleni kullanılır.
- Vadeli tabanlı ürünlerde finansman yoktur, spread daha geniştir.
- FX ve spot metallerde tom-next + küçük yönetim ücreti uygulanır.

Kripto için kaynak: IG UK kripto CFD ürün sayfası (arama özeti, 2026-11-27). Yönetim ücreti BTC/ETH için yılda %10'dur ve long ve short ikisi de öder. IG'nin farklı bölge sayfaları farklı oran veriyor (%10–20); %10 alt uç olarak alındı. Bu bir belirsizliktir.

Faizler: FRED, erişim 2026-11-27, `data/raw/fred/manifest.json` (SHA-256 kayıtlı):
- USD için DFF (efektif fed funds; SOFR'a vekil, fark birkaç bp, günlük).
- EUR, GBP, JPY, AUD, CAD için OECD kısa faiz `IRSTCI01{EZ,GB,JP,AU,CA}M156N` (aylık, ileri doldurulur). EZ serisi 2026-01'de bitiyor; sonrası ileri doldurulur.

Günlük finansman maliyeti, bir önceki bardan bu yana geçen takvim günü × tutulan ağırlık h ile hesaplanır. b = USD faizi, A = yönetim ücreti, D = gün böleni.

| Sınıf | Long (h>0) maliyeti / yıl | Short (h<0) maliyeti / yıl | D |
|---|---|---|---|
| Hisse endeksi (SPX, NDX, RUT) | b + %3,5 | %3,5 − b (negatifse kazanç) | 360 |
| Enerji (WTI nakit CFD) | b + %3,5 | %3,5 − b | 360 |
| Altın (spot) | b + %1,0 | %1,0 − b | 360 |
| FX (yabancı para long) | (b − r_f) + %1,0 | (r_f − b) + %1,0 | 360 |
| Tahvil (vadeli tabanlı CFD) | 0 | 0 | — |
| Kripto (BTC, ETH) | b + %10 | %10 | 365 |

- **FX:** "long", USD karşısında yabancı para long demektir (USD_JPY ve USD_CAD ters çevrildiği için 5 paritede de böyle).
- **FX ve altın yönetim ücreti %1,0:** IG UAE sayfasında görülen FX ücretidir; altın için de aynı alındı (varsayım).
- **Tahvil roll maliyeti:** her roll gününde 2 × 3,0 bp × |h| (eski kontratı kapat, yenisini aç).

Hassasiyet raporu (karar ölçütü değil): yönetim ücretleri × 1,5 ile tekrar.

## 4. Kabul kapıları (tek aday T4_blend)

1. **Doğrulama (2022–2023):** net Sharpe ≥ 0,20, yıllık net > 0, maks. düşüş ≤ %25. Geçmezse v3 "bulunamadı"; test açılmaz.
2. **Test (2024 → veri sonu, tek sefer):** net Sharpe ≥ 0,20 ve yıllık net > 0.
3. **Raporlananlar:**
   - Eğitim+doğrulama dönemi üzerinde deflated Sharpe. Deneme sayısı N = 12: v2'nin 11'i + v3'ün 1'i. Deneme Sharpe dağılımı v3 maliyetleriyle 11 konfigürasyondan hesaplanır.
   - Ücret × 1,5 sonucu.
   - Long-only karşılaştırması.
   - OCEB ölçütü (2025-07-02 → 2026-11-19 çakışan dönemde, iş günü Sharpe'ı), yalnız karşılaştırma.
4. **Kabul edilirse sonrası:** en az 3 ay demo ileri test; canlı emir yok.

## 5. Uygulama

- `bekos/macro/financing.py`: faiz yükleme ve sınıf bazında günlük finansman.
- `portfolio.execute(..., fin=...)`: finansman modeli parametresi. Varsayılan v2 davranışıdır; v2 sonuçları yeniden üretilebilir kalır.
- `tools/run_v3.py`: v2 koşucusunun kilit mantığını izler. Test kilidi `experiments/results/v3_test.lock`; doğrulama dosyası ve kod/veri hash eşleşmesi zorunlu.
- Testler: finansman işaretleri ve gün sayısı, FX taşıma yönü, tahvil roll maliyeti, kilit.
- Doğrulama koşusundan önce Codex ikinci tur incelemesi (köprü) beklenir.

## 6. Sınırlar

- Finansman oranları tek bir broker'ın (IG) kamuya açık formülünden alındı. Kullanıcının broker'ı (demo broker) farklı olabilir ve demo broker'da kripto yok.
- OECD aylık faizleri günlük tom-next'in yaklaşığıdır.
- Altın kira oranı yok sayıldı.
- WTI nakit CFD'nin vadeli eğrisinden (contango) gelen örtük maliyet modellenmedi.

## 7. Sonuçlar

(Koşulardan sonra eklenecek. Bu satırın üstü değişmez.)

### 7.1 Doğrulama — 2026-11-27 — GEÇTİ (zayıf kanıt)

- Sapma: §5'teki "doğrulamadan önce Codex ikinci tur" adımı, kullanıcının açık talimatıyla ("Run validation now") atlandı. Codex incelemesi test koşusundan önce yapılacak (kullanıcı kararı).
- Dosya: `experiments/results/v3_validation_20261127T132631Z.json`.
- T4_blend 2022–2023 (doğrulama dönemi sonuna kadarki veriyle evren):

| Metrik | Değer |
|---|---|
| Net Sharpe | 0,262 (kapı ≥ 0,20 ✔) |
| Yıllık net | %0,95 (> 0 ✔) |
| Maks. düşüş | %7,0 (≤ %25 ✔) |
| Yıllar | 2022 +%5,6; 2023 −%3,5 |
| Long-only korelasyonu | −0,49 (long-only Sharpe −0,64) |
| Maliyet ×2 | Sharpe 0,18; yıllık %0,61 (kırılgan değil) |
| Admin ücreti ×1,5 | Sharpe 0,18; yıllık %0,61 |
| Gerçekleşen brüt kaldıraç | en çok 1,04× |
| Sınıf P&L | tahvil +3,2%, FX +1,0%, hisse −1,1%, altın −0,7%, kripto −0,3% |

- Deflated Sharpe (eğitim+doğrulama, 11 v3 konfigürasyonunun Sharpe dağılımıyla): **0,13**. Seçilmiş en iyi konfigürasyonun şans eseri bu kadar iyi görünme olasılığı yüksek. Not: hesapta 11 deneme kullanıldı; ön kayıttaki N=12 yalnız raporlandı (`n_trials_preregistered`).
- Yorum: kapılar geçildi, ama kanıt zayıf. 2022 kârı büyük ölçüde tahvil short'larından (faiz artışı), 2023 zarar. Getiri ölçeği küçük (gerçekleşen oynaklık ~%4).
- Test: kullanıcı kararıyla Codex ikinci turundan sonra, tek sefer.

### 7.2 Test (tek sefer) — 2026-11-27 — ÖN KAYIT KAPISINI GEÇTİ, PRATİKTE ZAYIF

- Sapma: Codex ikinci tur incelemesi kullanıcının talimatıyla ("codexi bekleme") yapılmadan test açıldı. Koşu öncesi kendi kontrolüm: 16 enstrüman 2026-11-24..27'ye kadar canlı; FX'in 2026-11-27 barı muhtemelen yarım gün; EUR faizi 2026-01'den sonra ileri dolduruldu.
- Dosyalar: `experiments/results/v3_test_20261127T132922Z.json`, kilit `experiments/results/v3_test.lock`.
- T4_blend, 2024-01-01 → 2026-11-27:

| Metrik | T4_blend | Long-only |
|---|---|---|
| Net Sharpe | **0,227** (kapı ≥ 0,20 ✔) | 0,153 |
| Yıllık net | %0,70 (> 0 ✔) | %0,65 |
| Yıllık oynaklık | %3,3 | |
| Maks. düşüş | %4,6; su altında 657 gün | %7,8 |
| Yıllar | 2024 +%0,75; 2025 +%0,95; 2026 +%0,34 | +%1,4; +%4,65; −%3,97 |
| Maliyet ×2 | Sharpe 0,09; yıllık %0,24 | |
| Admin ücreti ×1,5 | Sharpe 0,10; yıllık %0,26 | |
| Long-only korelasyonu | 0,31 | |
| Sınıf P&L | altın +7,5%, kripto +0,9%, hisse +0,4%, tahvil −2,7%, FX −2,3%, enerji −1,6% | |

- OCEB ile çakışan dönem (2025-07-02 → 2026-11-19, iş günü Sharpe): T4_blend 0,37 (toplam getiri %1,6); OCEB 2,27. OCEB'in rakamı satıcının seçtiği, muhtemelen örneklem içi dönem ve tek kontrat; T4 örneklem dışı. Adil kıyas değil ama kâğıt üstünde OCEB çok önde.
- **Karar (ön kayıt): kabul.** Kapılar dar farkla geçildi.
- **Değerlendirme (kanıt / çıkarım):**
  - Kanıt: test kârının tamamı ve fazlası tek enstrümandan (altın, +%7,5) geliyor; diğer sınıfların toplamı negatif.
  - Kanıt: maliyet ya da ücret ×1,5–2'de Sharpe 0,10'a iniyor.
  - Kanıt: deflated Sharpe 0,13; su altında 657 gün.
  - Çıkarım: bu bir "işler, ama çok az" sonucudur. Gerçek para için yeterli değil. Yılda ~%0,7 getiri, risk ölçeği büyütülse bile (10% hedef oynaklıkta kabaca 3 kat) hesap masrafları ve vergi sonrası anlamlı değil.
- Sonrası (ön kayıt §4.4): en az 3 ay demo ileri test. Canlı emir yok. Yeni hipotez (v4) gerekiyor: daha fazla bağımsız getiri kaynağı (ör. tarım/enerji vadeli serileri roll düzeltmesiyle, taşıma/carry) ve sermaye verimliliği.

