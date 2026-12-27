"""Duyuru sayfalarını tarar, docs/veriler.json dosyasını günceller, Telegram'a bildirim yollar.

Yalnızca Python standart kütüphanesini kullanır.
  python tara.py            tarar, kaydeder, bildirir
  python tara.py --dene     tarar ve özet yazar; kaydetmez, bildirmez
  python tara.py --yerel    yalnızca "yerel" siteleri tarar, sonucu yerel.json dosyasına yazar
  --klasor YOL              kaynaklar.json ve yerel.json bu klasörde aranır
"""
import concurrent.futures as cf
import datetime as dt
import hashlib
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

KOK = Path(__file__).resolve().parent
if "--klasor" in sys.argv:
    KOK = Path(sys.argv[sys.argv.index("--klasor") + 1]).resolve()
KAYNAKLAR = KOK / "kaynaklar.json"
VERI = KOK / "docs" / "veriler.json"
YEREL = KOK / "yerel.json"
UA = "Mozilla/5.0 (compatible; DuyuruTakip/1.0)"
EN_FAZLA = 2000          # saklanan duyuru sayısı
HATA_ESIGI = 3           # art arda bu kadar başarısız taramada bir kez uyar
YEREL_TAZELEME = 20       # değişiklik olmasa da bu kadar saatte bir yerel.json yenilenir
YEREL_BAYAT = 120         # bu kadar saat haber gelmezse uyar
MESAJ_SINIRI = 3800      # Telegram sınırı 4096
AKADEMIK = re.compile(r"\b(ogretim (uye|eleman|gorevli)|arastirma gorevli)")
TARIH_ONEKI = re.compile(r"^(\d{1,2} \w{3,} \d{4} \d{2}:\d{2}|\d{2}\.\d{2}\.\d{4}) (?!tarih)", re.I)
SON_BASVURU = re.compile(r"son başvuru tarihi\s*:?\s*(\d{1,2} \w+ \d{4})", re.I)


def sade(s):
    """Türkçe harfleri ve büyük/küçük farkını yok sayan karşılaştırma biçimi."""
    s = unicodedata.normalize("NFKD", s.replace("ı", "i").replace("İ", "i"))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return " ".join(re.sub(r"[^\w]+", " ", s).split())


class Linkler(HTMLParser):
    """Her link için (href, metin, linkten sonraki metin) toplar."""

    def __init__(self):
        super().__init__()
        self.sonuc, self.acik = [], False

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.sonuc.append([dict(attrs).get("href") or "", "", ""])
            self.acik = True

    def handle_endtag(self, tag):
        if tag == "a":
            self.acik = False

    def handle_data(self, data):
        if self.sonuc:
            self.sonuc[-1][1 if self.acik else 2] += " " + data


def indir(url):
    if not url.startswith("https://"):   # file:// gibi adreslerle yerel dosya okunmasın
        raise RuntimeError("yalnızca https:// adresleri taranır")
    istek = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "tr"})
    for deneme in range(3):
        try:
            with urllib.request.urlopen(istek, timeout=30) as y:
                ham, kod = y.read(), y.headers.get_content_charset()
            break
        except OSError:
            if deneme == 2:
                raise
            time.sleep(10)
    for k in (kod, "utf-8", "cp1254"):
        try:
            return ham.decode(k)
        except (UnicodeDecodeError, LookupError, TypeError):
            pass
    return ham.decode("utf-8", "replace")


def ayikla(sayfa, k):
    if k.get("basla"):
        if k["basla"] not in sayfa:
            raise ValueError("liste başlangıcı bulunamadı, sayfa yapısı değişmiş olabilir")
        sayfa = sayfa.split(k["basla"], 1)[1]
    if k.get("bitir"):
        if k["bitir"] not in sayfa:
            raise ValueError("liste sonu bulunamadı, sayfa yapısı değişmiş olabilir")
        sayfa = sayfa.split(k["bitir"], 1)[0]
    p = Linkler()
    p.feed(sayfa)
    bulunan = {}
    for href, metin, sonrasi in p.sonuc:
        try:
            url = urllib.parse.urljoin(k["url"], href.strip())
        except ValueError:
            continue
        baslik = TARIH_ONEKI.sub("", " ".join(metin.split()))
        if len(baslik) < 12 or not re.search(k["link_deseni"], url):
            continue
        if k.get("haric_link") and re.search(k["haric_link"], url):
            continue
        anahtar = url
        if k.get("anahtar") == "baslik":     # linki her ziyarette değişen siteler
            anahtar = sade(baslik)
        elif k.get("anahtar"):               # linkin yalnızca sabit kısmı
            m = re.search(k["anahtar"], url)
            anahtar = m.group(0) if m else url
        kimlik = hashlib.sha1(f"{k['ad']}|{anahtar}".encode()).hexdigest()[:16]
        if kimlik not in bulunan:
            m = SON_BASVURU.search(" ".join(sonrasi.split()))
            bulunan[kimlik] = {"id": kimlik, "kaynak": k["ad"], "kategori": "Akademik" if k.get("akademik_ayir") and AKADEMIK.search(sade(baslik)) else k["kategori"],
                               "baslik": baslik[:300],
                               "url": k["url"] if k.get("liste_linki") else url,
                               "son_basvuru": m.group(1) if m else None}
    if not bulunan:
        raise ValueError("hiç duyuru bulunamadı, sayfa yapısı değişmiş olabilir")
    return bulunan


