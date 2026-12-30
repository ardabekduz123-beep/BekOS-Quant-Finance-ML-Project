# BekOS Quant Finance ML Project

BekOS, gün içi alım satım stratejilerini gerçekçi maliyetlerle sınayan bir araştırma projesidir. Kasım 2026'da altın (XAUUSD) ile başladı. Bugün Nasdaq 100 (US100) üzerinde iki stratejili bir plana ve bu planı MetaTrader 5'te (MT5) çalıştıracak bir bota ulaştı.

**Durum (29 Aralık 2026):** Geçmiş veri testleri ve bot kodu hazır. Bot gerçek MT5'e henüz bağlanmadı; demo veya canlı işlem sonucu yok.

> Buradaki bütün para rakamları geçmiş veri ve simülasyon sonucudur. Gerçek kazanç değildir, kazanç garantisi veya yatırım tavsiyesi de değildir.

## Güncel plan

| Konu | Seçim |
|---|---|
| Hedef hesap | FTMO 2-Step 100K, Swing |
| Piyasa | US100 |
| Stratejiler | OCEB (açılış momentumu) ve ORB MR (açılış aralığından ortalamaya dönüş) |
| İşlem başı risk | Sınavda %2,5, fonlu hesapta %2 |
| F1 | ABD Merkez Bankası faiz kararı (FOMC) günlerinde yeni işlem yok |
| L1 | Günlük zarar 2.500 $ olunca bütün pozisyonlar kapanır |
| Kaldıraç tavanı | 15× |
| T2 | Sınavda hedefe kalandan fazlası riske atılmaz |

**Stratejilerin kaynağı:** OCEB ve ORB MR. Şu an için kapalı kaynaklı stratejilerdir. Bu yüzden **kodları, ayrıntılı kuralları ve onları çalıştıran bot bu repoda yer almaz**; yalnızca toplu test sonuçları paylaşılır.

## Yöntem: SMC/ICT değil, oynaklık ve fiyat hareketi

Güncel planda order block, fair value gap veya likidite avı gibi SMC/ICT kavramları **kullanılmıyor**. Üç ICT/SMC kuralı projenin başında altında denendi, basit bir kırılımı geçemediği için bırakıldı.

Oynaklık, fiyatın normalde ne kadar oynadığıdır. Bunu ATR ile, yani son mumların ortalama hareket aralığıyla ölçüyoruz.

- **OCEB** açılış momentumunu izler: açılışta oluşan yönde işlem açar.
- **ORB MR** ortalamaya dönüşü bekler: açılış aralığından taşan fiyatın geri gelmesine oynar.
- **Oynaklık** ikisinde de stop mesafesini belirler.

Pozisyon boyutu stop mesafesine göre hesaplanır. Stop genişleyince boyut küçülür, böylece işlem başına hedeflenen risk aynı kalır. Yani oynaklık tek başına al/sat sinyali değil; mesafeyi ve boyutu belirliyor.

## Sonuçlar

### Yıllara göre

100.000 $ hesap, işlem başına sabit 2.000 $ risk, 1,45 puan makas, kâr yeniden yatırılmadan. FTMO'nun hesap kapatma kuralları bu tabloda yok.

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

Her yıl artıda, ama kârın %83'ü OCEB'den geliyor. ORB MR 16 yılın 6'sında zarar etti. En büyük düşüş, FTMO'nun 10.000 $'lık toplam kayıp sınırının çok üstünde.

### FTMO simülasyonu

FTMO 2-Step 100K Swing simülasyonu, 2011–2026 günlerinden 10.000 rastgele yol. Üç satırda da risk sınavda %2,5, fonlu hesapta %2'dir. Makas, alış ile satış fiyatı arasındaki farktır.

| Kurulum | Tek sınavı geçme | 12 ay ortalama | 12 ay medyan | 12 ayı sıfırda veya ekside bitirme |
|---|---|---|---|---|
| Makassız | %65,0 | 19.358 $ | 17.657 $ | %8,3 |
| 1,45 puan makasla | %58,9 | 16.237 $ | 14.192 $ | %12,3 |
| **Makas ve T2 ile (güncel plan)** | **%61,0** | **16.604 $** | **14.590 $** | **%10,9** |

