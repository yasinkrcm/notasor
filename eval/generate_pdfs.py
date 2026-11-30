"""Değerlendirme için sentetik Türkçe test PDF'lerini üretir.

reportlab ile 3 doküman: ders notu, makale, teknik doküman.
İçerik, eval/questions.json'daki sorularla birebir hizalıdır.

Kullanım: python eval/generate_pdfs.py
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

EVAL_DIR = Path(__file__).parent
DATA_DIR = EVAL_DIR / "data"

# Türkçe karakterleri destekleyen sistem fontları (macOS)
FONT_CANDIDATES = [
    ("/System/Library/Fonts/Supplemental/Arial.ttf", "Arial"),
    ("/System/Library/Fonts/Helvetica.ttc", "Helvetica"),
]


def register_font() -> str:
    for path, name in FONT_CANDIDATES:
        try:
            pdfmetrics.registerFont(TTFont(name, path))
            return name
        except Exception:
            continue
    return "Helvetica"


def render_pdf(path: Path, title: str, pages: list[list[str]], header: str) -> None:
    """Her sayfa bir başlık + satır listesinden oluşan PDF üretir."""
    font = register_font()
    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    for page_no, lines in enumerate(pages, start=1):
        c.setFont(font, 9)
        c.drawString(50, height - 30, header)  # tekrarlayan başlık (temizleme testi)
        c.drawRightString(width - 50, 30, str(page_no))  # sayfa numarası
        c.setFont(font, 11)
        c.drawString(50, height - 60, title)
        y = height - 90
        c.setFont(font, 10)
        for line in lines:
            c.drawString(50, y, line)
            y -= 16
            if y < 50:
                break
        c.showPage()
    c.save()


# --- Doküman 1: Osmanlı Tarihi Ders Notu (8 sayfa) ---------------------------
OSMANLI_PAGES = [
    [  # s1
        "OSMANLI TARİHİ - DERS NOTU",
        "",
        "Osmanlı Devleti 1299 yılında Osman Gazi tarafından Söğüt'te kurulmuştur.",
        "İlk dönem başkentleri Söğüt ve Bursa'dır.",
        "Orhan Gazi döneminde Bursa 1326 yılında fethedilmiş ve başkent olmuştur.",
        "Osmanlı'nın ilk sikkeleri Orhan Gazi döneminde basılmıştır.",
        "İlk düzenli ordu, Orhan Gazi döneminde kurulmuş Yaya ve Müsellemlerden oluşmuştur.",
        "Köprülüler dönemi 1656 yılında Köprülü Mehmed Paşa'nın sadrazamlığa gelmesiyle başlar.",
    ],
    [  # s2
        "FETİHLER DÖNEMİ",
        "",
        "Fatih Sultan Mehmet, 1453 yılında İstanbul'u fethetti.",
        "İstanbul'un fethi ile Bizans İmparatorluğu sona erdi.",
        "Fatih döneminde Topkapı Sarayı 1478 yılında tamamlandı.",
        "Kanuni Sultan Süleyman 1520-1566 yılları arasında hüküm sürdü.",
        "Kanuni döneminde Osmanlı 1521'de Belgrad'ı, 1522'de Rodos'u fethetti.",
        "Mohaç Muharebesi 1526 yılında yapıldı ve Macaristan Osmanlı egemenliğine girdi.",
        "Preveze Deniz Savaşı 1538'de Barbaros Hayreddin Paşa komutasında kazanıldı.",
    ],
    [  # s3
        "KURULUŞ VE YÜKSELİŞ",
        "",
        "Osmanlı'nın ilk anayasası 1876 Kanun-i Esasi'dir.",
        "Tanzimat Fermanı 3 Kasım 1839'da ilan edildi.",
        "Islahat Fermanı 1856 yılında yayımlandı.",
        "Birinci Meşrutiyet 1876'da, İkinci Meşrutiyet 1908'de ilan edildi.",
        "Devletin ilk masraflı makamı darphane değil, 1340'ta kurulan ilk vakıflardır.",
        "Osmanlı'da ilk matbaa 1727'de İbrahim Müteferrika tarafından kurulmuştur.",
    ],
    [  # s4
        "SON DÖNEM VE DAĞILIŞ",
        "",
        "Trablusgarp Savaşı 1911-1912 arasında İtalya ile yapıldı.",
        "Balkan Savaşları 1912-1913 yıllarında yaşandı.",
        "Birinci Dünya Savaşı 1914'te başladı; Osmanlı İttifak tarafında savaşa girdi.",
        "Çanakkale Savaşı 1915'te gerçekleşti; 18 Mart 1915 deniz zaferidir.",
        "Mondros Ateşkesi 30 Ekim 1918'de imzalandı.",
        "Sevr Antlaşması 10 Ağustos 1920'de imzalandı ve Osmanlı'yı fiilen sona erdirdi.",
    ],
    [  # s5
        "KURTULUŞ SAVAŞI",
        "",
        "Mustafa Kemal 19 Mayıs 1919'da Samsun'a çıktı.",
        "Amasya Genelgesi 22 Haziran 1919'da yayımlandı.",
        "Erzurum Kongresi 23 Temmuz 1919'da toplandı.",
        "Sivas Kongresi 4 Eylül 1919'da başladı.",
        "Son Osmanlı Mebusan Meclisi 12 Ocak 1920'de İstanbul'da açıldı.",
        "Birinci Büyük Millet Meclisi 23 Nisan 1920'de Ankara'da açıldı.",
        "Başkomutanlık Yasası 5 Ağustos 1921'de kabul edildi.",
        "Sakarya Savaşı 23 Ağustos-13 Eylül 1921 arasında yapıldı.",
        "Büyük Taarruz 26 Ağustos 1922'de başladı; 9 Eylül'de İzmir kurtarıldı.",
    ],
    [  # s6
        "CUMHURİYET DÖNEMİ",
        "",
        "Cumhuriyet 29 Ekim 1923'te ilan edildi.",
        "İlk cumhurbaşkanı Mustafa Kemal Atatürk seçildi.",
        "Hilafet 3 Mart 1924'te kaldırıldı.",
        "1924 Anayasası aynı tarihte kabul edildi.",
        "Harf Devrimi 1 Kasım 1928'de yasalaştı.",
        "Kadınlara seçme ve seçilme hakkı 1934'te verildi.",
        "Atatürk 10 Kasım 1938'de Dolmabahçe Sarayı'nda hayatını kaybetti.",
    ],
    [  # s7
        "EKONOMİ VE TOPLUM",
        "",
        "Osmanlı ekonomisi tımar sistemi üzerine kuruluydu.",
        "İlk nüfus sayımı 1831'de yapıldı.",
        "Nüfus sayımları asker toplama ve vergi amacıyla düzenlenirdi.",
        "Reform döneminde Bank-ı Osmani 1863'te kuruldu.",
        "Demiryolu yapımı Abdülhamid döneminde hızlandı; Hicaz Demiryolu 1908'de tamamlandı.",
    ],
    [  # s8
        "KÜLTÜR VE SANAT",
        "",
        "Mimar Sinan, Selimiye Camisi'ni Edirne'de 1575'te tamamladı.",
        "Süleymaniye Camisi 1557'de bitti.",
        "Miniature sanatında Levni önemli bir ressamdır.",
        "Divan edebiyatının ilk büyük şairi Fuzuli kabul edilir.",
        "Baki, Kanuni döneminin ünlü divan şairidir ve 'Sultan-ış Şuara' denir.",
    ],
]

# --- Doküman 2: Yapay Zeka Makalesi (7 sayfa) --------------------------------
AI_PAGES = [
    [  # s1
        "DERİN ÖĞRENME İLE OTOMATİK METİN ÖZETLEME",
        "",
        "Özet. Bu makale, derin öğrenme tabanlı metin özetleme yöntemlerini inceler.",
        "Çıkarımsal özetleme, kaynak metinden önemli cümleleri seçerek özet üretir.",
        "Soyut özetleme ise yeni cümleler üreterek insan benzeri özet oluşturur.",
        "Transformatör mimarisi 2017 tarihli Attention Is All You Need makalesiyle tanıtıldı.",
    ],
    [  # s2
        "2. Zemin Bilgi",
        "",
        "Bilgi erişimi, kullanıcı sorgusuna en uygun belgeleri bulma bilimidir.",
        "TF-IDF, terimin belge içindeki önemini ölçen klasik bir ağırlıklandırma yöntemidir.",
        "BM25, TF-IDF'nin olasılıksal geliştirilmiş halidir ve 1994'te önerilmiştir.",
        "Yoğun vektör araması, metinleri dengeli vektörlere çevirip benzerlikle arar.",
    ],
    [  # s3
        "3. Deney Düzeni",
        "",
        "Deneylerde 12.000 belgeli Türkçe haber külliyatı kullanıldı.",
        "Külliyat 2021-2023 yılları arasındaki haberlerden derlenmiştir.",
        "Modeller 8 adet NVIDIA A100 GPU üzerinde eğitilmiştir.",
        "Eğitim her model için 6 saat sürmüştür.",
        "Değerlendirme için ROUGE-1, ROUGE-2 ve ROUGE-L metrikleri kullanılmıştır.",
    ],
    [  # s4
        "4. Sonuçlar",
        "",
        "BART-özetleyici modeli ROUGE-1'de 44.7 puan almıştır.",
        "mT5 tabanlı model ROUGE-1'de 46.2 ile en iyi sonucu vermiştir.",
        "Klasik TexRank yöntemi ROUGE-1'de 31.5 puan almıştır.",
        "mT5 modeli çıkarımsal yöntemlere göre yüzde 14.7 daha iyi performans göstermiştir.",
        "Hata analizi, sayısal ifadelerde soyut özetlemenin daha çok hata yaptığını göstermiştir.",
    ],
    [  # s5
        "5. Tartışma",
        "",
        "Halüsinasyon oranı soyut özetlemede çıkarımsal yöntemlerin üç katıdır.",
        "Uzun belgelerde kayıp bilgi oranı 1024 token sınırında yüzde 18'e çıkmaktadır.",
        "Yazarlar, parça tabanlı hiyerarşik özetleme önermektedir.",
        "Gelecek çalışmalarda soru-cevap tabanlı özetleme planlanmaktadır.",
    ],
    [  # s6
        "6. Kaynakça",
        "",
        "Vaswani ve ark. 2017. Attention Is All You Need. NeurIPS.",
        "Lewis ve ark. 2020. BART: Denoising Sequence-to-Sequence Pre-training. ACL.",
        "Xue ve ark. 2021. mT5: A Massively Multilingual Pre-trained Text-to-Text Transformer. ACL.",
        "Robertson ve Zaragoza 2009. The Probabilistic Relevance Framework: BM25 and Beyond.",
    ],
    [  # s7
        "7. Teşekkür",
        "",
        "Bu çalışma 2209-A üniversite araştırma projesi tarafından desteklenmiştir.",
        "Veri kümesi araştırma amaçlı kamuya açılacaktır.",
        "Yazarlar hakemlerin ayrıntılı geri bildirimleri için teşekkür eder.",
    ],
]

# --- Doküman 3: Ağ Teknolojileri Teknik Dokümanı (6 sayfa) -------------------
NET_PAGES = [
    [  # s1
        "AĞ TEKNOLOJİLERİ TEKNİK DOKÜMANI v2.3",
        "",
        "Bu doküman kurumsal ağ mimarisinin temel bileşenlerini açıklar.",
        "OSI modeli 7 katmandan oluşur: fiziksel, veri bağı, ağ, taşıma, oturum, sunum, uygulama.",
        "TCP güvenilir, bağlantı tabanlı iletim sağlar; UDP hızlı ama güvenilmezdir.",
        "Bağlantı noktaları 0-65535 arasındadır; 80 HTTP, 443 HTTPS için ayrılmıştır.",
    ],
    [  # s2
        "IP ADRESLEMESİ",
        "",
        "IPv4 adresleri 32 bit uzunluğundadır ve yaklaşık 4.3 milyar adres sağlar.",
        "IPv6 adresleri 128 bit uzunluğundadır.",
        "Özel ağ aralıkları: 10.0.0.0/8, 172.16.0.0/12 ve 192.168.0.0/16.",
        "Alt ağ maskesi /24 ağ başına 254 kullanılabilir ana bilgisayar sağlar.",
        "DHCP, istemcilere otomatik IP adresi atayan protokoldür.",
    ],
    [  # s3
        "YÖNLENDİRME",
        "",
        "Router, ağlar arasında paketleri yönlendirir.",
        "Switch, veri bağı katmanında MAC adresleriyle çalışır.",
        "OSPF bağlantı durumu tabanlı bir iç yönlendirme protokolüdür.",
        "BGP, otonom sistemler arası yönlendirmede kullanılan dış protokoldür.",
        "Varsayılan yönlendirme kapısı genellikle ağdaki ilk kullanılabilir adres yani .1'dir.",
    ],
    [  # s4
        "GÜVENLİK",
        "",
        "Güvenlik duvarı, paket filtreleme kurallarıyla trafiği denetler.",
        "VPN, şifreli tünellerle uzak bağlantı sağlar.",
        "TLS 1.3, 2018'de yayımlanan güncel taşıma güvenliği sürümüdür.",
        "Saldırı tespit sistemi (IDS) bilinen imzaları izler.",
        "Çok faktörlü kimlik doğrulama en az iki kanal gerektirir.",
    ],
    [  # s5
        "KABLOSUZ AĞLAR",
        "",
        "Wi-Fi 6 (802.11ax) teorik olarak 9.6 Gbps hıza ulaşır.",
        "2.4 GHz bandı daha uzun menzil, 5 GHz bandı daha yüksek hız sunar.",
        "Kablosuz şifrelemede WPA3 güncel standarttır.",
        "Erişim noktaları genellikle 30 metre iç mekân menziline sahiptir.",
    ],
    [  # s6
        "BAKIM VE İZLEME",
        "",
        "Ağ izlemede SNMP en yaygın protokoldür; sürüm 3 güvenlidir.",
        "Ping aracı, ICMP echo istekleriyle erişilebilirlik ölçer.",
        "Traceroute, paketin geçtiği yönlendiricileri listeler.",
        "Yedeklilik için iki çekirdek switch önerilir.",
        "Planlı bakım pencereleri hafta sonu 02:00-06:00 arasında yapılır.",
    ],
]

DOCS = [
    ("osmanli_tarihi_ders_notu.pdf", "Osmanlı Tarihi Ders Notu", OSMANLI_PAGES, "TAR 201 - BAHAR DÖNEMİ"),
    ("metin_ozetleme_makalesi.pdf", "Derin Öğrenme ile Metin Özetleme", AI_PAGES, "Makale - Taslak 3"),
    ("ag_teknolojileri_dokumani.pdf", "Ağ Teknolojileri Teknik Dokümanı", NET_PAGES, "IT-SYS-DOC v2.3"),
]


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for filename, title, pages, header in DOCS:
        path = DATA_DIR / filename
        render_pdf(path, title, pages, header)
        print(f"üretildi: {path} ({len(pages)} sayfa)")


if __name__ == "__main__":
    main()
