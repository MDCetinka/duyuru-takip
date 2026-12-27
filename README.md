# Duyuru takip

Seçilen siteleri 2 günde bir (ayın tek günlerinde, saat 09:00 civarında) tarar. İlgili yeni duyuruları Telegram'a yollar, tümünü web sayfasında listeler. GitHub'ın zamanlaması yoğunlukta gecikebilir.

## Site eklemek
`kaynaklar.json` dosyasındaki `kaynaklar` listesine bir satır ekleyin:

- `ad`, `kategori`, `url`: görünen ad, kategori ve duyuru listesinin adresi
- `link_deseni`: duyuru linklerinde ortak olan kısım (düzenli ifade), örneğin `/duyuru/`
- `kapali: true`: site geçici olarak taranmaz. JSON dosyasında `//` ile yorum satırı kullanılamaz
- `yerel: true`: site GitHub'dan okunamadığı için evdeki bilgisayardan taranır (`yerel_gorev.py`, Windows Görev Zamanlayıcı)
- `liste_linki: true`: ilan linkleri doğrudan açılmayan sitelerde duyuru, sitenin liste sayfasına bağlanır
- `hepsi: true`: kelime filtresi uygulanmaz, her yeni duyuru bildirilir

Yeni sitenin ilk taramasındaki duyurular bildirilmez, yalnızca sayfada görünür. Denemek için: `python tara.py --dene`

## Bilgisayardaki görev
Windows görevi `%LOCALAPPDATA%\duyuru-takip-gorev\kod` içindeki sabit kodu çalıştırır, GitHub'dan yalnızca site listesini alır. `tara.py` veya `yerel_gorev.py` değişirse yeni hali bu klasöre elle kopyalanmalıdır.

## Bildirim filtresi
`kelimeler` içinden en az biri geçen ve `haric_kelimeler` içinden hiçbiri geçmeyen başlıklar bildirilir. Kelimeleri küçük harfle ve Türkçe karakter kullanmadan yazın (`sinav`, `basvuru`).
