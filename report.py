"""Özel PDF raporunu ve rapor görsellerini üretir."""
import argparse
import json
import os
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle

import analysis_cells as a

BLUE = "#173653"
FONT = Path(os.environ.get("WINDIR", "/usr/share")) / "Fonts" / "arial.ttf"
if not FONT.exists():
    FONT = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")


def tiles(entries, path, columns=3, side=270):
    from PIL import ImageFont
    font = ImageFont.truetype(str(FONT), 15)
    board = Image.new("RGB", (columns*side, ((len(entries)+columns-1)//columns)*(side+30)), "white")
    draw = ImageDraw.Draw(board)
    for i, (title, im) in enumerate(entries):
        x, y = (i%columns)*side, (i//columns)*(side+30)
        draw.text((x+7,y+4), title, fill=BLUE, font=font)
        preview = ImageOps.contain(im, (side-10,side-10))
        board.paste(preview, (x+(side-preview.width)//2,y+27))
    board.save(path)


def histogram(im):
    h = np.asarray(im.histogram(), dtype=float)
    h = np.log1p(h)
    result = Image.new("RGB", (260,260), "white")
    d = ImageDraw.Draw(result)
    d.line((2,240,258,240), fill=BLUE)
    for i, value in enumerate(h):
        d.line((i+2,239,i+2,239-int(220*value/max(h))), fill="#367bad")
    return result


def figures(archive, frames, predictions, final):
    a.PRIVATE.mkdir(exist_ok=True)
    dev = [r for r in frames if r["group"] == "development"]
    cfg = {eid:v for eid, _, v in a.configs()}
    tiles([(r["filename"], ImageOps.autocontrast(a.read_image(archive,r))) for r in dev],
          a.PRIVATE/"gelistirme-kareleri.png",5,210)
    im = a.read_image(archive,dev[0])
    baseline_count, baseline_steps = a.process(im, a.BASE, True)
    tiles([("Orijinal • t023.tif", ImageOps.autocontrast(im)),
           ("Otsu ikili maskesi", baseline_steps[3]),
           (f"8-komşuluk • {baseline_count} bileşen", baseline_steps[-1])],
          a.PRIVATE/"baseline.png")
    contact = next(r for r in dev if r["filename"] == "t023.tif")
    contact_image = a.read_image(archive, contact)
    contact_cfg = {**a.BASE, "segmentation": "fixed8", "size": 5}
    _, separate = a.process(contact_image, contact_cfg, True)
    _, touching = a.process(contact_image, {**contact_cfg, "morphology": "close"}, True)
    box = (404, 418, 505, 573)
    tiles([("Orijinal • yakın plan", ImageOps.autocontrast(contact_image.crop(box))),
           ("Eşik 8 • ayrı bileşenler", separate[4].crop(box)),
           ("Closing 5×5 • birleşik bölge", touching[4].crop(box))],
          a.PRIVATE/"temas.png")
    adjusted = [a.process(im,cfg[eid],True)[1][1] for eid in ("E02","E03","E04")]
    names = ["Orijinal", "Kontrast germe (P1–P99,5)", "Histogram eşitleme"]
    tiles(list(zip(names, adjusted))+[(f"{n} • log histogram",histogram(p)) for n,p in zip(names,adjusted)],
          a.PRIVATE/"yogunluk.png")
    titles = ["Otsu", "Sabit eşik 24", "Adaptif 41×41 + 6", "Erosion 3×3", "Dilation 3×3", "Closing 5×5"]
    out = [a.process(im,cfg[eid],True)[1][4] for eid in ("E02","E10","E11","E12","E13","E21")]
    tiles(list(zip(titles,out)),a.PRIVATE/"yontemler.png")
    count, outputs = a.process(im, final, True)
    titles = ["Orijinal", "Median 3×3", "Adaptif maske", "Opening 3×3", f"Alan ≥ 100 • {count} nesne"]
    tiles(list(zip(titles,[outputs[i] for i in (0,2,3,4,5)])),a.PRIVATE/"nihai.png")
    lookup = {(r["sequence"],r["filename"]):r for r in frames}
    examples = []
    for i, title in [(0,"En düşük hata"),(2,"Yüksek hata"),(14,"Zorlayıcı kare")]:
        r = predictions[i]
        im = a.read_image(archive, lookup[(r["sequence"],r["filename"])])
        _, out = a.process(im,final,True)
        examples.append((f'{title} • {r["filename"]}',ImageOps.autocontrast(im)))
        examples.append((f'Tahmin {r["final"]} / gerçek {r["reference"]}',out[-1]))
    tiles(examples,a.PRIVATE/"ornekler.png",2,255)


def temporal(c, rows, bottom):
    palette = ["#1b4669","#bc5735","#078376"]
    for i in range(3):
        data = rows[i*5:i*5+5]
        x = 49 + i*173
        c.setFillColor(colors.HexColor(BLUE))
        c.drawString(x, bottom+143, f"Blok {i+1}")
        for label in (10,100,1000,3000):
            y = bottom + np.log10(label/10)*47
            c.setStrokeColor(colors.HexColor("#d8e1e7"))
            c.line(x+24,y,x+155,y)
            c.setFillColor(colors.HexColor(BLUE))
            c.drawRightString(x+20,y-3,str(label))
        for key,col in zip(("reference","baseline","final"),palette):
            points=[(x+28+j*31,bottom+np.log10(int(r[key])/10)*47) for j,r in enumerate(data)]
            color=colors.HexColor(col)
            c.setStrokeColor(color)
            c.setFillColor(color)
            for p,q in zip(points,points[1:]):
                c.line(*p,*q)
            for pos in points:
                c.circle(*pos,2.3,fill=1,stroke=0)
        c.setFillColor(colors.HexColor(BLUE))
        for j,r in enumerate(data):
            c.drawCentredString(x+28+j*31,bottom-13,r["frame"])
    for i,(name,col) in enumerate(zip(("Referans","Baseline","Nihai"),palette)):
        c.setFillColor(colors.HexColor(col))
        c.drawString(140+i*115,bottom-33,name)


def report(path, predictions, frames):
    val, trials, summary = (a.records(n) for n in ("validation_results.csv","experiments.csv","test_metrics.csv"))
    pdfmetrics.registerFont(TTFont("Body",str(FONT)))
    c=canvas.Canvas(str(path),pagesize=(595,842))
    c.setTitle("Mikroskop Görüntülerinde Hücre Segmentasyonu ve Sayımı")
    c.setAuthor("Ahmet Doğukan Solak")
    style=ParagraphStyle("body",fontName="Body",fontSize=11,leading=16)

    def heading(number,title,section):
        nonlocal y
        c.setFillColor(colors.HexColor(BLUE))
        c.setFont("Body",9)
        c.drawString(46,799,"ÜSKÜDAR ÜNİVERSİTESİ  /  GÖRÜNTÜ İŞLEME")
        c.drawRightString(549,799,section)
        c.line(46,784,549,784)
        c.drawRightString(549,36,f"{number} / 8")
        c.setFont("Body",19)
        c.drawString(46,749,title)
        y=718

    def p(text):
        nonlocal y
        par=Paragraph(text, style)
        _, h=par.wrap(503, 740)
        par.drawOn(c,46,y-h)
        y-=h+13

    def table(rows,widths):
        nonlocal y
        t=Table(rows,colWidths=widths)
        t.setStyle(TableStyle([("FONTNAME",(0,0),(-1,-1),"Body"),
                               ("FONTSIZE",(0,0),(-1,-1),8),
                               ("BACKGROUND",(0,0),(-1,0),colors.HexColor(BLUE)),
                               ("TEXTCOLOR",(0,0),(-1,0),colors.white),
                               ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#edf3f7")]),
                               ("TOPPADDING",(0,0),(-1,-1),2.4),("BOTTOMPADDING",(0,0),(-1,-1),2.4)]))
        _,h=t.wrap(503,740)
        t.drawOn(c,46,y-h)
        y-=h+12

    def image(name,h):
        nonlocal y
        c.drawImage(str(a.PRIVATE/name),46,y-h,width=503,height=h,preserveAspectRatio=True,anchor="c")
        y-=h+8

    def page():
        assert y>=49, f"Sayfa taşması: {y}"
        c.showPage()

    y=0
    heading(1,"Mikroskop Görüntülerinde Hücre Sayımı","ARA SINAV PROJESİ")
    p("Ahmet Doğukan Solak · Yapay Zekâ Mühendisliği Yüksek Lisans")
    p("1. Giriş ve problem tanımı")
    p("Bu çalışmada floresans mikroskop görüntülerindeki hücrelerin kare başına sayısı tahmin edildi. Temel sorun, parlak hücre bölgelerini arka plandan ayırırken küçük gürültü adacıklarını saymamak ve birbirine temas eden hücrelerin tek nesneye dönüşmesini sınırlamaktı. Başlangıç yönteminin üzerine yoğunluk dönüşümü, filtreleme, eşikleme ve morfoloji seçenekleri kuruldu.")
    p("2. Veri seti ve deneysel tasarım")
    p("Fluo-N2DH-GOWT1 eğitim arşivinin 01 sekansı geliştirme ve doğrulamada, 02 sekansı bağımsız testte kullanıldı. 31060 seed’iyle önce beş doğrulama karesi, ardından zaman aralığı koşulunu sağlayan on geliştirme karesi seçildi. Test başlangıçları üç ardışık beşli blok oluşturacak şekilde seçildi. Gruplar arası en küçük boşluk 7, test blokları arasındaki boşluklar 9 ve 7 karedir.")
    p("Tablo 1. Seçilen kareler. Test satırları üç ayrı zamansal parçayı gösterir.")
    table([["Grup","Sekans","Kareler"],["Geliştirme","01","23, 27, 61, 65, 72, 75, 76, 82, 84, 86"],
           ["Doğrulama","01","13, 35, 38, 44, 53"],["Test / Blok 1","02","47, 48, 49, 50, 51"],
           ["Test / Blok 2","02","61, 62, 63, 64, 65"],["Test / Blok 3","02","73, 74, 75, 76, 77"]],[105,65,333])
    p("01 sekansındaki seçilmiş görüntüler 1024 × 1024 boyutunda ve 8 bit gri seviyededir. Medyan yoğunluk her karede 0, 99. yüzdelik 64–71 arasındadır. TRA etiketinde sıfır dışındaki benzersiz kimlikler sayıldı. Geliştirmede referans sayıları 20–24, doğrulamada 21–24 arasındaydı. Kullanılan karelerin takip etiketleri dosya düzeyinde mevcuttu.")
    page()
    heading(2,"3. Yöntem ve pipeline tasarımı","YÖNTEM")
    p("Başlangıç yöntemi, Otsu’nun sınıflar arası varyansı en büyük yapan global eşiğini kullanır. Eşiğin üstündeki pikseller ön plan olur. Köşeden temas dahil 8-komşulukla bağlı her bileşen bir nesne sayılır. Baseline E01’de minimum alan filtresi kapalıdır.")
    p("Global aday E28, 3×3 Gaussian benzeri binom çekirdeği, sabit eşik 12 ve 100 piksel alan filtresi kullanır. Yerel aday E27, 3×3 median filtre sonrası 41×41 yerel ortalamanın 6 üstünü ön plan olarak alır, 3×3 opening uygular ve 100 pikselden küçük bileşenleri eler. Morfoloji adayı E21, Otsu sonrası 5×5 closing ve 30 piksel minimum alan kullanır.")
    p("Şekil 1. Nihai yöntem. 3×3 opening önce erosion, sonra dilation uygular.")
    for i, step in enumerate(("Gri görüntü","3×3 median","Yerel ortalama + 6","3×3 opening","Alan ≥ 100 • 8-komşuluk • sayım")):
        c.setFillColor(colors.HexColor("#e7f0f6"))
        c.roundRect(130,y-27,335,26,5,fill=1,stroke=0)
        c.setFillColor(colors.HexColor(BLUE))
        c.setFont("Body",10)
        c.drawCentredString(297,y-18,step)
        y-=36
    p("Şekil 4. E27’nin 01/t023.tif üzerindeki ara çıktıları. Renkler bileşenleri gösterir.")
    image("nihai.png",235)
    page()
    heading(3,"4. Kontrollü deneylerin sonuçları","GELİŞTİRME")
    p("Tablo 2. Tüm konfigürasyonlar aynı 10 geliştirme görüntüsünde ölçüldü. Alan, bileşen başına piksel sayısıdır. İşlemsiz morfoloji satırında boyut kullanılmaz.")
    rows=[["ID","Yoğunluk","Filtre","Segmentasyon","Morfoloji","Boyut","Alan","MAE"]]
    for r in trials:
        rows.append([r["experiment"],r["intensity"],r["filter"],r["segmentation"],r["morphology"],
                     r["size"] if r["morphology"]!="none" else "–",r["min_area"],f'{float(r["mae"]):.1f}'])
    table(rows,[43,74,61,78,96,53,47,51])
    p("E01’den E02’ye yalnızca 30 piksel alan filtresi eklenince MAE 725,1’den 6,3’e düştü. Bu fark, küçük ön plan bileşenlerinin baseline sayımına ne kadar güçlü etki ettiğini gösteriyor.")
    page()
    heading(4,"4. Yoğunluk ve filtre analizi","DENEYSEL KARŞILAŞTIRMA")
    p("Şekil 2. 01/t023.tif üzerinde aynı kareye uygulanan yoğunluk işlemleri ve log ölçekli histogramları. Yatay eksen 0–255 yoğunluk, dikey eksen log(1 + piksel frekansı).")
    image("yogunluk.png",349)
    p("Orijinal görüntüde E02’nin MAE’si 6,3’tü. P1–P99,5 kontrast germe E03’te hatayı 4,7’ye indirdi. Histogram eşitlemede E04’ün hatası 1072,4’e yükseldi. Bu ayarda karanlık bölgelerdeki küçük yoğunluk farklarının büyümesi, arka planda çok sayıda ön plan parçasıyla uyumlu.")
    p("Gaussian 3×3 ve 5×5, eşit diğer ayarlarda MAE’yi 6,3’ten sırasıyla 3,9 ve 3,4’e düşürdü. Median 3×3 aynı Otsu zincirinde 6,9 verdi. Keskinleştirme 17,0 MAE üretti. Median filtresinin E27’de seçilmesi, filtreden tek başına çıkarılan bir sonuç yerine tam zincirin doğrulama performansına dayanır.")
    page()
    heading(5,"5. Morfoloji ve doğrulama","YÖNTEM SEÇİMİ")
    p("Şekil 3. 01/t023.tif üzerinde segmentasyon ve morfoloji örnekleri. Alt satırdaki işlemler Otsu maskesine uygulanmıştır.")
    image("yontemler.png",320)
    p("Sabit eşik 12 ve 24 için MAE 5,9 ve 2,5, adaptif eşik için 12,4’tü. Closing 3×3 ile 3,2, closing 5×5 ile 1,6 MAE verdi. 5×5 opening’in 19,4 MAE ve pozitif bias üretmesi, dar bağlantıların açılmasıyla bir hücrenin birden fazla parçaya bölünebilmesiyle uyumlu. Opening → closing sırası yerine closing → opening kullanıldığında 3×3 hata 5,0’dan 3,1’e düştü. Erosion temasları koparabilir, dilation veya closing dar boşlukları kapatarak nesneleri birleştirebilir.")
    p("Tablo 3. Her aileden geliştirmede en iyi adayın beş doğrulama karesindeki sonuçları.")
    table([["Aday","MAE","RMSE","Ort. ms","Seçim"]]+[[r["experiment"],f'{float(r["mae"]):.2f}',
            f'{float(r["rmse"]):.2f}',f'{float(r["mean_ms"]):.1f}',"Nihai" if r["selected"]=="True" else "–"] for r in val],[92,83,90,122,116])
    p("E27, en düşük doğrulama MAE’si olan 2,00 ile seçildi. RMSE, süre ve zincir karmaşıklığı eşitlik ölçütleriydi. Süre çözülmüş görüntüden sayıya kadardır.")
    page()
    heading(6,"6. Bağımsız test sonuçları","TEST")
    p("JSON ve her iki yöntemin 15 test tahmini 0d3692f commit’iyle GitHub’a gönderildi. Test TRA sayıları bundan sonra okundu. Hata, tahmin eksi referans olarak tanımlandı.")
    p("Tablo 4. 15 karede referans, tahmin ve mutlak hata.")
    columns=["block","frame","reference","baseline","final","baseline_abs_error","final_abs_error"]
    table([["Blok","Kare","Referans","Baseline","Nihai","Baseline hata","Nihai hata"]]+[[r[k] for k in columns] for r in predictions],
          [43,51,69,77,64,102,97])
    p("Tablo 5. İki yöntemin bağımsız test performansı.")
    table([["Yöntem","MAE","RMSE","Bias","Tam sayım","Ort. ms"]]+[
        [r["method"]]+[f'{float(r[k]):.2f}' for k in ("mae","rmse","bias")]+
        [f'{float(r["exact_accuracy"]):.0%}',f'{float(r["mean_ms"]):.2f}'] for r in summary],[95,75,75,75,93,90])
    p("Şekil 5. Bloklar ayrı gösterilmiştir. Y ekseni hücre sayısının log ölçeğidir, x ekseni kare numarasıdır.")
    c.setFont("Body",8)
    temporal(c,predictions,y-149)
    y-=187
    page()
    heading(7,"7. Tartışma ve sonuç","SONUÇ")
    p("Nihai model doğrulamada ortalama +1,2 hücre fazla sayarken bağımsız testte 4,93 hücre eksik saydı. 02 sekansındaki 27–31 referans aralığı, model seçilen 01 doğrulama karelerinin 21–24 aralığından yüksekti. Bu sekans değişiminde hata arttı ve işareti tersine döndü.")
    p("İlk blokta referans 48’den 49’a iki azalırken tahmin beş azaldı. İkinci blokta 64’ten 65’e referans 30’da sabitken tahmin 23’ten 29’a çıktı. Üçüncü blokta son iki gerçek sayı 31 olmasına rağmen tahmin 28’den 22’ye indi. Bu değişimler gerçek hücre değişiminin yanında eşik, bölge birleşmesi ve alan elemesinin sonuçlarını da içerebilir.")
    p("Şekil 6. Solda parlaklığı gösterim için gerilmiş görüntü, sağda nihai yöntemin saydığı bileşenler. 47. kare bir hücre farkla en iyi örneklerden biridir. 49 ve 77. karelerde dokuz hücrelik eksik sayım vardır.")
    image("ornekler.png",270)
    p("Baseline, alan elemesi içermediği için çok sayıda küçük bileşen saydı. E27, bu parçalanmayı büyük ölçüde azalttı ancak tüm test karelerinde eksik saydı. Görsellerdeki zayıf ve bitişik bölgeler olası hata kaynaklarıdır. Bu çalışma sayımı ölçtüğü için her eksik sayımın hangi hücreye karşılık geldiği belirlenmedi. Farklı mikroskop ayarları ve yoğunluk dağılımları, yerel eşik ve sabit alan sınırının aktarılabilirliğini kısıtlayabilir.")
    p("8. Kaynakça<br/>Cell Tracking Challenge. Fluo-N2DH-GOWT1. DOI 10.5281/zenodo.15608211.<br/>Otsu, N. (1979). A Threshold Selection Method from Gray-Level Histograms. DOI 10.1109/TSMC.1979.4310076.")
    page()
    heading(8,"Ek. Başlangıç yöntemi ve hücre teması","GÖRSEL İNCELEME")
    p("Şekil E1. Geliştirme karesi 01/t023.tif üzerinde başlangıç yönteminin orijinal görüntüsü, Otsu maskesi ve renkli bileşen etiketleri. Orijinalin parlaklığı yalnızca gösterim için gerildi.")
    image("baseline.png",181)
    p("Bu karede TRA referansı 24, Otsu ve 8-komşuluk ile sayılan bileşen 972’dir. Etiket panelindeki küçük adacıklar da başlangıç sayımına dahildir. Alan filtresinin etkisi Tablo 2’de E01 ile E02 karşılaştırmasında ölçülmüştür.")
    p("Şekil E2. Aynı geliştirme karesinde TRA kimlikleri 18 ve 26 olan iki hücrenin yakın planı. İki maskeye de aynı sabit eşik (8) uygulandı. Sağ panelde ek olarak kare yapılandırma elemanıyla 5×5 closing kullanıldı.")
    image("temas.png",181)
    p("Ortada iki hücre ayrı bileşenlerdir. Closing, aralarındaki dar boşluğu kapatıp tek bir bağlı bölge oluşturdu. Bu bölgede sayım ikiden bire düşer. Örnek, morfolojinin hücrelerin arasındaki ayrımı nasıl değiştirebildiğini gösterir.")
    page()
    c.save()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    selected = a.records("selected_frames.csv")
    test_rows = a.records("test_results.csv")
    final = json.loads((a.ROOT/"final_pipeline.json").read_text())["final"]
    with zipfile.ZipFile(args.archive) as archive:
        figures(archive,selected,test_rows,final)
    report(a.ROOT/"Hucre_Sayimi_Teknik_Rapor_Guncel.pdf",test_rows,selected)