def ilgili_mi(baslik, k, ayar):
    if k.get("hepsi"):
        return True
    b = sade(baslik)
    var = lambda liste: any(re.search(r"\b" + d, b) for d in liste)
    return var(ayar["kelimeler"]) and not var(ayar["haric_kelimeler"])


def birlestir(veri, k, bulunan, ayar, simdi):
    """Yeni duyuruları ekler. Kaynağın ilk taramasındakiler bildirilmez."""
    eski = {d["id"]: d for d in veri["duyurular"]}
    ilk = k["ad"] not in veri["kaynaklar"] or not veri["kaynaklar"][k["ad"]].get("son_basari")
    yeni = 0
    for kimlik, d in bulunan.items():
        if kimlik in eski:
            eski[kimlik]["url"] = d["url"]
            eski[kimlik]["son_basvuru"] = d["son_basvuru"] or eski[kimlik].get("son_basvuru")
            continue
        ilgili = ilgili_mi(d["baslik"], k, ayar)
        veri["duyurular"].append({**d, "gorulme": simdi, "ilk_tarama": ilk, "ilgili": ilgili,
                                  "bekliyor": ilgili and not ilk})
        yeni += 1
    return yeni


def buda(veri, sayfadakiler):
    """En yenileri saklar; hâlâ sitede duran veya bildirilmeyi bekleyen kayıt silinmez."""
    veri["duyurular"].sort(key=lambda d: d["gorulme"], reverse=True)
    veri["duyurular"] = [d for i, d in enumerate(veri["duyurular"])
                         if i < EN_FAZLA or d["id"] in sayfadakiler or d["bekliyor"]]


def mesajlar(duyurular):
    """[(metin, kimlikler)] döndürür; her metin Telegram sınırına sığar."""
    cikti, metin, kimlikler, kaynak = [], "", [], None
    for d in sorted(duyurular, key=lambda d: (d["kategori"], d["kaynak"])):
        satir = f'• <a href="{html.escape(d["url"])}">{html.escape(d["baslik"])}</a>'
        if d.get("son_basvuru"):
            satir += f'\n   Son başvuru: {html.escape(d["son_basvuru"])}'
        bas = f'\n<b>{html.escape(d["kaynak"])}</b>\n'
        ek = (bas if d["kaynak"] != kaynak else "") + satir + "\n"
        if metin and len(metin) + len(ek) > MESAJ_SINIRI:
            cikti.append((metin.strip(), kimlikler))
            metin, kimlikler, ek = "", [], bas + satir + "\n"
        metin += ek
        kimlikler.append(d["id"])
        kaynak = d["kaynak"]
    if metin:
        cikti.append((metin.strip(), kimlikler))
    return cikti


def telegram(metin):
    token, sohbet = os.environ["TELEGRAM_BOT_TOKEN"], os.environ["TELEGRAM_CHAT_ID"]
    govde = json.dumps({"chat_id": sohbet, "text": metin, "parse_mode": "HTML",
                        "link_preview_options": {"is_disabled": True}}).encode()
    istek = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", govde,
                                   {"Content-Type": "application/json"})
    with urllib.request.urlopen(istek, timeout=30) as y:
        json.load(y)
    time.sleep(1)


def oku():
    if VERI.exists():
        return json.loads(VERI.read_text(encoding="utf-8"))
    return {"guncelleme": None, "kaynaklar": {}, "duyurular": []}


def yaz(veri):
    gecici = VERI.with_suffix(".tmp")
    gecici.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    gecici.replace(VERI)


def bildir(veri, gonder):
    """Gönderilemeyen duyurular 'bekliyor' kalır, sonraki taramada yeniden denenir."""
    kayit = {d["id"]: d for d in veri["duyurular"]}
    for metin, kimlikler in mesajlar([d for d in kayit.values() if d["bekliyor"]]):
        gonder(metin)
        for i in kimlikler:
            kayit[i]["bekliyor"] = False
        yaz(veri)
    for ad, s in veri["kaynaklar"].items():
        if s["hata_sayisi"] >= HATA_ESIGI and not s.get("uyarildi"):
            gonder(f"⚠️ <b>{html.escape(ad)}</b> uzun süredir okunamıyor. "
                   f"Bu siteyi elle kontrol edin.\n{html.escape(s['hata'])}")
            s["uyarildi"] = True
            yaz(veri)


