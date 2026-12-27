import copy, json, unittest
from unittest import mock
import tara

K = {"ad": "X", "kategori": "Burs", "url": "https://x.tr/", "link_deseni": "/d/"}
AYAR = json.loads(tara.KAYNAKLAR.read_text(encoding="utf-8"))
def sayfa(*b): return "".join(f'<a href="/d/{i}"><b>{t}</b></a><p>Son başvuru tarihi 9 Ocak 2027</p>' for i, t in b)
def bos(): return {"guncelleme": None, "kaynaklar": {}, "duyurular": []}

class T(unittest.TestCase):
    def test_filtre(self):
        f = lambda b: tara.ilgili_mi(b, K, AYAR)
        for b in ["Çin Hükûmeti Bursu (2027-2028)", "2027-ALES/1: BAŞVURULARIN ALINMASI", "Türk Akademisi Münhal Kadro Duyurusu",
                  "ARAŞTIRMA GÖREVLİSİ İLANI", "2205 Lisans Burs Programı Çağrısı Açıldı", "KPSS Kılavuzu"]:
            self.assertTrue(f(b), b)
        for b in ["Bursa'da etkinlik düzenlendi", "DNS Güvenlik Çözümü Alımı İhalesi", "2026-DUS: Sınav Sonuçları Açıklandı", "Spor Festivali'ne Davet"]:
            self.assertFalse(f(b), b)

    def test_ilk_tarama_sessiz_sonraki_bildirir(self):
        v = bos()
        tara.birlestir(v, K, tara.ayikla(sayfa((1, "Eski burs başvurusu")), K), AYAR, "1")
        self.assertFalse(any(d["bekliyor"] for d in v["duyurular"]))
        v["kaynaklar"]["X"] = {"son_basari": "1", "hata_sayisi": 0}
        b = tara.ayikla(sayfa((1, "Eski burs başvurusu"), (2, "Yeni burs başvurusu"), (3, "Genel haber metni")), K)
        self.assertEqual(tara.birlestir(v, K, b, AYAR, "2"), 2)
        self.assertEqual([d["baslik"] for d in v["duyurular"] if d["bekliyor"]], ["Yeni burs başvurusu"])
        self.assertEqual(v["duyurular"][0]["son_basvuru"], "9 Ocak 2027")
        self.assertEqual(tara.birlestir(v, K, b, AYAR, "3"), 0)

    def test_gonderim_hatasinda_beklemede_kalir(self):
        v = bos()
        v["duyurular"] = [{"id": str(i), "kaynak": "X", "kategori": "Burs", "baslik": "A <b> & " + "ç" * 200, "url": "https://x.tr/?a=1&b=2",
                           "son_basvuru": None, "gorulme": "1", "bekliyor": True} for i in range(60)]
        v2 = copy.deepcopy(v); giden = []
        with mock.patch.object(tara, "yaz"):
            tara.bildir(v, giden.append)
            self.assertGreater(len(giden), 1)
            self.assertTrue(all(len(m) <= 4096 and "A &lt;b&gt; &amp;" in m for m in giden))
            self.assertFalse(any(d["bekliyor"] for d in v["duyurular"]))
            n = []
            def bozuk(m):
                if n: raise OSError
                n.append(m)
            with self.assertRaises(OSError): tara.bildir(v2, bozuk)
        kalan = sum(d["bekliyor"] for d in v2["duyurular"])
        self.assertTrue(0 < kalan < 60)

    def test_hata_uyarisi_bir_kez(self):
        v = bos(); v["kaynaklar"]["X"] = {"hata": "y", "hata_sayisi": tara.HATA_ESIGI}; g = []
        with mock.patch.object(tara, "yaz"):
            tara.bildir(v, g.append); tara.bildir(v, g.append)
        self.assertEqual(len(g), 1)

    def test_yerel(self):
        k = {**K, "yerel": True}; b = tara.ayikla(sayfa((1, "Yeni burs başvurusu")), k)
        z = "2026-12-27T10:00:00+00:00"; kayit = {"X": {"zaman": z, "duyurular": b}}
        self.assertEqual(tara.yerel_getir(k, kayit, "2026-12-28T10:00:00+00:00"), (b, None))
        self.assertIn("gündür", tara.yerel_getir(k, kayit, "2027-01-03T10:00:00+00:00")[1])
        self.assertTrue(tara.yerel_getir(k, {}, z)[1])

    def test_yerel_degismeyen_liste_yazilmaz(self):
        import tempfile, pathlib
        with tempfile.TemporaryDirectory() as t, mock.patch.object(tara, "YEREL", pathlib.Path(t) / "y.json"), \
             mock.patch.object(tara, "indir", return_value=sayfa((1, "Yeni burs başvurusu"))):
            tara.yerel_tara([K], "2026-12-27T10:00:00+00:00"); ilk = tara.YEREL.read_bytes()
            tara.yerel_tara([K], "2026-12-27T12:00:00+00:00"); self.assertEqual(ilk, tara.YEREL.read_bytes())
            tara.yerel_tara([K], "2026-12-28T12:00:00+00:00"); self.assertNotEqual(ilk, tara.YEREL.read_bytes())

    def test_yalniz_https(self):
        for u in ("file:///C:/Windows/win.ini", "http://x.tr/"):
            with self.assertRaises(RuntimeError): tara.indir(u)

    def test_bos_sayfa_hata(self):
        with self.assertRaises(ValueError): tara.ayikla("<html></html>", K)

if __name__ == "__main__": unittest.main()
