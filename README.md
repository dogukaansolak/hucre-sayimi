# Mikroskop görüntülerinde hücre sayımı

Üsküdar Üniversitesi Görüntü İşleme dersi ara sınav çalışması. Fluo-N2DH-GOWT1 görüntülerinde klasik yöntemlerle hücre sayımı yaptım. Otsu ve bağlı bileşenlerden oluşan başlangıç yöntemini farklı eşikleme, filtre ve morfoloji ayarlarıyla karşılaştırdım.

## Kurulum

1. Python 3.12 veya 3.13 ile `python -m pip install -r requirements.txt` komutunu çalıştır.
2. [Eğitim arşivini](https://data.celltrackingchallenge.net/training-datasets/Fluo-N2DH-GOWT1.zip) indirip `data/Fluo-N2DH-GOWT1.zip` olarak yerleştir.
3. JupyterLab'de `main.ipynb` dosyasını aç. Proje klasörünü çalışma dizini olarak kullan.

## Deney sırası

- `python select_frames.py` komutu 31060 seed'iyle kare listesini üretir.
- `python analysis_cells.py develop data/Fluo-N2DH-GOWT1.zip` komutu 29 deneyi ve üç doğrulama adayını çalıştırır.
- `python analysis_cells.py lock data/Fluo-N2DH-GOWT1.zip` komutu test tahminlerini kaydeder. Ödevi yeniden çalıştırırken teslim dosyalarını korumak için temiz bir kopya kullan.
- Kilitleme commit'i GitHub'da görüldükten sonra `python analysis_cells.py evaluate data/Fluo-N2DH-GOWT1.zip` komutuyla bağımsız test metriklerini hesapla.

## Dosyalar

| Dosya | İçerik |
|---|---|
| selected_frames.csv | Sekans, grup, test bloğu ve kare numarası |
| development_validation_frames.csv | Görüntü özellikleri ve referans sayıları |
| experiments.csv | 29 geliştirme deneyi ve sonuçları |
| development_counts.csv | Geliştirme deneylerinde kare bazlı sayımlar |
| validation_results.csv | Üç adayın doğrulama metrikleri |
| validation_counts.csv | Doğrulama karelerinin tahminleri |
| final_pipeline.json | E27 ve başlangıç yöntemi ayarları |
| test_predictions_locked.csv | Her iki yöntem için kilitli test tahminleri |
| test_results.csv / test_metrics.csv | Kare bazında sonuçlar ve özet performans |

E27, 3×3 median, 41×41 yerel ortalama + 6 eşiği, 3×3 opening ve 100 piksel minimum alan kullanır. Bileşenler 8-komşulukla sayılır. Süre, çözülmüş görüntüden sayıya kadar ölçülür. Görsel çizimi ve dosya okuma süreye dahil değildir. Donanıma bağlı olarak süreler değişebilir.

## Rapor ve grafikler

Test değerlendirmesi tamamlandıktan sonra `python report.py data/Fluo-N2DH-GOWT1.zip` komutu PDF raporu oluşturur. Üç test bloğunun sayım grafikleri PDF’nin test bölümünde yer alır. Ara işlem görselleri, başlangıç yöntemi etiketleri ve temas örneği `ozel_ciktilar/` klasörüne yazılır. Bunları dersin teslim sistemi üzerinden PDF içinde paylaştım.