- Güncel planda 24 ayda ortalama dört sınav ücreti ödeniyor. Yani hesap yakmak simülasyonun olağan parçası.
- T2'nin etkisi küçük ve önceden yazılan ölçütün tamamını geçmedi. Maliyeti düşük olduğu için seçildi.
- Makas FTMO'nun halka açık sayfasında üç gün ölçüldü (23, 29 ve 30 Aralık) ve hep 1,45 puan çıktı. OCEB'in işleme girdiği 09:35 de buna dahil. Sayfa sabit makas gösteriyor olabilir; gerçek hesapta ölçülmedi ([ayrıntı](docs/BACKTEST_RESULTS.md)).

Bütün testler tek sayfada: **[Backtest sonuçları](docs/BACKTEST_RESULTS.md)**.

## Bugüne kadar neler yapıldı

### 1. Altyapı ve altın (12–17 Kasım)

- Kullanılabilecek açık kaynak projeler lisans, ücret ve gizlilik açısından incelendi.
- Veri hattı, backtest motoru ve risk kontrolü yazıldı.
- Altında üç ICT/SMC stratejisi, basit bir açılış kırılımıyla karşılaştırıldı. Hiçbiri onu geçemedi; kırılımın küçük avantajı da makas büyüyünce kayboldu ([kurallar](docs/A2_STRATEGY_RULES.md)).
- Yerel çalışan, yalnız öneri üreten beş yapay zekâ ajanı denendi. İşlem veya risk yetkileri yok.

**Makine öğrenmesi denemesi:** Hazır fiyat tahmin modeli Kronos, altındaki açılış kırılımına filtre olarak eklendi. Geliştirme dönemindeki getiriyi %6,4'ten −%2,0'ye düşürdüğü için kullanılmadı. Güncel planda makine öğrenmesi yok; kararları sabit kurallar veriyor.

### 2. Strateji arayışı (20 Kasım – 4 Aralık)

Çoğu fikir elendi. Kurallar ve geçme ölçütleri sonuç görülmeden yazıldı.

| Fikir | Sonuç |
|---|---|
| Hazır MNQ stratejileri ve altın grid botu | Elendi |
| [28 enstrümanda günlük trend](docs/STRATEGY_SEARCH_V2.md) | Bulunamadı |
| [Trend, gerçekçi finansmanla](docs/STRATEGY_SEARCH_V3.md) | Geçti ama çok zayıf (Sharpe 0,23) |
| Noise Area (N2), MNQ | 2023–2026'da geçti, [2011–2016'da kaldı](docs/N2_OOS_2011_2016.md) |
| [N2, altı başka piyasada](docs/STRATEGY_SEARCH_V5.md) | Genelleşmedi |
| [Açılış hareketine ters işlem](docs/STRATEGY_SEARCH_V6.md) | Bulunamadı |
| [Tokyo fixing, USD/JPY](docs/STRATEGY_SEARCH_V7.md) | Kilitli testte kaldı |
| [Üç ayaklı seans kırılımı](docs/STRATEGY_SEARCH_V8.md) | Bulunamadı |
| [Gün ortası devam hareketi](docs/STRATEGY_SEARCH_V9.md) | Geçmedi |
| [Ay dönümü](docs/STRATEGY_SEARCH_V10.md) | Kıl payı geçti, prop hesap kurallarına uymuyor |
| [Londra fixing dönüşü](docs/STRATEGY_SEARCH_V11.md) | Etki var ama maliyetten küçük |
| [Altında gün ortası yükselişi](docs/STRATEGY_SEARCH_V12.md) | Bulunamadı |
| [Gece kayması](docs/STRATEGY_SEARCH_V13.md) | Bulunamadı |