def getir(k):
    hata = ""
    for _ in range(4):
        try:
            return ayikla(indir(k["url"]), k), None
        except ValueError as e:  # ÖSYM bazen duyurular yerine tanıtım sayfası gösteriyor
            hata = str(e)
            time.sleep(4)
        except Exception as e:  # bir sitenin bozulması diğerlerini durdurmasın
            return None, f"{type(e).__name__}: {e}"[:200]
    return None, hata[:200]


def saat_farki(eski, yeni):
    return (dt.datetime.fromisoformat(yeni) - dt.datetime.fromisoformat(eski)).total_seconds() / 3600


def yerel_oku():
    return json.loads(YEREL.read_text(encoding="utf-8")) if YEREL.exists() else {}


def yerel_getir(k, kayitlar, simdi):
    """Bilgisayardan gelen son sonucu, uzaktan taranmış gibi döndürür."""
    kayit = kayitlar.get(k["ad"])
    if not kayit:
        return None, "Bilgisayardan henüz tarama gelmedi"
    if saat_farki(kayit["zaman"], simdi) > YEREL_BAYAT:
        return None, f"Bilgisayardan {YEREL_BAYAT // 24} gündür tarama gelmedi"
    return kayit["duyurular"], None


def yerel_tara(kaynaklar, simdi):
    """Liste değişmediyse dosyaya dokunmaz; böylece gereksiz gönderim yapılmaz."""
    kayitlar, basarili = yerel_oku(), 0
    for k in kaynaklar:
        bulunan, hata = getir(k)
        if hata:
            print(f"HATA  {k['ad']}: {hata}")
            continue
        basarili += 1
        eski = kayitlar.get(k["ad"])
        degisti = not eski or eski["duyurular"].keys() != bulunan.keys()
        if degisti or saat_farki(eski["zaman"], simdi) > YEREL_TAZELEME:
            kayitlar[k["ad"]] = {"zaman": simdi, "duyurular": bulunan}
        print(f"tamam {k['ad']}: {len(bulunan)} duyuru, {'değişti' if degisti else 'aynı'}")
    adlar = {k["ad"] for k in kaynaklar}
    kayitlar = {a: s for a, s in kayitlar.items() if a in adlar}
    YEREL.write_text(json.dumps(kayitlar, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    return 0 if basarili or not kaynaklar else 1


def main():
    dene = "--dene" in sys.argv
    ayar = json.loads(KAYNAKLAR.read_text(encoding="utf-8"))
    ayar["kaynaklar"] = [k for k in ayar["kaynaklar"] if not k.get("kapali")]
    veri, simdi = oku(), dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    sayfadakiler, basarili = set(), 0

    if "--yerel" in sys.argv:
        return yerel_tara([k for k in ayar["kaynaklar"] if k.get("yerel")], simdi)
    kayitlar = yerel_oku()

    with cf.ThreadPoolExecutor(5) as havuz:
        sonuclar = list(havuz.map(
            lambda k: yerel_getir(k, kayitlar, simdi) if k.get("yerel") else getir(k), ayar["kaynaklar"]))
    for k, (bulunan, hata) in zip(ayar["kaynaklar"], sonuclar):
        eski = veri["kaynaklar"].get(k["ad"], {})
        if hata:
            print(f"HATA  {k['ad']}: {hata}")
            veri["kaynaklar"][k["ad"]] = {**eski, "url": k["url"], "hata": hata,
                                          "hata_sayisi": HATA_ESIGI if "gündür" in hata else eski.get("hata_sayisi", 0) + 1}
            continue
        basarili += 1
        sayfadakiler |= bulunan.keys()
        yeni = birlestir(veri, k, bulunan, ayar, simdi)
        veri["kaynaklar"][k["ad"]] = {"url": k["url"], "son_basari": kayitlar[k["ad"]]["zaman"] if k.get("yerel") else simdi, "hata": None, "hata_sayisi": 0}
        print(f"tamam {k['ad']}: {len(bulunan)} duyuru, {yeni} yeni")
    # Listeden çıkarılan kaynakların durum satırını kaldır; duyuruları arşivde kalır.
    adlar = {k["ad"] for k in ayar["kaynaklar"]}
    veri["kaynaklar"] = {a: s for a, s in veri["kaynaklar"].items() if a in adlar}

    if dene:
        for d in veri["duyurular"]:
            if d["gorulme"] == simdi:
                print("  [bildir]" if d["ilgili"] else "  [sessiz]", d["kaynak"], "|", d["baslik"][:110],
                      "|", d["son_basvuru"] or "")
        return 0
    veri["guncelleme"] = simdi
    buda(veri, sayfadakiler)
    yaz(veri)
    if os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"):
        bildir(veri, telegram)
    else:
        print("Telegram ayarlı değil, bildirim gönderilmedi.")
    return 0 if basarili else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
