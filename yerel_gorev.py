"""Windows görevi: GitHub'dan okunamayan siteleri bu bilgisayardan tarar, sonucu depoya gönderir.

Güvenlik: bu dosya ve yanındaki tara.py, bilgisayardaki sabit "kod" klasöründen çalışır.
GitHub'dan inen "depo" klasöründen yalnızca kaynaklar.json veri olarak okunur, hiçbir kod çalıştırılmaz.
Bildirimi GitHub yollar, burada hiçbir anahtar tutulmaz.
"""
import datetime as dt
import os
import subprocess
import sys
from pathlib import Path

KOD = Path(__file__).resolve().parent
DEPO = KOD.parent / "depo"
GUNLUK = KOD.parent / "gunluk.txt"
ORTAM = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "PYTHONIOENCODING": "utf-8"}


def calistir(*komut, zorunlu=True):
    s = subprocess.run(komut, cwd=DEPO, env=ORTAM, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=240, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if zorunlu and s.returncode:
        raise RuntimeError(f"{' '.join(komut[:3])}: {(s.stdout + s.stderr).strip()[-400:]}")
    return s


def gorev():
    if KOD.name != "kod" or not (DEPO / ".git").is_dir():
        raise RuntimeError("Bu betik yalnızca görevin kendi klasöründe çalışır.")
    for deneme in range(3):
        calistir("git", "fetch", "-q", "origin", "main")
        calistir("git", "reset", "-q", "--hard", "origin/main")
        tarama = calistir(str(Path(sys.executable).with_name("python.exe")), "-I", str(KOD / "tara.py"),
                         "--yerel", "--klasor", str(DEPO)).stdout.strip()
        calistir("git", "add", "yerel.json")
        if calistir("git", "diff", "--cached", "--quiet", zorunlu=False).returncode == 0:
            return tarama + "\ngönderilecek değişiklik yok"
        calistir("git", "commit", "-q", "-m", "Bilgisayardan tarama")
        itme = calistir("git", "push", "-q", "origin", "HEAD:main", zorunlu=False)
        if itme.returncode == 0:
            return tarama + "\ngönderildi"
    raise RuntimeError("gönderilemedi: " + itme.stderr.strip()[-400:])


if __name__ == "__main__":
    try:
        sonuc, kod = gorev(), 0
    except Exception as e:
        sonuc, kod = f"HATA {e}", 1
    eski = GUNLUK.read_text(encoding="utf-8")[-20000:] if GUNLUK.exists() else ""
    GUNLUK.write_text(f"{eski}[{dt.datetime.now():%Y-%m-%d %H:%M}] {sonuc}\n", encoding="utf-8")
    sys.exit(kod)