Fikirlerin bir kısmı akademik makalelerden geldi. Örnekler: Tokyo fixing ([arXiv:2301.13204](https://arxiv.org/abs/2301.13204)), Noise Area (Zarattini, Aziz, Barbon 2024), son 30 dakika momentumu (Baltussen vd. 2021) ve gece kayması (Boyarchenko vd. 2023). Bu makalelerden çıkan hiçbir strateji güncel plana girmedi. Tam liste: **[Baktığımız makaleler](docs/LITERATURE.md)**.

### 3. OCEB ve ORB MR'nin seçilmesi (3–4 Aralık)

- İki strateji, 2011–2016 verisinde iki ayrı kaynakta da kârlı kaldı. Kâr faktörü (toplam kâr / toplam zarar) OCEB'de 1,54–1,57, ORB MR'de 1,41–1,46 çıktı.
- Üçüncü aday ONR MR aynı testte kaldı (0,98 ve 1,03) ve çıkarıldı.
- F1 ve L1 kuralları kabul edildi. Oynaklığa göre boyut ve kademeli fonlu boyut reddedildi.

### 4. Prop firma ve risk çalışmaları (4–23 Aralık)

- FTMO, BEM Funding ve başka firmaların kuralları karşılaştırıldı; FTMO 2-Step Swing seçildi.
- Yeniden kurulan modeller, resmi sonuçlarla karşılaştırılabilen dönemlerde toplam kârda ±%4 içinde kaldı.
- ORB MR'de gerçekte açılamayacak kadar yüksek kaldıraç bulundu. 15× tavan eklenince en kötü gün −7.936 $'dan −4.038 $'a indi.
- Sigma Band adayı simülasyonu iyileştirdi. Eski dönem kanıtı zayıf olduğu için plana alınmadı.
- US100 makası FTMO'nun halka açık sayfasında ölçüldü: 23 Aralık öğleden sonra, 29 ve 30 Aralık'ta New York açılışında 1,45 puan.

### 5. MT5 botu (25 Aralık, kodu paylaşılmıyor)

- Bot iki modda çalışacak şekilde yazıldı: yalnız kayıt tutan mod ve demo emir modu.
- Sahte bir MT5 sunucusunda denendi. İki dönemdeki 278 işlemin 278'i beklenen işlemlerle eşleşti.
- Emir reddi, bağlantı kopması ve yeniden başlatma senaryoları test edildi.

## Bilinen sınırlar

- Makas, emir kayması ve gecikme gerçek hesapta ölçülmedi. Açılışın ilk dört buçuk dakikasındaki makas hiç ölçülmedi.
- 2011–2018 sonuçları yeniden kurulan modellere dayanıyor. Bu dönem resmi sonuçlarla gün gün karşılaştırılmadı.
- Stratejiler ve kurallar geçmişe bakılarak seçildi; gelecekteki sonuç daha zayıf olabilir.
- Stratejilerin prop hesapta kullanım izni netleşmedi.

## Sıradaki adımlar

1. Gerçek makası ve emir kaymasını FTMO'nun ücretsiz deneme hesabında ölçmek.
2. FTMO'nun ücretsiz denemesinde botu birkaç gün yalnız kayıt modunda çalıştırmak.
3. Kayıtlar simülasyonla uyuşursa demo emir moduna geçmek.

## Klasörler

| Klasör | İçerik |
|---|---|
| `bekos/` | Backtest, risk ve denenen açık stratejilerin kodu |
| `experiments/` | Deney kodları; sonuçlar `experiments/results/` içinde |
| `docs/` | Ön kayıtlar, sonuçlar ve makaleler |
| `tests/` | Otomatik testler |
| `tools/` | Veri indirme ve deney çalıştırma betikleri |
| `config/` | Risk profili ve FOMC tarihleri |

Piyasa verileri lisans koşulları nedeniyle repoda yer almaz. Bu yüzden deneylerin çoğu yalnız bu repoyla yeniden çalıştırılamaz. Bazı belgeler burada paylaşılmayan dosyalara değinebilir.

Testleri çalıştırmak için (Python 3.13):

```powershell
pip install -r requirements.txt
python -m unittest discover -s tests
```
