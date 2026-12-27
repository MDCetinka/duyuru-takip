"""Telegram botunu bağlar: sohbeti bulur, deneme mesajı yollar, bilgileri GitHub'a gizli olarak kaydeder.

Bot anahtarı ekranda görünmez ve hiçbir dosyaya yazılmaz.
"""
import getpass
import json
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request


def cagir(token, metot, **veri):
    istek = urllib.request.Request(f"https://api.telegram.org/bot{token}/{metot}",
                                   json.dumps(veri).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(istek, timeout=30) as y:
        return json.load(y)["result"]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    token = getpass.getpass("BotFather'ın verdiği anahtarı yapıştırıp Enter'a basın (ekranda görünmez): ").strip()
    try:
        bot = cagir(token, "getMe")["username"]
    except (urllib.error.HTTPError, ValueError):
        sys.exit("Anahtar geçersiz. BotFather'dan tam olarak kopyalayıp yeniden deneyin.")
    print(f"Bot bulundu. Telegram'da https://t.me/{bot} adresini açıp Başlat'a basın. Bekliyorum...")
    sohbet = None
    for _ in range(60):
        for g in cagir(token, "getUpdates", timeout=0):
            m = g.get("message")
            if m and m["chat"]["type"] == "private":
                sohbet = m["chat"]
        if sohbet:
            break
        time.sleep(3)
    if not sohbet:
        sys.exit("3 dakika içinde mesaj gelmedi. Betiği yeniden çalıştırın.")
    if input(f"Bildirimler şu kişiye gidecek: {sohbet.get('first_name', '')}. Doğru mu? (e/h) ").strip().lower() != "e":
        sys.exit("İptal edildi, hiçbir şey kaydedilmedi.")
    cagir(token, "sendMessage", chat_id=sohbet["id"], text="Duyuru takibi bağlandı ✅")
    print("Telefonunuza deneme mesajı gönderildi.")
    if not shutil.which("gh"):
        print("\nGitHub'da deponuzun Settings > Secrets and variables > Actions sayfasında iki gizli bilgi ekleyin:")
        print("  TELEGRAM_BOT_TOKEN : BotFather'ın verdiği anahtar")
        print(f"  TELEGRAM_CHAT_ID   : {sohbet['id']}")
        return
    for ad, deger in (("TELEGRAM_BOT_TOKEN", token), ("TELEGRAM_CHAT_ID", str(sohbet["id"]))):
        subprocess.run(["gh", "secret", "set", ad], input=deger, text=True, check=True)
    print("Tamam, bilgiler GitHub'a gizli olarak kaydedildi.")


if __name__ == "__main__":
    main()
