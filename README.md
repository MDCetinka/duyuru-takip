# Duyuru takip

Seçilen siteleri her gün 07:17 ile 23:17 arasında 2 saatte bir tarar. İlgili yeni duyuruları Telegram'a yollar, tümünü web sayfasında listeler. GitHub'ın zamanlaması yoğunlukta gecikebilir.

## Site eklemek
`kaynaklar.json` dosyasındaki `kaynaklar` listesine bir satır ekleyin:

- `ad`, `kategori`, `url`: görünen ad, kategori ve duyuru listesinin adresi
- `link_deseni`: duyuru linklerinde ortak olan kısım (düzenli ifade), örneğin `/duyuru/`
- `kapali: true`: site geçici olarak taranmaz. JSON dosyasında `//` ile yorum satırı kullanılamaz
- `hepsi: true`: kelime filtresi uygulanmaz, her yeni duyuru bildirilir

Yeni sitenin ilk taramasındaki duyurular bildirilmez, yalnızca sayfada görünür. Denemek için: `python tara.py --dene`

## Bildirim filtresi
`kelimeler` içinden en az biri geçen ve `haric_kelimeler` içinden hiçbiri geçmeyen başlıklar bildirilir. Kelimeleri küçük harfle ve Türkçe karakter kullanmadan yazın (`sinav`, `basvuru`).
