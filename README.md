# Alet Çantası — Modüler Masaüstü Uygulaması

Python ve `pywebview` kullanılarak geliştirilmiş; koyu/açık tema destekli, dinamik modül sistemine sahip, kalıcı ayarlar sunan ve klavye dostu modern bir masaüstü araç kutusudur.

## Özellikler

- **Modüler Mimari:** `modules/araclar/` altındaki her araç bağımsızdır (`meta.json`, `tool.py`, `view.html`) ve uygulama açılışında otomatik olarak yüklenir.
- **Koyu & Açık Tema:** Anında geçiş yapılabilen, kalıcı olarak kaydedilen modern arayüz.
- **Tam Erişilebilirlik & Klavye Desteği:** Tüm menüler, formlar ve ayarlar penceresi ARIA standartlarına uygun ve klavye ile kontrol edilebilir.
- **Akıllı Sıralama & İstatistik:** En çok kullanılanlar, Türkçe alfabetik (A-Z / Z-A) ve varsayılan sıralama seçenekleri.
- **Kalıcı Ayarlar & JSON İçe/Dışa Aktarım:** Tüm tercihler `modules/veriler/ayarlar.json` dosyasında saklanır.

## Yüklü Araçlar (`modules/araclar/`)

1. **Belge Dönüştürücü** (`belge_donusturucu`)
2. **EXIF Görüntüleyici** (`exif_goruntuleyici`)
3. **Kripto Kodlayıcı** (`kripto_kodlayici`)
4. **Medya Dönüştürücü** (`medya_donusturucu`)
5. **Metin Araçları** (`metin_araclari`)
6. **QR Oluşturucu** (`qr_olusturucu`)
7. **QR Tarayıcı** (`qr_tarayici`)
8. **Resim Dönüştürücü** (`resim_donusturucu`)
9. **Ses Düzenleyici** (`ses_duzenleyici`)
10. **Ses Kaydedici** (`ses_kaydedici`)
11. **YouTube İndirici** (`youtube_indirici`)

## Kurulum

### 1. Python Bağımlılıkları

Sisteminizde **Python 3.8+** kurulu olmalıdır. Proje kök dizininde aşağıdaki komutu çalıştırın:

```bash
pip install -r requirements.txt
```

### 2. Harici Araçlar (`modules/tools_tools/`)

Medya, belge, resim ve video indirme/dönüştürme modüllerinin çalışabilmesi için aşağıdaki araçları indirip `modules/tools_tools/` klasörüne yerleştirmeniz gerekir (veya sistem `PATH`'ine ekleyebilirsiniz). Detaylar için [modules/tools_tools/README.md](modules/tools_tools/README.md) dosyasına bakın:

- `ffmpeg.exe` & `ffplay.exe` — Medya Dönüştürücü, Ses Düzenleyici, Ses Kaydedici
- `magick.exe` — Resim Dönüştürücü
- `pandoc.exe` — Belge Dönüştürücü
- `yt-dlp_x86.exe` — YouTube İndirici

## Çalıştırma

Proje kök dizininde:

```bash
python main.pyw
```

## Klavye Kısayolları

| Kısayol | İşlev |
| :--- | :--- |
| `Ctrl + ,` | Ayarlar penceresini açar / kapatır |
| `Ctrl + K` / `Ctrl + M` | Sol araç menüsüne odaklanır |
| `Ctrl + 1` | Araçlar sekmesine odaklanır |
| `↑` / `↓` | Menüdeki araçlar arasında gezinir |
| `Enter` / `Boşluk` | Seçili aracı açar ve odağı içeriğe taşır |
| `Home` / `End` | Listenin ilk veya son aracına atlar |
| `Escape` | Açık pencereyi kapatır veya menüye döner |

## Dizin Yapısı

```text
alet_cantasi/
├── main.pyw                  # Ana başlatıcı, modül ve ayar yöneticisi
├── clipboard_helper.py       # Windows pano yardımcı modülü
├── requirements.txt          # Python bağımlılıkları
├── README.md                 # Kurulum ve kullanım rehberi
├── LICENSE                   # MIT Lisansı
├── gui/                      # Masaüstü arayüzü (HTML / CSS / JS)
│   ├── index.html
│   ├── style.css
│   └── app.js
└── modules/
    ├── araclar/              # Bağımsız araç modülleri (11 adet)
    ├── tools_tools/          # Harici ikili araçların konumu
    └── veriler/              # Kalıcı ayarlar (ayarlar.json)
```

## Lisans

Bu proje [MIT Lisansı](LICENSE) altında lisanslanmıştır.
