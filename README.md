#  Türkiye Deprem Haritası

[![Python](https://img.shields.io/badge/Python-3.10+-blue?logo=python&logoColor=white)](https://python.org)
[![Veri Kaynağı](https://img.shields.io/badge/Veri-USGS_Earthquake_Catalog-orange)](https://earthquake.usgs.gov)
[![Lisans](https://img.shields.io/badge/Lisans-MIT-green)](LICENSE)

USGS Earthquake Catalog API'sini kullanarak Türkiye ve çevresindeki depremleri **interaktif harita** ve **analiz grafikleri** ile görselleştiren Python projesi.

---

## Ekran Görüntüleri

### İnteraktif Harita
Büyüklük, derinlik, ısı haritası ve kümeleme katmanları arasında geçiş yapılabilir. Her marker tıklanabilir.

![İnteraktif Harita](output/map.png)

### Analiz Grafikleri
Büyüklük dağılımı, günlük zaman serisi, derinlik kategorileri ve en güçlü 10 deprem.

![Analiz Grafikleri](output/analysis_charts.png)

---

## Özellikler

- **USGS'den gerçek zamanlı veri** — Özelleştirilebilir gün sayısı ve minimum büyüklük eşiği
- **Çok katmanlı Folium haritası**
  - Büyüklüğe göre renklendirme ve boyutlandırma
  - Derinliğe göre renklendirme
  - Isı haritası katmanı
  - M4.0+ için küme markerları
  - Her deprem için detay popup (konum, tarih, derinlik, USGS linki)
- **4 panelli analiz panosu** (Matplotlib)
  - Büyüklük dağılım histogramı
  - Günlük deprem zaman serisi
  - Derinlik kategorisi pasta grafiği
  - En güçlü 10 deprem çubuk grafiği
- **Komut satırı argümanları** — gün ve eşik değerini dışarıdan geçirin.

---

## Kurulum

```bash
# Repoyu klonlayın
git clone https://github.com/KULLANICI_ADI/turkey-earthquake-map.git
cd turkey-earthquake-map

# Sanal ortam (önerilen)
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# Bağımlılıkları yükleyin
pip install -r requirements.txt
```

---

## Kullanım

```bash
# Varsayılan: son 1 yıl, min M4.0
python earthquake_map.py

# Son 30 gün
python earthquake_map.py --days 30

# Son 2 yıl, sadece büyük depremler
python earthquake_map.py --days 730 --min-mag 5.0
```

Çıktılar `output/` klasörüne kaydedilir:

```
output/
├── turkey_earthquakes.html   # Tarayıcıda açılabilir interaktif harita
└── analysis_charts.png       # Analiz grafikleri
```

---

## Proje Yapısı

```
turkey-earthquake-map/
├── earthquake_map.py    # Ana script (veri çekme + harita + grafik)
├── requirements.txt     # Python bağımlılıkları
├── output/              # Üretilen dosyalar (git ignore edilebilir)
└── README.md
```

---

## Veri Kaynağı

[USGS Earthquake Catalog](https://earthquake.usgs.gov/earthquakes/search/) — ABD Jeolojik Araştırmalar Kurumu'nun açık erişimli deprem veritabanı. API anahtarı gerektirmez.

Türkiye bölgesi sınır kutusu:
- Enlem: 35.5° – 43.0° K
- Boylam: 25.5° – 45.0° D

---

## Bağımlılıklar

| Kütüphane | Kullanım |
|---|---|
| `folium` | İnteraktif Leaflet.js haritası |
| `matplotlib` | Statik analiz grafikleri |
| `pandas` | Veri işleme |
| `numpy` | Sayısal hesaplamalar |
| `requests` | USGS API HTTP istekleri |

---

## Lisans

MIT License — özgürce kullanın, geliştiriniz, katkıda bulununuz.
