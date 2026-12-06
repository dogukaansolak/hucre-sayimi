# Mikroskop görüntülerinde hücre sayımı

Bu projeyi Üsküdar Üniversitesi Görüntü İşleme dersi ara sınavı için hazırladım. Amacım, mikroskop görüntülerindeki hücreleri klasik görüntü işleme yöntemleriyle saymak ve hangi işlemlerin sayım hatasını azalttığını görmekti.

İlk olarak Otsu eşikleme ve bağlı bileşen analiziyle bir başlangıç yöntemi oluşturdum. Daha sonra farklı eşikleme, filtreleme ve morfoloji ayarlarını deneyerek sonuçları karşılaştırdım.

## Veri seti

Projede Cell Tracking Challenge’ın **Fluo-N2DH-GOWT1** eğitim veri setini kullandım. Kareleri `31060` seed değeriyle seçtim.

| Veri grubu | Sekans | Kare sayısı |
|---|---|---:|
| Geliştirme | `01` | 10 |
| Doğrulama | `01` | 5 |
| Test | `02` | 15 |

Test kareleri, her biri ardışık beş kareden oluşan üç bloktan geliyor. Referans hücre sayılarını takip maskelerindeki farklı hücre kimliklerini sayarak elde ettim. Seçtiğim karelerin listesi `selected_frames.csv` dosyasında yer alıyor.

[Fluo-N2DH-GOWT1 eğitim arşivi](https://data.celltrackingchallenge.net/training-datasets/Fluo-N2DH-GOWT1.zip)

## Deneyler ve sonuç

Geliştirme karelerinde 29 farklı ayar denedim. Bu deneylerden gelen üç adayı doğrulama karelerinde karşılaştırdım. **E27**, doğrulamada kare başına **2,00 hücre** ortalama mutlak hatayla en iyi sonucu verdi.

E27’de önce görüntüye 3×3 medyan filtre uyguladım. Sonra 41×41 komşuluğun ortalamasına 6 ekleyerek yerel eşiği belirledim. Eşikleme sonrasında 3×3 açma işlemi uyguladım, 100 pikselden küçük bölgeleri eledim ve kalan bölgeleri 8-komşulukla saydım.

| Yöntem | Test MAE | Test RMSE |
|---|---:|---:|
| Başlangıç yöntemi | 2038,00 | 2040,67 |
| E27 | 4,93 | 5,62 |

Başlangıç yöntemi küçük gürültü bölgelerini de hücre olarak saydığı için tahminleri çok yüksek çıktı. E27 bu hatayı büyük ölçüde azalttı. Yine de 15 test karesinin tamamında gerçek sayıdan daha az hücre saydı.

## Projeyi çalıştırma

Python 3.12 veya 3.13 ile proje klasöründe şu komutu çalıştır:

```bash
python -m pip install -r requirements.txt
```

Eğitim arşivini ZIP olarak `data/Fluo-N2DH-GOWT1.zip` konumuna koy. Ardından JupyterLab’de `main.ipynb` dosyasını açabilir veya terminalde aşağıdaki sırayı izleyebilirsin.

```bash
python select_frames.py
python analysis_cells.py develop data/Fluo-N2DH-GOWT1.zip
python analysis_cells.py lock data/Fluo-N2DH-GOWT1.zip
```

`lock` adımı test tahminlerini gerçek sayıları okumadan kaydeder. Ödevde önce bu tahminleri ve nihai ayarları ayrı bir GitHub commit’ine ekledim. Daha sonra test metriklerini hesapladım. Deneyleri tekrar çalıştırırken mevcut teslim dosyalarını korumak için reponun ayrı bir kopyasını kullanabilirsin.

```bash
python analysis_cells.py evaluate data/Fluo-N2DH-GOWT1.zip
python report.py data/Fluo-N2DH-GOWT1.zip
```

Son komut PDF raporunu üretir. Üç test bloğunun grafikleri raporda, görüntü işleme örnekleri ise `ozel_ciktilar/` klasöründedir.

## Çıktı dosyaları

| Dosya | İçerik |
|---|---|
| `selected_frames.csv` | Seçilen kareler ve veri grupları |
| `development_validation_frames.csv` | Görüntü özellikleri ve referans hücre sayıları |
| `experiments.csv` | 29 deneyin ayarları ve sonuçları |
| `development_counts.csv` | Geliştirme deneylerinin kare bazındaki sayımları |
| `validation_results.csv` | Üç adayın doğrulama sonuçları |
| `validation_counts.csv` | Doğrulama karelerinin tahminleri |
| `final_pipeline.json` | Başlangıç yönteminin ve E27’nin ayarları |
| `test_predictions_locked.csv` | Referans sayıları okunmadan kaydedilen test tahminleri |
| `test_results.csv` | Test karelerinin referans sayıları, tahminleri ve hataları |
| `test_metrics.csv` | İki yöntemin test metrikleri |
