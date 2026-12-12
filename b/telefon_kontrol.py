import base64
import glob
import json
import os
import queue
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import tkinter as tk
import xml.etree.ElementTree as ET
from datetime import datetime
from tkinter import messagebox, simpledialog, ttk
AYAR_DOSYASI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "telefon_kontrol_ayar.json")
YOKLAMA_ARALIGI = 0.5
NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
UYGULAMA_ADLARI = {
    "com.whatsapp": "WhatsApp",
    "com.whatsapp.w4b": "WhatsApp Business",
    "org.telegram.messenger": "Telegram",
    "com.instagram.android": "Instagram",
    "com.facebook.orca": "Messenger",
    "com.google.android.apps.messaging": "Mesajlar",
    "com.android.mms": "Mesajlar",
    "com.samsung.android.messaging": "Mesajlar",
    "com.google.android.gm": "Gmail",
    "com.google.android.youtube": "YouTube",
    "com.google.android.dialer": "Telefon",
    "com.android.dialer": "Telefon",
    "com.samsung.android.dialer": "Telefon",
    "com.android.server.telecom": "Telefon",
    "com.discord": "Discord",
    "com.snapchat.android": "Snapchat",
    "com.twitter.android": "X",
    "com.android.systemui": "Sistem",
    "android": "Android",
}
YANITLA_KELIMELERI = ["yanitla", "cevapla", "cevap ver", "reply", "yanit", "respond"]
GONDER_KELIMELERI = ["gonder", "send", "yanitla", "reply"]
CEVAPLA_KELIMELERI = ["cevapla", "answer", "kabul et", "yanitla", "accept"]
REDDET_KELIMELERI = ["reddet", "decline", "reject", "kapat", "sonlandir", "hang up", "telefonu kapat", "end call"]
FLAG_ONGOING = 0x2
FLAG_FOREGROUND = 0x40
FLAG_GROUP_SUMMARY = 0x200
def norm(s):
    if not s:
        return ""
    tablo = str.maketrans("İIıÇçĞğÖöŞşÜü", "iiiccggoossuu")
    return s.translate(tablo).lower().strip()
def latinlestir(s):
    return s.translate(str.maketrans("İIıÇçĞğÖöŞşÜü", "IIiCcGgOoSsUu"))
def uygulama_adi(pkg):
    if pkg in UYGULAMA_ADLARI:
        return UYGULAMA_ADLARI[pkg]
    parca = pkg.split(".")[-1]
    return parca[:1].upper() + parca[1:]
def ayar_oku():
    try:
        with open(AYAR_DOSYASI, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}
def ayar_yaz(ayar):
    try:
        with open(AYAR_DOSYASI, "w", encoding="utf-8") as f:
            json.dump(ayar, f, ensure_ascii=False, indent=2)
    except Exception:
        pass
def program_bul(ad):
    kayitli = ayar_oku().get(ad)
    if kayitli and os.path.exists(kayitli):
        return kayitli
    yol = shutil.which(ad)
    if yol:
        return yol
    exe = ad + (".exe" if sys.platform == "win32" else "")
    yerel = os.environ.get("LOCALAPPDATA", "")
    adaylar = [
        os.path.join(yerel, "Microsoft", "WinGet", "Links", exe),
        os.path.join(yerel, "Android", "Sdk", "platform-tools", exe),
    ]
    for kok in (os.path.join(yerel, "Microsoft", "WinGet", "Packages"),
                os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "WinGet", "Packages")):
        adaylar += glob.glob(os.path.join(kok, "*", "**", exe), recursive=True)
    for a in adaylar:
        if os.path.isfile(a):
            return a
    return None
def cihaz_durumu(adb_yolu):
    try:
        cikti = subprocess.run([adb_yolu, "devices"], capture_output=True, timeout=10,
                               creationflags=NO_WINDOW).stdout.decode("utf-8", errors="replace")
    except Exception:
        return "yok"
    durumlar = [ln.split()[1] for ln in cikti.splitlines()[1:] if len(ln.split()) >= 2]
    if "device" in durumlar:
        return "bagli"
    if "unauthorized" in durumlar:
        return "izinsiz"
    return "yok"
def mdns_adresleri(adb_yolu, tur):
    try:
        cikti = subprocess.run([adb_yolu, "mdns", "services"], capture_output=True, timeout=10,
                               creationflags=NO_WINDOW).stdout.decode("utf-8", errors="replace")
    except Exception:
        return []
    return re.findall(re.escape(tur) + r"\.?\s+(\d+\.\d+\.\d+\.\d+:\d+)", cikti)
def otomatik_baglan(adb, ayar=None):
    try:
        if adb.cihazlar():
            return True
        ayar = ayar if ayar is not None else ayar_oku()
        adresler = mdns_adresleri(adb.adb, "_adb-tls-connect._tcp")
        if ayar.get("son_adres"):
            adresler.append(ayar["son_adres"])
        for adres in dict.fromkeys(adresler):
            try:
                adb.calistir(["connect", adres], 8, seri_kullan=False)
            except RuntimeError:
                continue
            if adb.cihazlar():
                ayar["son_adres"] = adres
                ayar_yaz(ayar)
                return True
    except RuntimeError:
        pass
    return False
class Sihirbaz:
    YESIL, SARI, KIRMIZI, KALIN, SIFIR = "\033[92m", "\033[93m", "\033[91m", "\033[1m", "\033[0m"
    ADBKEYBOARD_URL = "https://github.com/senzhk/ADBKeyBoard/raw/master/ADBKeyboard.apk"
    PAKETLER = (("adb", "Google.PlatformTools"), ("scrcpy", "Genymobile.scrcpy"))
    def __init__(self):
        if sys.platform == "win32":
            os.system("")
        self.ayar = ayar_oku()
    def iyi(self, m):
        print(f"{self.YESIL}✔{self.SIFIR} {m}")
    def uyari(self, m):
        print(f"{self.SARI}!{self.SIFIR} {m}")
    def hata(self, m):
        print(f"{self.KIRMIZI}✖{self.SIFIR} {m}")
    def adim(self, m):
        print(f"  → {m}")
    def sor(self, soru, varsayilan=True):
        ek = "(E/h)" if varsayilan else "(e/H)"
        while True:
            c = input(f"{self.KALIN}?{self.SIFIR} {soru} {ek}: ").strip().lower()
            if not c:
                return varsayilan
            if c in ("e", "evet", "y"):
                return True
            if c in ("h", "hayir", "hayır", "n"):
                return False
    def sec(self, soru, secenekler):
        liste = "  ".join(f"{i}) {s}" for i, s in enumerate(secenekler, 1))
        while True:
            c = input(f"{self.KALIN}?{self.SIFIR} {soru}  {liste}: ").strip()
            if c.isdigit() and 1 <= int(c) <= len(secenekler):
                return int(c)
    def gir(self, soru):
        return input(f"{self.KALIN}?{self.SIFIR} {soru}: ").strip().replace(" ", "")
    def bekle(self):
        input("  (Yapınca Enter) ")
    @staticmethod
    def calistir(komut, zaman=60):
        try:
            p = subprocess.run(komut, capture_output=True, timeout=zaman)
            return p.returncode, (p.stdout + p.stderr).decode("utf-8", errors="replace")
        except Exception as h:
            return -1, str(h)
    def kurulum(self):
        if sys.version_info < (3, 9):
            self.hata(f"Python 3.9+ gerekli (sizdeki {sys.version.split()[0]}).")
            return False
        try:
            import tkinter
        except ImportError:
            self.hata("tkinter yok. Python'u python.org'dan yeniden kurun.")
            return False
        eksik = [(ad, paket) for ad, paket in self.PAKETLER if not program_bul(ad)]
        if eksik and not self.ayar.get("kurulum_reddedildi") == [ad for ad, _ in eksik]:
            if self.sor(f"Eksik: {', '.join(ad for ad, _ in eksik)}. Kurulsun mu?"):
                if not shutil.which("winget"):
                    self.hata("winget yok. Microsoft Store'dan 'Uygulama Yükleyici'yi güncelleyin.")
                for ad, paket in eksik:
                    print(f"  {ad} kuruluyor...")
                    subprocess.call(["winget", "install", "--id", paket, "-e", "--silent",
                                     "--accept-source-agreements", "--accept-package-agreements"],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    if program_bul(ad):
                        self.iyi(f"{ad} kuruldu")
                    else:
                        self.hata(f"{ad} kurulamadı")
            else:
                self.ayar["kurulum_reddedildi"] = [ad for ad, _ in eksik]
        for ad, _ in self.PAKETLER:
            yol = program_bul(ad)
            if yol:
                self.ayar[ad] = yol
                os.environ["PATH"] = os.path.dirname(yol) + os.pathsep + os.environ.get("PATH", "")
        ayar_yaz(self.ayar)
        if not program_bul("adb"):
            self.hata("adb olmadan program çalışamaz.")
            return False
        return True
    def telefon_bagla(self, a):
        while True:
            if self.sor("Telefon bilgisayara bağlı mı?", False):
                if self.baglanti_bekle(a, 15):
                    return True
                self.uyari("Telefon görünmüyor.")
            yontem = self.sec("Nasıl bağlamak istersiniz?", ["USB", "Wi-Fi", "Telefonsuz devam"])
            if yontem == 3:
                return False
            if not self.sor("Telefonda 'Geliştirici seçenekleri' açık mı?"):
                self.adim("Ayarlar > Telefon hakkında > 'Yapı numarası'na 7 kez dokunun.")
                self.bekle()
            if (self.usb(a) if yontem == 1 else self.wifi(a)):
                return True
            if not self.sor("Tekrar denensin mi?"):
                return False
    def baglanti_bekle(self, a, sure):
        bitis, son = time.time() + sure, ""
        try:
            while time.time() < bitis:
                durum = cihaz_durumu(a.adb)
                if durum == "bagli":
                    print("\r" + " " * 70 + "\r", end="")
                    return True
                mesaj = ("Telefondaki izin sorusuna 'İzin ver' deyin..." if durum == "izinsiz"
                         else "Telefon bekleniyor...")
                mesaj += f" ({int(bitis - time.time())} sn)"
                if mesaj != son:
                    print("\r  " + mesaj + "   ", end="", flush=True)
                    son = mesaj
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        print()
        return False
    def usb(self, a):
        self.adim("Geliştirici seçenekleri > 'USB hata ayıklama'yı açın.")
        self.adim("Kabloyu takın; telefonda çıkan soruya 'İzin ver' deyin.")
        if self.baglanti_bekle(a, 60):
            return True
        self.hata("Bağlanamadı. Başka kablo/USB girişi deneyin veya kabloyu çıkarıp takın.")
        return False
    def adres_sor(self, soru):
        while True:
            adr = self.gir(soru)
            if not adr or re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}:\d{2,5}", adr):
                return adr
            self.hata("Örnek biçim: 192.168.1.20:37123")
    def wifi(self, a):
        self.adim("Telefon ve bilgisayar aynı Wi-Fi'da olmalı.")
        self.adim("Geliştirici seçenekleri > 'Kablosuz hata ayıklama'yı açın ve yazısına dokunun.")
        self.bekle()
        if otomatik_baglan(a, self.ayar):
            return True
        self.adim("'Eşleme kodu ile cihazı eşle'ye dokunun.")
        self.bekle()
        adres = None
        for _ in range(4):
            bulunan = mdns_adresleri(a.adb, "_adb-tls-pairing._tcp")
            if bulunan:
                adres = bulunan[0]
                break
            time.sleep(1.5)
        if not adres:
            adres = self.adres_sor("Penceredeki IP adresi ve bağlantı noktası")
            if not adres:
                return False
        while True:
            kod = self.gir("Penceredeki 6 haneli kod")
            if re.fullmatch(r"\d{6}", kod):
                break
        _, c = self.calistir([a.adb, "pair", adres, kod], 40)
        if "Successfully" not in c:
            self.hata("Eşleştirilemedi (kodun süresi dolmuş olabilir).")
            return False
        for _ in range(5):
            if otomatik_baglan(a, self.ayar):
                return True
            time.sleep(1.5)
        adres = self.adres_sor("Kablosuz hata ayıklama ekranındaki IP adresi ve bağlantı noktası")
        if not adres:
            return False
        self.calistir([a.adb, "connect", adres], 30)
        if a.cihazlar():
            self.ayar["son_adres"] = adres
            ayar_yaz(self.ayar)
            return True
        self.hata("Bağlanamadı.")
        return False
    def izin_kontrol(self, a):
        while "SecurityException" in a.sh("input keyevent KEYCODE_UNKNOWN"):
            self.uyari("Telefon, PC'den dokunmayı engelliyor.")
            self.adim("Geliştirici seçenekleri > 'USB hata ayıklama (Güvenlik ayarları)'nı açın.")
            if not self.sor("Açtınız mı?"):
                return
    def adbkeyboard(self, a):
        if a.adbkeyboard_var():
            a.sh("ime enable com.android.adbkeyboard/.AdbIME")
            return
        if self.ayar.get("adbkeyboard_soruldu"):
            return
        self.ayar["adbkeyboard_soruldu"] = True
        ayar_yaz(self.ayar)
        if not self.sor("Türkçe karakterli yanıt için ADBKeyboard telefona kurulsun mu?"):
            return
        apk = os.path.join(os.path.dirname(AYAR_DOSYASI), "ADBKeyboard.apk")
        try:
            urllib.request.urlretrieve(self.ADBKEYBOARD_URL, apk)
        except Exception as h:
            self.hata(f"İndirilemedi: {h}")
            return
        if "Success" in a.calistir(["install", "-r", apk], 120):
            a._adbkeyboard = None
            a.sh("ime enable com.android.adbkeyboard/.AdbIME")
            self.iyi("ADBKeyboard kuruldu")
        else:
            self.hata("ADBKeyboard yüklenemedi.")
def hazirla(zorla=False):
    s = Sihirbaz()
    if zorla:
        for k in ("kurulum_reddedildi", "adbkeyboard_soruldu"):
            s.ayar.pop(k, None)
    if not s.kurulum():
        return False
    a = Adb(program_bul("adb"))
    if not otomatik_baglan(a, s.ayar):
        s.uyari("Telefon bağlı değil.")
        if not s.telefon_bagla(a):
            s.uyari("Telefonsuz açılıyor.")
            return True
    a.seri, model = a.cihazlar()[0]
    s.iyi(f"Telefon bağlı: {(model or 'Android').replace('_', ' ')}")
    s.izin_kontrol(a)
    s.adbkeyboard(a)
    return True
def _deger_temizle(v):
    v = v.strip()
    if v in ("null", ""):
        return ""
    m = re.match(r"^[\w.$\[\]]+ \((.*)\)$", v, re.S)
    return m.group(1) if m else v
def _extras_ayristir(satirlar):
    sonuc, anahtar, girinti = {}, None, None
    for ln in satirlar:
        m = re.match(r"^(\s+)([A-Za-z_][\w.$]*)=(.*)$", ln)
        if m and (girinti is None or len(m.group(1)) == girinti):
            girinti = len(m.group(1))
            anahtar = m.group(2)
            sonuc[anahtar] = m.group(3)
        elif anahtar:
            sonuc[anahtar] += "\n" + ln
    return {k: _deger_temizle(v) for k, v in sonuc.items()}
def bildirimleri_ayristir(metin):
    satirlar = metin.splitlines()
    bloklar, blok, listede = [], None, False
    for ln in satirlar:
        if ln.strip() == "Notification List:":
            listede = True
            continue
        if not listede:
            continue
        if re.match(r"^  \S", ln):
            break
        if ln.lstrip().startswith("NotificationRecord("):
            blok = [ln]
            bloklar.append(blok)
        elif blok is not None:
            blok.append(ln)
    bildirimler = []
    for blok in bloklar:
        bas = blok[0]
        pkg = re.search(r"pkg=(\S+)", bas)
        b = {
            "pkg": pkg.group(1) if pkg else "?",
            "key": "",
            "flags": 0,
            "when": 0,
            "actions": [],
            "title": "",
            "text": "",
            "sub": "",
        }
        extras_bas, extras_son, extras_girinti = None, None, None
        for i, ln in enumerate(blok[1:], start=1):
            s = ln.strip()
            if not b["key"] and s.startswith("key="):
                b["key"] = s[4:]
            elif not b["flags"] and s.startswith("flags=0x"):
                try:
                    b["flags"] = int(s[8:], 16)
                except ValueError:
                    pass
            elif not b["when"] and s.startswith("when="):
                try:
                    b["when"] = int(s[5:])
                except ValueError:
                    pass
            elif extras_bas is None and s == "extras={":
                extras_bas = i + 1
                extras_girinti = len(ln) - len(ln.lstrip())
            elif extras_bas is not None and extras_son is None and ln == " " * extras_girinti + "}":
                extras_son = i
            else:
                m = re.match(r'^\s+\[\d+\] "(.*)" ->', ln)
                if m and extras_bas is None:
                    b["actions"].append(m.group(1))
        if extras_bas is not None:
            ex = _extras_ayristir(blok[extras_bas:extras_son])
            b["title"] = ex.get("android.title.big") or ex.get("android.title", "")
            b["text"] = ex.get("android.bigText") or ex.get("android.text", "")
            b["sub"] = ex.get("android.subText", "")
            if b["title"].startswith("Icon ("):
                b["title"] = ""
        if not b["key"]:
            b["key"] = f'{b["pkg"]}|{b["title"]}'
        b["imza"] = f'{b["key"]}|{b["when"]}|{b["text"]}'
        bildirimler.append(b)
    return bildirimler
def arama_durumu_ayristir(metin):
    durumlar = [int(x) for x in re.findall(r"mCallState=(\d)", metin)]
    numaralar = [x.strip() for x in re.findall(r"mCallIncomingNumber=(.*)", metin) if x.strip()]
    durum = 1 if 1 in durumlar else (2 if 2 in durumlar else 0)
    return durum, (numaralar[0] if numaralar else "")
GUNLUK_DOSYASI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "telefon_kontrol_log.txt")
def gunluk(mesaj):
    try:
        if os.path.exists(GUNLUK_DOSYASI) and os.path.getsize(GUNLUK_DOSYASI) > 300_000:
            os.replace(GUNLUK_DOSYASI, GUNLUK_DOSYASI + ".eski")
        with open(GUNLUK_DOSYASI, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {mesaj}\n")
    except Exception:
        pass
class KilitHatasi(Exception):
    pass
def _dpapi(veri, coz):
    import ctypes
    from ctypes import wintypes
    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
    tampon = ctypes.create_string_buffer(veri, len(veri))
    giris = BLOB(len(veri), ctypes.cast(tampon, ctypes.POINTER(ctypes.c_char)))
    cikis = BLOB()
    islev = ctypes.windll.crypt32.CryptUnprotectData if coz else ctypes.windll.crypt32.CryptProtectData
    if not islev(ctypes.byref(giris), None, None, None, None, 0, ctypes.byref(cikis)):
        raise OSError("DPAPI hatasi")
    sonuc = ctypes.string_at(cikis.pbData, cikis.cbData)
    ctypes.windll.kernel32.LocalFree(cikis.pbData)
    return sonuc
def pin_kaydet(ayar, pin):
    if sys.platform != "win32":
        return False
    ayar["pin"] = base64.b64encode(_dpapi(pin.encode(), False)).decode() if pin else None
    ayar_yaz(ayar)
    return True
def pin_oku(ayar):
    try:
        if ayar.get("pin") and sys.platform == "win32":
            return _dpapi(base64.b64decode(ayar["pin"]), True).decode()
    except Exception:
        pass
    return None
class KabukOturumu:
    def __init__(self, adb, seri):
        self.seri = seri
        self.p = subprocess.Popen([adb, "-s", seri, "shell"], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  creationflags=NO_WINDOW)
        self.q = queue.Queue()
        self.kilit = threading.Lock()
        self.sayac = 0
        threading.Thread(target=self._oku, daemon=True).start()
    def _oku(self):
        for satir in iter(self.p.stdout.readline, b""):
            self.q.put(satir)
        self.q.put(None)
    def canli(self):
        return self.p.poll() is None
    def calistir(self, komut, zaman_asimi=20):
        with self.kilit:
            self.sayac += 1
            isaret = f"__PCCTL_{self.sayac}__"
            try:
                self.p.stdin.write(f"{{ {komut}\n}} 2>&1; printf '\\n{isaret}\\n'\n".encode())
                self.p.stdin.flush()
            except OSError:
                raise RuntimeError("telefon bağlantısı koptu")
            parcalar, bitis = [], time.time() + zaman_asimi
            while True:
                kalan = bitis - time.time()
                if kalan <= 0:
                    self.kapat()
                    raise RuntimeError("telefon yanıt vermedi (zaman aşımı)")
                try:
                    satir = self.q.get(timeout=kalan)
                except queue.Empty:
                    continue
                if satir is None:
                    raise RuntimeError("telefon bağlantısı koptu")
                if satir.strip() == isaret.encode():
                    break
                parcalar.append(satir)
            metin = b"".join(parcalar).replace(b"\r\n", b"\n").decode("utf-8", errors="replace")
            return metin[:-1] if metin.endswith("\n") else metin
    def kapat(self):
        try:
            self.p.kill()
        except Exception:
            pass
class Adb:
    def __init__(self, yol=None):
        self.seri = None
        self.adb = yol or program_bul("adb") or "adb"
        self._adbkeyboard = None
        self._oturumlar = {}
        self._oturum_kilidi = threading.Lock()
        self.islem_kilidi = threading.RLock()
        self.pin = None
    def calistir(self, args, zaman_asimi=15, ikili=False, seri_kullan=True):
        komut = [self.adb]
        if seri_kullan and self.seri:
            komut += ["-s", self.seri]
        komut += args
        try:
            p = subprocess.run(komut, capture_output=True, timeout=zaman_asimi, creationflags=NO_WINDOW)
        except FileNotFoundError:
            raise RuntimeError("adb bulunamadı.")
        except subprocess.TimeoutExpired:
            raise RuntimeError("adb komutu zaman aşımına uğradı: " + " ".join(args[:3]))
        if ikili:
            return p.stdout
        return (p.stdout + p.stderr).decode("utf-8", errors="replace")
    def sh(self, komut, zaman_asimi=20, oturum="islem"):
        if not self.seri:
            return self.calistir(["shell", komut], zaman_asimi)
        for deneme in range(2):
            with self._oturum_kilidi:
                k = self._oturumlar.get(oturum)
                if not k or not k.canli() or k.seri != self.seri:
                    if k:
                        k.kapat()
                    k = self._oturumlar[oturum] = KabukOturumu(self.adb, self.seri)
            try:
                return k.calistir(komut, zaman_asimi)
            except RuntimeError:
                k.kapat()
                if deneme:
                    raise
    def kapat(self):
        for k in self._oturumlar.values():
            k.kapat()
        self._oturumlar.clear()
    def cihazlar(self):
        cikti = self.calistir(["devices", "-l"], seri_kullan=False)
        liste, gorulen = [], set()
        for ln in cikti.splitlines()[1:]:
            parca = ln.split()
            if len(parca) >= 2 and parca[1] == "device":
                bilgi = dict(p.split(":", 1) for p in parca[2:] if ":" in p)
                kimlik = (bilgi.get("product"), bilgi.get("model"), bilgi.get("device"))
                if kimlik != (None, None, None) and kimlik in gorulen:
                    continue
                gorulen.add(kimlik)
                liste.append((parca[0], bilgi.get("model", "")))
        return liste
    def baglan(self, adres):
        return self.calistir(["connect", adres], 20, seri_kullan=False).strip()
    def eslestir(self, adres, kod):
        return self.calistir(["pair", adres, kod], 30, seri_kullan=False).strip()
    def tus(self, kod):
        self.sh(f"input keyevent {kod}")
    def dokun(self, x, y, sonra=0.0):
        self.sh(f"input tap {int(x)} {int(y)}" + (f"; sleep {sonra}" if sonra else ""))
    def kaydir(self, x1, y1, x2, y2, ms=250):
        self.sh(f"input swipe {int(x1)} {int(y1)} {int(x2)} {int(y2)} {ms}")
    def durum_oku(self):
        c = self.sh("dumpsys notification --noredact 2>/dev/null | sed -n '/^  Notification List:/,/^  [^ ]/p';"
                    " echo @@AYIR@@;"
                    " dumpsys telephony.registry 2>/dev/null | grep -E 'mCallState=|mCallIncomingNumber='",
                    20, "yoklama")
        if "@@AYIR@@" not in c:
            raise RuntimeError(c.strip()[:120] or "telefon yanıt vermiyor")
        bildirim, tel = c.split("@@AYIR@@", 1)
        return bildirimleri_ayristir(bildirim), arama_durumu_ayristir(tel)
    def arama_durumu(self):
        return arama_durumu_ayristir(self.sh("dumpsys telephony.registry 2>/dev/null | grep -E 'mCallState='"))[0]
    def ekran_durumu(self):
        c = self.sh("dumpsys power 2>/dev/null | grep mWakefulness=;"
                    " dumpsys window 2>/dev/null | grep -E 'isKeyguardShowing=|mDreamingLockscreen='")
        return "mWakefulness=Awake" in c, ("isKeyguardShowing=true" in c or "mDreamingLockscreen=true" in c)
    def kilidi_ac(self):
        uyanik, kilitli = self.ekran_durumu()
        if not uyanik:
            self.sh("input keyevent KEYCODE_WAKEUP; sleep 0.3")
        if not kilitli:
            return not uyanik
        self.sh("wm dismiss-keyguard; sleep 0.7")
        if not self.ekran_durumu()[1]:
            return not uyanik
        if not self.pin:
            if not uyanik:
                self.tus("KEYCODE_SLEEP")
            raise KilitHatasi("Telefon kilitli.")
        self.sh(f"input text {shlex.quote(self.pin)}; input keyevent KEYCODE_ENTER; sleep 0.9")
        if self.ekran_durumu()[1]:
            self.pin = None
            if not uyanik:
                self.tus("KEYCODE_SLEEP")
            raise KilitHatasi("PIN kabul edilmedi.")
        return not uyanik
    def _kilit_acik(self, is_, tekrar_kilitle=True):
        with self.islem_kilidi:
            uyuyordu = self.kilidi_ac()
            try:
                return is_()
            finally:
                if tekrar_kilitle and uyuyordu:
                    self.sh("sleep 0.3; input keyevent KEYCODE_SLEEP")
    def adbkeyboard_var(self):
        if self._adbkeyboard is None:
            self._adbkeyboard = "com.android.adbkeyboard" in self.sh("ime list -s")
        return self._adbkeyboard
    ADB_IME = "com.android.adbkeyboard/.AdbIME"
    def _ime_ac(self):
        if not self.adbkeyboard_var():
            return None
        onceki = self.sh("settings get secure default_input_method").strip()
        if "adbkeyboard" not in onceki:
            self.sh(f"ime set {self.ADB_IME} >/dev/null; sleep 0.3")
        return onceki
    def _ime_geri(self, onceki):
        if onceki and "adbkeyboard" not in onceki and onceki != "null":
            self.sh(f"ime set {onceki} >/dev/null")
    def _yaz_dogrudan(self, metin):
        if self.adbkeyboard_var():
            b64 = base64.b64encode(metin.encode("utf-8")).decode()
            self.sh(f"am broadcast -a ADB_INPUT_B64 --es msg {b64} >/dev/null; sleep 0.3")
            return
        metin = latinlestir(metin).encode("ascii", "ignore").decode()
        komutlar = []
        for i, satir in enumerate(metin.split("\n")):
            if i:
                komutlar.append("input keyevent KEYCODE_ENTER")
            if satir:
                komutlar.append("input text " + shlex.quote(satir.replace(" ", "%s")))
        if komutlar:
            self.sh("; ".join(komutlar))
    def yaz(self, metin):
        onceki = self._ime_ac()
        try:
            self._yaz_dogrudan(metin)
        finally:
            self._ime_geri(onceki)
    def odak_penceresi(self):
        m = re.search(r"mCurrentFocus=Window\{\S+ \S+ ([^}]+)\}",
                      self.sh("dumpsys window 2>/dev/null | grep mCurrentFocus="))
        return m.group(1) if m else "?"
    def _gonder_dugmesine_bas(self, metin):
        parca = norm(metin.strip().splitlines()[0][:20]) if metin.strip() else ""
        dugumler = self.ui_dugumleri()
        alan = next((d for d in dugumler if "EditText" in d["sinif"] and parca
                     and parca in norm(d["yazi"])), None)
        if not alan:
            return True, "yazi kutusu bosaldi"
        digerleri = [d for d in dugumler if "EditText" not in d["sinif"]]
        gonder = next((d for d in digerleri if re.search(r"[:/](send|send_button|btn_send|sendbutton)$",
                                                          d["kimlik"])), None) \
            or self._dugme_bul(digerleri, GONDER_KELIMELERI, alan["y"])
        if not gonder:
            return False, "gonder dugmesi bulunamadi"
        self.dokun(gonder["x"], gonder["y"], 0.6)
        gunluk(f"  gonder dugmesine basildi: {gonder['kimlik'] or gonder['aciklama'] or gonder['yazi']}")
        return True, "gonder dugmesine basildi"
    def ui_dugumleri(self, once=""):
        c = self.sh((once + "; " if once else "") +
                    "uiautomator dump /sdcard/_pcctl.xml >/dev/null 2>&1; cat /sdcard/_pcctl.xml", 30)
        bas, son = c.find("<?xml"), c.rfind("</hierarchy>")
        if bas < 0 or son < 0:
            return []
        try:
            kok = ET.fromstring(c[bas:son + len("</hierarchy>")])
        except ET.ParseError:
            return []
        dugumler = []
        for d in kok.iter("node"):
            m = re.match(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", d.get("bounds", ""))
            if not m:
                continue
            x1, y1, x2, y2 = map(int, m.groups())
            dugumler.append({
                "yazi": d.get("text", ""),
                "aciklama": d.get("content-desc", ""),
                "sinif": d.get("class", ""),
                "x": (x1 + x2) / 2,
                "y": (y1 + y2) / 2,
                "kutu": (x1, y1, x2, y2),
                "kimlik": d.get("resource-id", ""),
            })
        return dugumler
    PERDE_AC = "cmd statusbar expand-notifications; sleep 0.6"
    def _perdeyi_kapat(self):
        self.sh("cmd statusbar collapse")
    @staticmethod
    def _bildirimi_bul(dugumler, b):
        aranan = [norm(x.splitlines()[0]) for x in (b.get("title"), (b.get("text") or "")[:40]) if x]
        for tam in (True, False):
            for h in aranan:
                if not h or (not tam and len(h) < 4):
                    continue
                for d in dugumler:
                    for alan in (norm(d["yazi"]), norm(d["aciklama"])):
                        if (alan == h) if tam else (h in alan):
                            return d
        return None
    @staticmethod
    def _dugme_bul(dugumler, kelimeler, yakin_y=None):
        adaylar = []
        for d in dugumler:
            etiket = norm(d["yazi"] or d["aciklama"])
            if not etiket or len(etiket) > 30:
                continue
            if any(etiket == k or etiket.startswith(k) for k in kelimeler):
                adaylar.append(d)
        if not adaylar:
            return None
        if yakin_y is None:
            return adaylar[0]
        return min(adaylar, key=lambda d: (d["y"] < yakin_y - 20, abs(d["y"] - yakin_y)))
    def _perdede_dugme(self, b, kelimeler):
        dugumler = self.ui_dugumleri(self.PERDE_AC)
        hedef = self._bildirimi_bul(dugumler, b)
        if not hedef:
            return None, None, dugumler
        dugme = self._dugme_bul(dugumler, kelimeler, hedef["y"])
        if not dugme:
            dugumler = self.ui_dugumleri(
                f"input swipe {int(hedef['x'])} {int(hedef['y'])} {int(hedef['x'])} {int(hedef['y']) + 300} 200;"
                " sleep 0.4")
            hedef = self._bildirimi_bul(dugumler, b) or hedef
            dugme = self._dugme_bul(dugumler, kelimeler, hedef["y"])
        return hedef, dugme, dugumler
    def bildirimi_yanitla(self, b, metin):
        def is_():
            gunluk(f"YANIT: {b['pkg']} ({len(metin)} karakter)")
            onceki = self._ime_ac()
            try:
                hedef, dugme, _ = self._perdede_dugme(b, YANITLA_KELIMELERI)
                gunluk(f"  bildirim: {'bulundu' if hedef else 'YOK'}, yanit dugmesi: "
                       f"{(dugme['yazi'] or dugme['aciklama']) if dugme else 'YOK'}")
                if not hedef:
                    return False, "Bildirim telefonda bulunamadı."
                if not dugme:
                    return False, "Bu bildirimde 'Yanıtla' düğmesi yok."
                self.dokun(dugme["x"], dugme["y"], 0.8)
                gunluk(f"  yanita basildi, odak: {self.odak_penceresi()}")
                self._yaz_dogrudan(metin)
                self.sh("sleep 0.2; input keyevent KEYCODE_ENTER; sleep 0.7")
                tamam, aciklama = self._gonder_dugmesine_bas(metin)
                gunluk(f"  sonuc: {aciklama}")
                if not tamam:
                    return False, "Mesaj yazıldı ama gönderilemedi; telefondan gönderin."
                return True, "Yanıt gönderildi."
            finally:
                self._ime_geri(onceki)
                self._perdeyi_kapat()
        return self._kilit_acik(is_)
    def bildirim_dugmesine_bas(self, b, etiket):
        def is_():
            try:
                _, dugme, _ = self._perdede_dugme(b, [norm(etiket)])
                if not dugme:
                    return False, f"'{etiket}' düğmesi bulunamadı."
                self.dokun(dugme["x"], dugme["y"], 0.4)
                return True, f"'{etiket}' basıldı."
            finally:
                self._perdeyi_kapat()
        return self._kilit_acik(is_)
    def bildirimi_ac(self, b):
        def is_():
            dugumler = self.ui_dugumleri(self.PERDE_AC)
            hedef = self._bildirimi_bul(dugumler, b)
            if hedef:
                self.dokun(hedef["x"], hedef["y"])
                return True, "Bildirim telefonda açıldı."
            self.sh(f"cmd statusbar collapse; monkey -p {b['pkg']} -c android.intent.category.LAUNCHER 1")
            return True, "Uygulama açıldı."
        return self._kilit_acik(is_, tekrar_kilitle=False)
    def bildirimi_kapat(self, b):
        def is_():
            try:
                dugumler = self.ui_dugumleri(self.PERDE_AC)
                hedef = self._bildirimi_bul(dugumler, b)
                if not hedef:
                    return False, "Bildirim telefonda bulunamadı."
                genislik = max(d["kutu"][2] for d in dugumler)
                self.sh(f"input swipe {int(genislik * 0.25)} {int(hedef['y'])} {int(genislik * 0.98)}"
                        f" {int(hedef['y'])} 200; sleep 0.4")
                return True, "Bildirim silindi."
            finally:
                self._perdeyi_kapat()
        return self._kilit_acik(is_)
    def aramayi_cevapla(self):
        with self.islem_kilidi:
            c = self.sh("input keyevent KEYCODE_HEADSETHOOK; sleep 1;"
                        " dumpsys telephony.registry 2>/dev/null | grep -E 'mCallState='")
            if arama_durumu_ayristir(c)[0] == 2:
                return True, "Arama cevaplandı."
            for once in ("", self.PERDE_AC):
                d = self._dugme_bul(self.ui_dugumleri(once), CEVAPLA_KELIMELERI)
                if d:
                    self.dokun(d["x"], d["y"])
                    return True, "Arama cevaplandı."
            self._perdeyi_kapat()
            return False, "Cevaplanamadı; telefondan cevaplayın."
    def aramayi_kapat(self):
        with self.islem_kilidi:
            c = self.sh("input keyevent KEYCODE_ENDCALL; sleep 0.8;"
                        " dumpsys telephony.registry 2>/dev/null | grep -E 'mCallState='")
            if arama_durumu_ayristir(c)[0] == 0:
                return True, "Arama sonlandırıldı."
            d = self._dugme_bul(self.ui_dugumleri(), REDDET_KELIMELERI)
            if d:
                self.dokun(d["x"], d["y"])
                return True, "Arama sonlandırıldı."
            return False, "Kapatılamadı; telefondan kapatın."
    def ara(self, numara):
        return self._kilit_acik(lambda: (self.sh(
            f"am start -a android.intent.action.CALL -d tel:{shlex.quote(numara)}"),
            (True, f"{numara} aranıyor..."))[1], tekrar_kilitle=False)
    def sms_gonder(self, numara, metin):
        def is_():
            dugumler = self.ui_dugumleri(
                f"am start -a android.intent.action.SENDTO -d sms:{shlex.quote(numara)}; sleep 1.8")
            alan = next((d for d in dugumler if "EditText" in d["sinif"] and d["y"] > 400), None)
            if alan:
                self.dokun(alan["x"], alan["y"], 0.3)
            self.yaz(metin)
            dugumler = self.ui_dugumleri("sleep 0.3")
            gonder = self._dugme_bul([d for d in dugumler if "EditText" not in d["sinif"]],
                                     ["gonder", "send", "sms gonder", "send sms", "mesaj gonder"])
            if gonder:
                self.dokun(gonder["x"], gonder["y"])
                return True, "SMS gönderildi."
            return False, "Mesaj yazıldı ama gönder düğmesi bulunamadı; telefondan gönderin."
        return self._kilit_acik(is_)
    def pil(self):
        cikti = self.sh("dumpsys battery", 10, "yoklama")
        seviye = re.search(r"level: (\d+)", cikti)
        sarj = re.search(r"(AC|USB|Wireless) powered: true", cikti)
        if not seviye:
            return "?"
        return f"%{seviye.group(1)}" + (" (şarjda)" if sarj else "")
    def ekran_goruntusu(self, yol):
        veri = self.calistir(["exec-out", "screencap", "-p"], 20, ikili=True)
        if not veri.startswith(b"\x89PNG"):
            raise RuntimeError("Ekran görüntüsü alınamadı.")
        with open(yol, "wb") as f:
            f.write(veri)
def arama_bildirimi_mi(b):
    return any(p in b["pkg"] for p in ("dialer", "telecom", "incallui", ".phone", "contacts"))
MESAJ_UYGULAMALARI = ("whatsapp", "telegram", "messaging", "mms", "orca", "instagram", "discord",
                      "signal", "viber", "snapchat", "line", "skype", "teams", "slack")
class Baloncuk:
    BOYUT = 64
    SAYDAM = "#010203"
    ARKA = "#202124"
    KART = "#2d2e31"
    YAZI = "#e8eaed"
    SOLUK = "#9aa0a6"
    MAVI = "#8ab4f8"
    YESIL = "#1e8e3e"
    KIRMIZI = "#d93025"
    def __init__(self, uyg):
        self.uyg = uyg
        self.kok = uyg.kok
        self.panel = None
        self.onizleme = None
        self.taslaklar = {}
        self.yanit_acik = set()
        self.siliniyor = {}
        self.arama = (0, "")
        self._nabiz = False
        self.panel_gen = uyg.ayar.get("panel_gen", 378)
        self.panel_yuk = uyg.ayar.get("panel_yuk")
        self._surukle = None
        self.pencere = tk.Toplevel(self.kok)
        self.pencere.overrideredirect(True)
        self.pencere.attributes("-topmost", True)
        if sys.platform == "win32":
            self.pencere.attributes("-transparentcolor", self.SAYDAM)
        self.pencere.configure(background=self.SAYDAM)
        b = self.BOYUT + 8
        self.tuval = tk.Canvas(self.pencere, width=b, height=b, background=self.SAYDAM,
                               highlightthickness=0, cursor="hand2")
        self.tuval.pack()
        self.tuval.bind("<ButtonPress-1>", self._bas)
        self.tuval.bind("<B1-Motion>", self._suruklen)
        self.tuval.bind("<ButtonRelease-1>", self._birak)
        self.tuval.bind("<Button-3>", self._sag_menu)
        sw, sh = self.kok.winfo_screenwidth(), self.kok.winfo_screenheight()
        x, y = uyg.ayar.get("balon_konum", (sw - b - 12, sh // 3))
        x, y = min(max(0, x), sw - b), min(max(0, y), sh - b)
        self.pencere.geometry(f"{b}x{b}+{x}+{y}")
        self.ciz()
        self._ustte_tut()
    def _sayi(self):
        return sum(1 for b in self.uyg.bildirimler.values()
                   if not b["flags"] & (FLAG_ONGOING | FLAG_FOREGROUND))
    def ciz(self):
        t, r = self.tuval, self.BOYUT
        t.delete("all")
        durum = self.arama[0]
        if durum == 1:
            renk, simge = (self.YESIL if self._nabiz else "#34a853"), "📞"
        elif durum == 2:
            renk, simge = self.YESIL, "🟢"
        else:
            renk, simge = "#1a73e8", "📱"
        t.create_oval(2, 2, r + 2, r + 2, fill=renk, outline="white", width=2)
        t.create_text(r / 2 + 2, r / 2 + 2, text=simge, font=("Segoe UI Emoji", 22), fill="white")
        n = self._sayi()
        if n and durum == 0:
            t.create_oval(r - 18, 0, r + 6, 24, fill=self.KIRMIZI, outline="white", width=2)
            t.create_text(r - 6, 12, text=str(n) if n < 100 else "99+", fill="white",
                          font=("Segoe UI", 9, "bold"))
        if not self.uyg.adb.seri:
            t.create_oval(r - 16, r - 16, r + 4, r + 4, fill="#5f6368", outline="white", width=2)
            t.create_text(r - 6, r - 6, text="!", fill="white", font=("Segoe UI", 9, "bold"))
    def _ustte_tut(self):
        try:
            for p in (self.pencere, self.panel, self.onizleme):
                if p and p.winfo_exists():
                    p.attributes("-topmost", True)
                    p.lift()
            if self.arama[0] == 1:
                self._nabiz = not self._nabiz
                self.ciz()
            self.kok.after(700 if self.arama[0] == 1 else 2000, self._ustte_tut)
        except tk.TclError:
            pass
    def _bas(self, e):
        self._surukle = (e.x_root, e.y_root, self.pencere.winfo_x(), self.pencere.winfo_y(), False)
    def _suruklen(self, e):
        if not self._surukle:
            return
        x0, y0, px, py, _ = self._surukle
        dx, dy = e.x_root - x0, e.y_root - y0
        if abs(dx) + abs(dy) > 4:
            self._surukle = (x0, y0, px, py, True)
            self.pencere.geometry(f"+{px + dx}+{py + dy}")
            self._onizleme_kapat()
            if self.panel:
                self._panel_konumla()
    def _birak(self, e):
        if not self._surukle:
            return
        tasindi = self._surukle[4]
        self._surukle = None
        if not tasindi:
            self.panel_ac_kapa()
            return
        sw, sh = self.kok.winfo_screenwidth(), self.kok.winfo_screenheight()
        b = self.BOYUT + 8
        x, y = self.pencere.winfo_x(), self.pencere.winfo_y()
        x = 6 if x + b / 2 < sw / 2 else sw - b - 6
        y = min(max(6, y), sh - b - 50)
        self.pencere.geometry(f"+{x}+{y}")
        self.uyg.ayar["balon_konum"] = (x, y)
        ayar_yaz(self.uyg.ayar)
        if self.panel:
            self._panel_konumla()
    def _sag_menu(self, e):
        m = tk.Menu(self.pencere, tearoff=0)
        m.add_command(label="Paneli aç/kapat", command=self.panel_ac_kapa)
        m.add_command(label="Ana pencereyi göster", command=self._ana_pencere)
        m.add_command(label="Telefon ekranını aç", command=self.uyg._scrcpy_ac)
        m.add_separator()
        m.add_command(label="Baloncuğu gizle", command=lambda: self.uyg.balon_degistir(False))
        m.add_command(label="Programdan çık", command=self.uyg._kapat)
        m.tk_popup(e.x_root, e.y_root)
    def _ana_pencere(self):
        self.kok.deiconify()
        self.kok.lift()
        self.kok.focus_force()
    def kapat(self):
        for p in (self.panel, self.onizleme, self.pencere):
            try:
                if p:
                    p.destroy()
            except tk.TclError:
                pass
        self.panel = self.onizleme = None
    def _yan_konum(self, gen, yuk):
        sw, sh = self.kok.winfo_screenwidth(), self.kok.winfo_screenheight()
        bx, by = self.pencere.winfo_x(), self.pencere.winfo_y()
        b = self.BOYUT + 8
        x = bx - gen - 6 if bx + b / 2 > sw / 2 else bx + b + 6
        y = min(max(6, by), sh - yuk - 50)
        return x, y
    def yeni_bildirim(self, b):
        if self.panel:
            return
        self._onizleme_kapat()
        k = tk.Toplevel(self.kok)
        k.overrideredirect(True)
        k.attributes("-topmost", True)
        k.configure(background=self.ARKA, highlightbackground=self.MAVI, highlightthickness=1)
        cer = tk.Frame(k, background=self.ARKA, padx=10, pady=8, cursor="hand2")
        cer.pack(fill="both")
        tk.Label(cer, text=uygulama_adi(b["pkg"]), fg=self.MAVI, bg=self.ARKA,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w")
        tk.Label(cer, text=b["title"][:50], fg="white", bg=self.ARKA,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w")
        tk.Label(cer, text=(b["text"] or "")[:140], fg=self.YAZI, bg=self.ARKA, wraplength=260,
                 justify="left", font=("Segoe UI", 9)).pack(anchor="w")
        tk.Label(cer, text="Yanıtlamak / silmek için tıklayın", fg=self.SOLUK, bg=self.ARKA,
                 font=("Segoe UI", 7)).pack(anchor="w", pady=(4, 0))
        for w in [cer] + list(cer.winfo_children()):
            w.bind("<Button-1>", lambda e: (self._onizleme_kapat(), self.panel_ac_kapa(ac=True)))
        k.update_idletasks()
        gen, yuk = 290, k.winfo_reqheight()
        x, y = self._yan_konum(gen, yuk)
        k.geometry(f"{gen}x{yuk}+{x}+{y}")
        self.onizleme = k
        self._onizleme_zaman = k.after(7000, self._onizleme_kapat)
        self.ciz()
    def _onizleme_kapat(self):
        if self.onizleme:
            try:
                self.onizleme.destroy()
            except tk.TclError:
                pass
            self.onizleme = None
    def panel_ac_kapa(self, ac=None):
        if self.panel and ac is not True:
            self.panel.destroy()
            self.panel = None
            return
        if self.panel:
            self.yenile()
            return
        self._onizleme_kapat()
        p = tk.Toplevel(self.kok)
        p.overrideredirect(True)
        p.attributes("-topmost", True)
        p.configure(background=self.ARKA, highlightbackground="#5f6368", highlightthickness=1)
        p.bind("<Escape>", lambda e: self.panel_ac_kapa())
        bas = tk.Frame(p, background=self.ARKA, padx=10, pady=8)
        bas.pack(fill="x")
        self.panel_baslik = tk.Label(bas, text="", fg="white", bg=self.ARKA, font=("Segoe UI", 11, "bold"))
        self.panel_baslik.pack(side="left")
        for metin, komut in (("✕", self.panel_ac_kapa), ("⧉", self._ana_pencere),
                             ("📱", self.uyg._scrcpy_ac)):
            tk.Button(bas, text=metin, command=komut, relief="flat", bg=self.ARKA, fg=self.YAZI,
                      activebackground=self.KART, activeforeground="white", bd=0,
                      font=("Segoe UI Emoji", 10), cursor="hand2").pack(side="right", padx=2)
        govde = tk.Frame(p, background=self.ARKA)
        govde.pack(fill="both", expand=True)
        self.panel_tuval = tk.Canvas(govde, background=self.ARKA, highlightthickness=0, width=self.panel_gen - 18)
        kay = ttk.Scrollbar(govde, orient="vertical", command=self.panel_tuval.yview)
        self.panel_tuval.configure(yscrollcommand=kay.set)
        kay.pack(side="right", fill="y")
        self.panel_tuval.pack(side="left", fill="both", expand=True)
        self.kartlar = tk.Frame(self.panel_tuval, background=self.ARKA)
        self._kart_penceresi = self.panel_tuval.create_window((0, 0), window=self.kartlar, anchor="nw",
                                                              width=self.panel_gen - 18)
        self.kartlar.bind("<Configure>", lambda e: self.panel_tuval.configure(
            scrollregion=self.panel_tuval.bbox("all")))
        p.bind("<Enter>", lambda e: p.bind_all("<MouseWheel>", self._tekerlek))
        p.bind("<Leave>", lambda e: p.unbind_all("<MouseWheel>"))
        self.panel = p
        self.tutamac = tk.Label(p, text="◢", fg=self.SOLUK, bg=self.ARKA, font=("Segoe UI", 11))
        self.tutamac.bind("<ButtonPress-1>", self._boyut_bas)
        self.tutamac.bind("<B1-Motion>", self._boyut_suruk)
        self.tutamac.bind("<ButtonRelease-1>", self._boyut_birak)
        self.yenile()
    def _tekerlek(self, e):
        if self.panel:
            self.panel_tuval.yview_scroll(int(-e.delta / 120), "units")
    def _panel_solda(self):
        return self.pencere.winfo_x() + self.BOYUT / 2 > self.kok.winfo_screenwidth() / 2
    def _panel_konumla(self):
        if not self.panel:
            return
        sh = self.kok.winfo_screenheight()
        if self.panel_yuk:
            yuk = min(self.panel_yuk, sh - 60)
        else:
            self.kartlar.update_idletasks()
            yuk = min(max(160, self.kartlar.winfo_reqheight() + 50), int(sh * 0.7))
        gen = self.panel_gen
        x, y = self._yan_konum(gen, yuk)
        self.panel.geometry(f"{gen}x{yuk}+{x}+{y}")
        self.panel_tuval.itemconfigure(self._kart_penceresi, width=gen - 18)
        solda = self._panel_solda()
        self.tutamac.configure(text="◣" if solda else "◢", cursor="size_ne_sw" if solda else "size_nw_se")
        self.tutamac.place(relx=0 if solda else 1, rely=1, anchor="sw" if solda else "se")
    def _boyut_bas(self, e):
        self._boyut = (e.x_root, e.y_root, self.panel.winfo_width(), self.panel.winfo_height())
    def _boyut_suruk(self, e):
        x0, y0, g0, h0 = self._boyut
        dx = e.x_root - x0
        sw, sh = self.kok.winfo_screenwidth(), self.kok.winfo_screenheight()
        self.panel_gen = int(min(max(300, g0 - dx if self._panel_solda() else g0 + dx), sw * 0.8))
        self.panel_yuk = int(min(max(200, h0 + e.y_root - y0), sh - 60))
        self._panel_konumla()
    def _boyut_birak(self, e):
        self.uyg.ayar["panel_gen"], self.uyg.ayar["panel_yuk"] = self.panel_gen, self.panel_yuk
        ayar_yaz(self.uyg.ayar)
        self.yenile()
    def _dugme(self, ust, metin, komut, renk=None):
        renk = renk or "#3c4043"
        return tk.Button(ust, text=metin, command=komut, relief="flat", bg=renk, fg="white",
                         activebackground=renk, activeforeground="white", bd=0, padx=8, pady=2,
                         font=("Segoe UI", 9), cursor="hand2")
    def yenile(self):
        self.ciz()
        if not self.panel:
            return
        try:
            odak = self.panel.focus_get()
        except (KeyError, tk.TclError):
            odak = None
        if isinstance(odak, tk.Entry) and str(odak).startswith(str(self.kartlar)):
            return
        for w in self.kartlar.winfo_children():
            w.destroy()
        simdi = time.time()
        self.siliniyor = {k: t for k, t in self.siliniyor.items() if simdi - t < 8}
        if self.arama[0]:
            self._arama_karti()
        liste = [b for b in sorted(self.uyg.bildirimler.values(), key=lambda b: b["when"], reverse=True)
                 if not b["flags"] & (FLAG_ONGOING | FLAG_FOREGROUND)
                 and not (self.arama[0] and arama_bildirimi_mi(b))]
        cihaz = self.uyg.adb.seri
        self.panel_baslik.configure(
            text=f"📱 {len(liste)} bildirim" if cihaz else "📱 Telefon bağlı değil")
        if not liste and not self.arama[0]:
            tk.Label(self.kartlar, text="Yeni bildirim yok 🎉" if cihaz else
                     "Telefonu bağlamak için programı terminalden açın.",
                     fg=self.SOLUK, bg=self.ARKA, font=("Segoe UI", 10), pady=30).pack(fill="x")
        for b in liste:
            self._bildirim_karti(b)
        self._panel_konumla()
    def _arama_karti(self):
        durum, arayan = self.arama
        k = tk.Frame(self.kartlar, background="#0d3b1e", padx=10, pady=10)
        k.pack(fill="x", padx=8, pady=(4, 6))
        baslik = "📞 Gelen arama" if durum == 1 else "🟢 Görüşmede"
        tk.Label(k, text=baslik, fg="#81c995", bg="#0d3b1e", font=("Segoe UI", 9, "bold")).pack(anchor="w")
        tk.Label(k, text=arayan, fg="white", bg="#0d3b1e", font=("Segoe UI", 14, "bold")).pack(anchor="w")
        s = tk.Frame(k, background="#0d3b1e")
        s.pack(fill="x", pady=(8, 0))
        ses_acik = self.uyg.ses_sureci is not None and self.uyg.ses_sureci.poll() is None
        if durum == 1:
            self._dugme(s, "📞 Cevapla", self.uyg._cevapla, self.YESIL).pack(side="left")
            self._dugme(s, "🎧 Cevapla + PC'den dinle", lambda: self.uyg._cevapla(ses=True),
                        "#1a73e8").pack(side="left", padx=4)
            self._dugme(s, "⛔ Reddet", self.uyg._reddet, self.KIRMIZI).pack(side="left")
        else:
            self._dugme(s, "⏹ Sesi durdur" if ses_acik else "🎧 Sesi PC'den dinle",
                        lambda: (self.uyg._ses_ac_kapa(), self.kok.after(300, self.yenile)),
                        "#1a73e8").pack(side="left")
            self._dugme(s, "⛔ Kapat", self.uyg._reddet, self.KIRMIZI).pack(side="left", padx=4)
    def _bildirim_karti(self, b):
        anahtar = b["key"]
        siliniyor = anahtar in self.siliniyor
        k = tk.Frame(self.kartlar, background=self.KART, padx=10, pady=8)
        k.pack(fill="x", padx=8, pady=3)
        ust = tk.Frame(k, background=self.KART)
        ust.pack(fill="x")
        tk.Label(ust, text=uygulama_adi(b["pkg"]), fg=self.MAVI, bg=self.KART,
                 font=("Segoe UI", 8, "bold")).pack(side="left")
        if b["when"] > 1e11:
            tk.Label(ust, text=datetime.fromtimestamp(b["when"] / 1000).strftime("%H:%M"),
                     fg=self.SOLUK, bg=self.KART, font=("Segoe UI", 8)).pack(side="left", padx=6)
        if not siliniyor:
            sil = tk.Label(ust, text="🗑", fg=self.SOLUK, bg=self.KART, cursor="hand2",
                           font=("Segoe UI Emoji", 10))
            sil.pack(side="right")
            sil.bind("<Button-1>", lambda e: self._sil(b))
        tk.Label(k, text=b["title"][:60], fg="white" if not siliniyor else self.SOLUK, bg=self.KART,
                 font=("Segoe UI", 10, "bold"), anchor="w", justify="left",
                 wraplength=self.panel_gen - 58).pack(fill="x")
        tk.Label(k, text=(b["text"] or "")[:400], fg=self.YAZI if not siliniyor else self.SOLUK,
                 bg=self.KART, font=("Segoe UI", 9), anchor="w", justify="left",
                 wraplength=self.panel_gen - 58).pack(fill="x")
        if siliniyor:
            tk.Label(k, text="Telefondan siliniyor...", fg=self.SOLUK, bg=self.KART,
                     font=("Segoe UI", 8, "italic")).pack(anchor="w")
            return
        yanitlanabilir = any(norm(a).startswith(tuple(YANITLA_KELIMELERI)) for a in b["actions"])
        mesaj = yanitlanabilir and any(m in b["pkg"] for m in MESAJ_UYGULAMALARI)
        eylemler = tk.Frame(k, background=self.KART)
        eylemler.pack(fill="x", pady=(6, 0))
        if yanitlanabilir and not mesaj and anahtar not in self.yanit_acik:
            self._dugme(eylemler, "↩ Yanıtla", lambda: (self.yanit_acik.add(anahtar), self.yenile()),
                        "#1a73e8").pack(side="left", padx=(0, 4))
        self._dugme(eylemler, "Telefonda aç", lambda: self.uyg._secili_islem("ac", b)).pack(side="left")
        for etiket in b["actions"][:3]:
            if norm(etiket).startswith(tuple(YANITLA_KELIMELERI)):
                continue
            self._dugme(eylemler, etiket[:18],
                        lambda e=etiket: self.uyg._arka(lambda: self.uyg.adb.bildirim_dugmesine_bas(b, e))
                        ).pack(side="left", padx=(4, 0))
        if mesaj or anahtar in self.yanit_acik:
            var = self.taslaklar.setdefault(anahtar, tk.StringVar())
            satir = tk.Frame(k, background=self.KART)
            satir.pack(fill="x", pady=(6, 0))
            giris = tk.Entry(satir, textvariable=var, relief="flat", bg="#3c4043", fg="white",
                             insertbackground="white", font=("Segoe UI", 10))
            giris.pack(side="left", fill="x", expand=True, ipady=4)
            def gonder(_=None, v=var):
                metin = v.get().strip()
                if not metin:
                    return
                v.set("")
                self.yanit_acik.discard(anahtar)
                self.uyg._secili_islem("yanitla", b, metin)
                self.panel.focus_set()
                self.kok.after(100, self.yenile)
            giris.bind("<Return>", gonder)
            self._dugme(satir, "➤", gonder, "#1a73e8").pack(side="left", padx=(4, 0))
            if anahtar in self.yanit_acik:
                giris.focus_set()
    def _sil(self, b):
        self.siliniyor[b["key"]] = time.time()
        self.uyg._secili_islem("kapat", b)
        self.yenile()
    def arama_degisti(self, durum, arayan):
        self.arama = (durum, arayan)
        self.ciz()
        if durum == 1:
            self.panel_ac_kapa(ac=True)
        elif self.panel:
            self.yenile()
class Uygulama:
    def __init__(self, kok):
        self.kok = kok
        self.adb = Adb()
        self.ayar = ayar_oku()
        self.adb.pin = pin_oku(self.ayar)
        self.kuyruk = queue.Queue()
        self.bildirimler = {}
        self.gorulen = set()
        self.ilk_yoklama = True
        self.arama_durumu = 0
        self.arama_kutusu = None
        self.ses_sureci = None
        self.toastlar = []
        self.calisiyor = True
        self.balon = None
        kok.title("Telefon Kontrol Merkezi")
        kok.geometry("1000x680")
        kok.minsize(820, 560)
        self._arayuz_kur()
        if self.ayar.get("baloncuk", True):
            self.balon_degistir(True)
        self._cihazlari_yenile()
        threading.Thread(target=self._yoklama_dongusu, daemon=True).start()
        kok.after(200, self._kuyrugu_isle)
        kok.protocol("WM_DELETE_WINDOW", self._kapat)
    def _arayuz_kur(self):
        stil = ttk.Style()
        try:
            stil.theme_use("vista" if sys.platform == "win32" else "clam")
        except tk.TclError:
            pass
        stil.configure("Treeview", rowheight=26)
        ust = ttk.Frame(self.kok, padding=8)
        ust.pack(fill="x")
        ttk.Label(ust, text="Cihaz:").pack(side="left")
        self.cihaz_kutu = ttk.Combobox(ust, state="readonly", width=42)
        self.cihaz_kutu.pack(side="left", padx=4)
        self.cihaz_kutu.bind("<<ComboboxSelected>>", lambda e: self._cihaz_sec())
        ttk.Button(ust, text="Yenile", command=self._cihazlari_yenile).pack(side="left")
        ttk.Button(ust, text="Wi-Fi ile bağlan", command=self._wifi_baglan).pack(side="left", padx=4)
        ttk.Button(ust, text="Eşleştir (Android 11+)", command=self._eslestir).pack(side="left")
        self.durum = ttk.Label(ust, text="Bağlı değil", foreground="#a33")
        self.durum.pack(side="right")
        govde = ttk.PanedWindow(self.kok, orient="horizontal")
        govde.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        sol = ttk.Frame(govde)
        govde.add(sol, weight=3)
        bas = ttk.Frame(sol)
        bas.pack(fill="x")
        ttk.Label(bas, text="Bildirimler", font=("Segoe UI", 11, "bold")).pack(side="left")
        self.kalici_gizle = tk.BooleanVar(value=True)
        ttk.Checkbutton(bas, text="Kalıcı bildirimleri gizle", variable=self.kalici_gizle,
                        command=self._listeyi_ciz).pack(side="right")
        self.toast_acik = tk.BooleanVar(value=False)
        ttk.Checkbutton(bas, text="Köşede kutu göster", variable=self.toast_acik).pack(side="right", padx=8)
        self.balon_var = tk.BooleanVar(value=self.ayar.get("baloncuk", True))
        ttk.Checkbutton(bas, text="Kayan baloncuk", variable=self.balon_var,
                        command=lambda: self.balon_degistir(self.balon_var.get())).pack(side="right")
        cerceve = ttk.Frame(sol)
        cerceve.pack(fill="both", expand=True, pady=4)
        self.liste = ttk.Treeview(cerceve, columns=("saat", "uyg", "baslik", "mesaj"), show="headings",
                                  selectmode="browse")
        for sutun, baslik, gen in (("saat", "Saat", 60), ("uyg", "Uygulama", 110),
                                   ("baslik", "Başlık", 170), ("mesaj", "Mesaj", 360)):
            self.liste.heading(sutun, text=baslik)
            self.liste.column(sutun, width=gen, stretch=(sutun == "mesaj"))
        kay = ttk.Scrollbar(cerceve, orient="vertical", command=self.liste.yview)
        self.liste.configure(yscrollcommand=kay.set)
        self.liste.pack(side="left", fill="both", expand=True)
        kay.pack(side="right", fill="y")
        self.liste.bind("<<TreeviewSelect>>", lambda e: self._ayrinti_goster())
        self.liste.bind("<Double-1>", lambda e: self._secili_islem("ac"))
        ayrinti = ttk.LabelFrame(sol, text="Seçili bildirim", padding=6)
        ayrinti.pack(fill="x")
        self.ayrinti_yazi = tk.Text(ayrinti, height=5, wrap="word", relief="flat",
                                    background=self.kok.cget("background"))
        self.ayrinti_yazi.pack(fill="x")
        self.ayrinti_yazi.configure(state="disabled")
        self.eylem_cerceve = ttk.Frame(ayrinti)
        self.eylem_cerceve.pack(fill="x", pady=(4, 0))
        yanit = ttk.Frame(ayrinti)
        yanit.pack(fill="x", pady=(6, 0))
        self.yanit_giris = ttk.Entry(yanit)
        self.yanit_giris.pack(side="left", fill="x", expand=True)
        self.yanit_giris.bind("<Return>", lambda e: self._secili_islem("yanitla"))
        ttk.Button(yanit, text="Yanıtla", command=lambda: self._secili_islem("yanitla")).pack(side="left", padx=4)
        ttk.Button(yanit, text="Telefonda aç", command=lambda: self._secili_islem("ac")).pack(side="left")
        ttk.Button(yanit, text="Kapat", command=lambda: self._secili_islem("kapat")).pack(side="left", padx=4)
        sag = ttk.Frame(govde, padding=(8, 0, 0, 0))
        govde.add(sag, weight=1)
        ekran = ttk.LabelFrame(sag, text="Ekran ve kontrol", padding=6)
        ekran.pack(fill="x")
        ttk.Button(ekran, text="📱 Telefon ekranını aç (scrcpy)", command=self._scrcpy_ac).pack(fill="x")
        izgara = ttk.Frame(ekran)
        izgara.pack(fill="x", pady=4)
        tuslar = [("◀ Geri", "KEYCODE_BACK"), ("⌂ Ana ekran", "KEYCODE_HOME"), ("▢ Son uyg.", "KEYCODE_APP_SWITCH"),
                  ("🔉 Ses -", "KEYCODE_VOLUME_DOWN"), ("🔊 Ses +", "KEYCODE_VOLUME_UP"), ("⏻ Güç", "KEYCODE_POWER"),
                  ("⏯ Oynat/Dur", "KEYCODE_MEDIA_PLAY_PAUSE"), ("🔔 Bildirim perdesi", None), ("📷 Ekran görüntüsü", "ss")]
        for i, (ad, kod) in enumerate(tuslar):
            if kod is None:
                komut = lambda: self._arka(lambda: self.adb.sh("cmd statusbar expand-notifications"))
            elif kod == "ss":
                komut = self._ekran_goruntusu
            else:
                komut = (lambda k=kod: self._arka(lambda: self.adb.tus(k)))
            ttk.Button(izgara, text=ad, command=komut).grid(row=i // 3, column=i % 3, sticky="ew", padx=1, pady=1)
        for c in range(3):
            izgara.columnconfigure(c, weight=1)
        ttk.Button(ekran, text="⌨ Telefona yazı gönder", command=self._yazi_gonder).pack(fill="x")
        arama = ttk.LabelFrame(sag, text="Arama", padding=6)
        arama.pack(fill="x", pady=8)
        self.arama_etiket = ttk.Label(arama, text="Arama yok")
        self.arama_etiket.pack(anchor="w")
        s = ttk.Frame(arama)
        s.pack(fill="x", pady=4)
        ttk.Button(s, text="📞 Cevapla", command=self._cevapla).pack(side="left", expand=True, fill="x")
        ttk.Button(s, text="⛔ Kapat/Reddet", command=self._reddet).pack(side="left", expand=True, fill="x", padx=2)
        self.ses_dugme = ttk.Button(arama, text="🎧 Arama sesini PC'den dinle", command=self._ses_ac_kapa)
        self.ses_dugme.pack(fill="x")
        ttk.Button(arama, text="☎ Numara ara", command=self._numara_ara).pack(fill="x", pady=(4, 0))
        mesaj = ttk.LabelFrame(sag, text="Mesaj", padding=6)
        mesaj.pack(fill="x")
        ttk.Button(mesaj, text="✉ Yeni SMS gönder", command=self._yeni_sms).pack(fill="x")
        self.pil_etiket = ttk.Label(sag, text="Pil: -")
        self.pil_etiket.pack(anchor="w", pady=(10, 0))
        ttk.Button(sag, text="🔒 Kayıtlı PIN'i sil", command=self._pin_unut).pack(fill="x", pady=(6, 0))
        self.alt = ttk.Label(self.kok, text="", relief="sunken", anchor="w", padding=(6, 2))
        self.alt.pack(fill="x", side="bottom")
    def _bilgi(self, metin):
        self.kuyruk.put(("bilgi", metin))
    def _arka(self, is_, sonra=None):
        def calis():
            try:
                sonuc = is_()
                if isinstance(sonuc, tuple) and len(sonuc) == 2:
                    self._bilgi(("✔ " if sonuc[0] else "✖ ") + sonuc[1])
                if sonra:
                    self.kuyruk.put(("cagir", sonra))
            except KilitHatasi as h:
                if "PIN" in str(h):
                    pin_kaydet(self.ayar, None)
                self.kuyruk.put(("pin", (is_, sonra, str(h))))
            except Exception as h:
                gunluk(f"HATA: {h}")
                self._bilgi("Hata: " + str(h))
        threading.Thread(target=calis, daemon=True).start()
    def _cihaz_gerekli(self):
        if not self.adb.seri:
            messagebox.showwarning("Cihaz yok", "Önce bir telefon bağlayın.")
            return False
        return True
    def _cihazlari_yenile(self):
        def is_():
            liste = self.adb.cihazlar()
            self.kuyruk.put(("cihazlar", liste))
        self._arka(is_)
    def _cihazlar_geldi(self, liste):
        self._cihaz_listesi = liste
        self.cihaz_kutu["values"] = [f"{m or 'Android'}  —  {s}" for s, m in liste]
        if not liste:
            self.adb.seri = None
            self.durum.configure(text="Bağlı cihaz yok", foreground="#a33")
            return
        secili = [s for s, _ in liste]
        idx = secili.index(self.adb.seri) if self.adb.seri in secili else 0
        self.cihaz_kutu.current(idx)
        self._cihaz_sec()
    def _cihaz_sec(self):
        i = self.cihaz_kutu.current()
        if i < 0:
            return
        seri, model = self._cihaz_listesi[i]
        if seri != self.adb.seri:
            self.adb.seri = seri
            self.adb._adbkeyboard = None
            self.bildirimler.clear()
            self.gorulen.clear()
            self.ilk_yoklama = True
            self._listeyi_ciz()
        self.durum.configure(text=f"Bağlı: {model or seri}", foreground="#2a7")
    def _wifi_baglan(self):
        adres = simpledialog.askstring(
            "Wi-Fi ile bağlan",
            "Telefonun IP:port adresi\n(Kablosuz hata ayıklama ekranında yazar, ör. 192.168.1.20:37123)",
            initialvalue=self.ayar.get("son_adres", ""), parent=self.kok)
        if not adres:
            return
        self.ayar["son_adres"] = adres
        ayar_yaz(self.ayar)
        self._arka(lambda: (True, self.adb.baglan(adres)), self._cihazlari_yenile)
    def _eslestir(self):
        adres = simpledialog.askstring("Eşleştir", "'Eşleme kodu ile cihaz eşle' ekranındaki IP:port",
                                       parent=self.kok)
        if not adres:
            return
        kod = simpledialog.askstring("Eşleştir", "6 haneli eşleme kodu", parent=self.kok)
        if not kod:
            return
        self._arka(lambda: (True, self.adb.eslestir(adres, kod)), self._cihazlari_yenile)
    def _yoklama_dongusu(self):
        sayac = 0
        while self.calisiyor:
            if self.adb.seri:
                try:
                    self.kuyruk.put(("veri", self.adb.durum_oku()))
                    if sayac % 60 == 0:
                        self.kuyruk.put(("pil", self.adb.pil()))
                    sayac += 1
                except Exception as h:
                    self.kuyruk.put(("koptu", str(h)))
                    time.sleep(3)
            time.sleep(YOKLAMA_ARALIGI)
    def _kuyrugu_isle(self):
        try:
            while True:
                tur, veri = self.kuyruk.get_nowait()
                if tur == "veri":
                    self._veri_geldi(*veri)
                elif tur == "cihazlar":
                    self._cihazlar_geldi(veri)
                elif tur == "bilgi":
                    self.alt.configure(text=f"{datetime.now():%H:%M:%S}  {veri}")
                elif tur == "pil":
                    self.pil_etiket.configure(text=f"Pil: {veri}")
                elif tur == "koptu":
                    self.durum.configure(text="Bağlantı sorunu", foreground="#a33")
                    self.alt.configure(text="Bağlantı hatası: " + veri)
                elif tur == "pin":
                    self._pin_iste(*veri)
                elif tur == "cagir":
                    veri()
        except queue.Empty:
            pass
        if self.calisiyor:
            self.kok.after(200, self._kuyrugu_isle)
    def _veri_geldi(self, bildirimler, arama):
        if self.adb.seri and "Bağlı:" not in self.durum.cget("text"):
            self._cihaz_sec()
        yeni = {}
        asil_paketler = {b["pkg"] for b in bildirimler if not b["flags"] & FLAG_GROUP_SUMMARY}
        for b in bildirimler:
            if b["flags"] & FLAG_GROUP_SUMMARY and (not b["text"] or b["pkg"] in asil_paketler):
                continue
            if not (b["title"] or b["text"]):
                continue
            yeni[b["key"]] = b
        for b in yeni.values():
            if b["imza"] not in self.gorulen:
                self.gorulen.add(b["imza"])
                kalici = b["flags"] & (FLAG_ONGOING | FLAG_FOREGROUND)
                if not self.ilk_yoklama and not kalici:
                    if self.balon:
                        self.balon.yeni_bildirim(b)
                    if self.toast_acik.get() or not self.balon:
                        self._toast_goster(b)
        self.ilk_yoklama = False
        degisti = set(yeni) != set(self.bildirimler) or any(
            yeni[k]["imza"] != self.bildirimler[k]["imza"] for k in yeni)
        self.bildirimler = yeni
        if degisti:
            self._listeyi_ciz()
        if self.balon:
            self.balon.yenile() if degisti else self.balon.ciz()
        self._arama_guncelle(*arama)
    def balon_degistir(self, acik):
        if acik and not self.balon:
            self.balon = Baloncuk(self)
        elif not acik and self.balon:
            self.balon.kapat()
            self.balon = None
        if hasattr(self, "balon_var"):
            self.balon_var.set(acik)
        self.ayar["baloncuk"] = acik
        ayar_yaz(self.ayar)
    def _listeyi_ciz(self):
        secili = self.liste.selection()
        self.liste.delete(*self.liste.get_children())
        sirali = sorted(self.bildirimler.values(), key=lambda b: b["when"], reverse=True)
        for b in sirali:
            if self.kalici_gizle.get() and b["flags"] & (FLAG_ONGOING | FLAG_FOREGROUND):
                continue
            saat = datetime.fromtimestamp(b["when"] / 1000).strftime("%H:%M") if b["when"] > 1e11 else ""
            mesaj = (b["text"] or "").replace("\n", "  ")
            self.liste.insert("", "end", iid=b["key"],
                              values=(saat, uygulama_adi(b["pkg"]), b["title"], mesaj))
        if secili and self.liste.exists(secili[0]):
            self.liste.selection_set(secili[0])
        self.kok.title(f"Telefon Kontrol Merkezi  ({len(self.liste.get_children())} bildirim)")
    def _secili_bildirim(self):
        s = self.liste.selection()
        return self.bildirimler.get(s[0]) if s else None
    def _ayrinti_goster(self):
        b = self._secili_bildirim()
        self.ayrinti_yazi.configure(state="normal")
        self.ayrinti_yazi.delete("1.0", "end")
        for w in self.eylem_cerceve.winfo_children():
            w.destroy()
        if b:
            self.ayrinti_yazi.insert("end", f"{uygulama_adi(b['pkg'])} • {b['title']}\n", )
            self.ayrinti_yazi.insert("end", b["text"])
            for etiket in b["actions"]:
                ttk.Button(self.eylem_cerceve, text=etiket,
                           command=lambda e=etiket, bb=b: self._arka(
                               lambda: self.adb.bildirim_dugmesine_bas(bb, e))).pack(side="left", padx=(0, 4))
        self.ayrinti_yazi.configure(state="disabled")
    def _secili_islem(self, islem, b=None, metin=None):
        b = b or self._secili_bildirim()
        if not b:
            return
        if islem == "yanitla":
            metin = metin if metin is not None else self.yanit_giris.get().strip()
            if not metin:
                self.yanit_giris.focus_set()
                return
            self.yanit_giris.delete(0, "end")
            self._bilgi("Yanıt gönderiliyor...")
            self._arka(lambda: self.adb.bildirimi_yanitla(b, metin))
        elif islem == "ac":
            self._arka(lambda: self.adb.bildirimi_ac(b))
        elif islem == "kapat":
            self._arka(lambda: self.adb.bildirimi_kapat(b))
    def _toast_goster(self, b):
        k = tk.Toplevel(self.kok)
        k.overrideredirect(True)
        k.attributes("-topmost", True)
        k.configure(background="#202124")
        cer = tk.Frame(k, background="#202124", padx=12, pady=10)
        cer.pack(fill="both", expand=True)
        tk.Label(cer, text=uygulama_adi(b["pkg"]), fg="#8ab4f8", bg="#202124",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        tk.Label(cer, text=b["title"][:60], fg="white", bg="#202124",
                 font=("Segoe UI", 10, "bold"), justify="left").pack(anchor="w")
        tk.Label(cer, text=(b["text"] or "")[:180], fg="#e8eaed", bg="#202124", wraplength=320,
                 justify="left", font=("Segoe UI", 9)).pack(anchor="w", pady=(2, 6))
        yanit_var = any(norm(a).startswith(tuple(YANITLA_KELIMELERI)) for a in b["actions"])
        satir = tk.Frame(cer, background="#202124")
        satir.pack(fill="x")
        giris = None
        if yanit_var:
            giris = tk.Entry(satir, relief="flat", font=("Segoe UI", 10))
            giris.pack(side="left", fill="x", expand=True, ipady=3)
            def gonder(_=None):
                m = giris.get().strip()
                if m:
                    self._secili_islem("yanitla", b, m)
                    kapat()
            giris.bind("<Return>", gonder)
            giris.bind("<FocusIn>", lambda e: zamanlayici_durdur())
            tk.Button(satir, text="Gönder", command=gonder, relief="flat", bg="#8ab4f8").pack(side="left", padx=4)
        alt = tk.Frame(cer, background="#202124")
        alt.pack(fill="x", pady=(6, 0))
        tk.Button(alt, text="Aç", relief="flat", command=lambda: (self._secili_islem("ac", b), kapat())).pack(side="left")
        tk.Button(alt, text="Bildirimi sil", relief="flat",
                  command=lambda: (self._secili_islem("kapat", b), kapat())).pack(side="left", padx=4)
        tk.Button(alt, text="✕", relief="flat", command=lambda: kapat()).pack(side="right")
        durum = {"id": None}
        def kapat():
            if durum["id"]:
                k.after_cancel(durum["id"])
            if k in self.toastlar:
                self.toastlar.remove(k)
            k.destroy()
            self._toastlari_diz()
        def zamanlayici_durdur():
            if durum["id"]:
                k.after_cancel(durum["id"])
                durum["id"] = None
        durum["id"] = k.after(12000, kapat)
        self.toastlar.append(k)
        if len(self.toastlar) > 4:
            eski = self.toastlar.pop(0)
            eski.destroy()
        self._toastlari_diz()
        try:
            self.kok.bell()
        except tk.TclError:
            pass
    def _toastlari_diz(self):
        sw, sh = self.kok.winfo_screenwidth(), self.kok.winfo_screenheight()
        y = sh - 60
        for t in reversed(self.toastlar):
            t.update_idletasks()
            w, h = 360, t.winfo_reqheight()
            y -= h + 8
            t.geometry(f"{w}x{h}+{sw - w - 16}+{y}")
    def _arayan(self, numara):
        adaylar = [b for b in self.bildirimler.values() if arama_bildirimi_mi(b)]
        adaylar += [b for b in self.bildirimler.values()
                    if any(norm(a).startswith(("cevapla", "answer")) for a in b["actions"])
                    and not any(m in b["pkg"] for m in MESAJ_UYGULAMALARI)]
        for b in adaylar:
            if b["title"]:
                return b["title"] + (f" ({numara})" if numara and numara not in b["title"] else "")
        return numara or "Bilinmeyen numara"
    def _arama_guncelle(self, durum, numara):
        if durum == self.arama_durumu:
            return
        self.arama_durumu = durum
        arayan = self._arayan(numara) if durum else ""
        if self.balon:
            self.balon.arama_degisti(durum, arayan)
        if durum == 1:
            self.arama_etiket.configure(text=f"📞 Gelen arama: {arayan}", foreground="#2a7")
            if not self.balon:
                self._arama_kutusu_ac(arayan)
        elif durum == 2:
            self.arama_etiket.configure(text="🟢 Görüşmede", foreground="#2a7")
            self._arama_kutusu_kapat()
        else:
            self.arama_etiket.configure(text="Arama yok", foreground="")
            self._arama_kutusu_kapat()
            if self.ses_sureci and self.ses_sureci.poll() is None:
                self._ses_ac_kapa()
    def _arama_kutusu_ac(self, arayan):
        self._arama_kutusu_kapat()
        k = tk.Toplevel(self.kok)
        k.title("Gelen arama")
        k.attributes("-topmost", True)
        k.resizable(False, False)
        k.configure(background="#202124", padx=20, pady=16)
        tk.Label(k, text="Gelen arama", fg="#8ab4f8", bg="#202124", font=("Segoe UI", 10)).pack()
        tk.Label(k, text=arayan, fg="white", bg="#202124", font=("Segoe UI", 16, "bold")).pack(pady=(4, 12))
        s = tk.Frame(k, background="#202124")
        s.pack()
        tk.Button(s, text="📞  Cevapla", bg="#1e8e3e", fg="white", relief="flat", width=12,
                  font=("Segoe UI", 11), command=self._cevapla).pack(side="left", padx=6)
        tk.Button(s, text="🎧  Cevapla + PC'den dinle", bg="#1a73e8", fg="white", relief="flat",
                  font=("Segoe UI", 11), command=lambda: self._cevapla(ses=True)).pack(side="left", padx=6)
        tk.Button(s, text="⛔  Reddet", bg="#d93025", fg="white", relief="flat", width=12,
                  font=("Segoe UI", 11), command=self._reddet).pack(side="left", padx=6)
        k.update_idletasks()
        x = (k.winfo_screenwidth() - k.winfo_reqwidth()) // 2
        k.geometry(f"+{x}+80")
        self.arama_kutusu = k
        for _ in range(3):
            try:
                self.kok.bell()
            except tk.TclError:
                pass
    def _arama_kutusu_kapat(self):
        if self.arama_kutusu:
            try:
                self.arama_kutusu.destroy()
            except tk.TclError:
                pass
            self.arama_kutusu = None
    def _cevapla(self, ses=False):
        if not self._cihaz_gerekli():
            return
        self._arama_kutusu_kapat()
        sonra = (lambda: self._ses_ac_kapa(sadece_ac=True)) if ses else None
        self._arka(self.adb.aramayi_cevapla, sonra)
    def _reddet(self):
        if not self._cihaz_gerekli():
            return
        self._arama_kutusu_kapat()
        self._arka(self.adb.aramayi_kapat)
    def _numara_ara(self):
        if not self._cihaz_gerekli():
            return
        n = simpledialog.askstring("Numara ara", "Aranacak numara:", parent=self.kok)
        if n:
            self._arka(lambda: self.adb.ara(n.strip()))
    def _scrcpy_yolu(self):
        yol = program_bul("scrcpy")
        if not yol:
            self._bilgi("scrcpy kurulu değil. Kurmak için programı kapatıp şunu çalıştırın: "
                        "python telefon_kontrol.py --kurulum")
        return yol
    def _scrcpy_ortami(self):
        ortam = os.environ.copy()
        ortam["ADB"] = self.adb.adb
        return ortam
    def _scrcpy_ac(self):
        if not self._cihaz_gerekli():
            return
        yol = self._scrcpy_yolu()
        if not yol:
            return
        komut = [yol, "-s", self.adb.seri, "--stay-awake", "--window-title", "Telefon",
                 "--max-size", "1600"]
        subprocess.Popen(komut, creationflags=NO_WINDOW, env=self._scrcpy_ortami())
        self._bilgi("Telefon ekranı açılıyor... (Ctrl+V ile PC panosunu telefona yapıştırabilirsiniz)")
    def _ses_ac_kapa(self, sadece_ac=False):
        if self.ses_sureci and self.ses_sureci.poll() is None:
            if sadece_ac:
                return
            self.ses_sureci.terminate()
            self.ses_sureci = None
            self.ses_dugme.configure(text="🎧 Arama sesini PC'den dinle")
            self._bilgi("Arama sesi PC'ye aktarımı durdu.")
            return
        if not self._cihaz_gerekli():
            return
        yol = self._scrcpy_yolu()
        if not yol:
            return
        komut = [yol, "-s", self.adb.seri, "--no-video", "--no-control", "--no-window",
                 "--audio-source=voice-call", "--audio-buffer=80"]
        self.ses_sureci = subprocess.Popen(komut, creationflags=NO_WINDOW, env=self._scrcpy_ortami(),
                                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.ses_dugme.configure(text="⏹ Arama sesini durdur")
        self._bilgi("Arama sesi PC hoparlöründen çalınıyor (scrcpy 3.2+ ve Android 11+ gerekir).")
        self.kok.after(2500, self._ses_kontrol)
    def _ses_kontrol(self):
        p = self.ses_sureci
        if p and p.poll() is not None:
            cikti = p.stdout.read().decode("utf-8", errors="replace")[-400:] if p.stdout else ""
            self.ses_sureci = None
            self.ses_dugme.configure(text="🎧 Arama sesini PC'den dinle")
            messagebox.showerror("Arama sesi", "scrcpy arama sesini yakalayamadı.\n"
                                 "scrcpy sürümünüz 3.2+ olmalı; bazı üreticiler arama sesine "
                                 "izin vermez.\n\n" + cikti)
    def _ekran_goruntusu(self):
        if not self._cihaz_gerekli():
            return
        klasor = os.path.join(os.path.expanduser("~"), "Pictures", "Telefon")
        os.makedirs(klasor, exist_ok=True)
        yol = os.path.join(klasor, f"ekran_{datetime.now():%Y%m%d_%H%M%S}.png")
        def is_():
            self.adb.ekran_goruntusu(yol)
            if sys.platform == "win32":
                os.startfile(yol)
            return True, f"Kaydedildi: {yol}"
        self._arka(is_)
    def _metin_penceresi(self, baslik, aciklama, gonder, numara_sor=False):
        k = tk.Toplevel(self.kok)
        k.title(baslik)
        k.geometry(self.ayar.get("metin_penceresi", "480x280"))
        k.minsize(320, 180)
        k.attributes("-topmost", True)
        cer = ttk.Frame(k, padding=10)
        cer.pack(fill="both", expand=True)
        numara = None
        if numara_sor:
            ttk.Label(cer, text="Telefon numarası:").pack(anchor="w")
            numara = ttk.Entry(cer, font=("Segoe UI", 10))
            numara.pack(fill="x", pady=(0, 8))
        ttk.Label(cer, text=aciklama).pack(anchor="w")
        alan = tk.Text(cer, wrap="word", height=6, font=("Segoe UI", 10), undo=True)
        alan.pack(fill="both", expand=True, pady=4)
        alt = ttk.Frame(cer)
        alt.pack(fill="x")
        ttk.Label(alt, text="Ctrl+Enter: gönder", foreground="#888").pack(side="left")
        def kapat():
            self.ayar["metin_penceresi"] = k.geometry()
            ayar_yaz(self.ayar)
            k.destroy()
        def gonder_(_=None):
            metin = alan.get("1.0", "end-1c").strip()
            n = numara.get().strip() if numara else None
            if metin and (numara is None or n):
                gonder(metin, n)
                kapat()
            return "break"
        ttk.Button(alt, text="Gönder", command=gonder_).pack(side="right")
        ttk.Button(alt, text="İptal", command=kapat).pack(side="right", padx=4)
        alan.bind("<Control-Return>", gonder_)
        k.bind("<Escape>", lambda e: kapat())
        k.protocol("WM_DELETE_WINDOW", kapat)
        (numara or alan).focus_set()
    def _yazi_gonder(self):
        if not self._cihaz_gerekli():
            return
        self._metin_penceresi("Telefona yaz", "Telefonda o an açık olan yazı alanına yazılacak metin:",
                              lambda m, n: self._arka(lambda: (self.adb.yaz(m), (True, "Yazı gönderildi."))[1]))
    def _yeni_sms(self):
        if not self._cihaz_gerekli():
            return
        def gonder(m, n):
            self._bilgi("SMS gönderiliyor...")
            self._arka(lambda: self.adb.sms_gonder(n, m))
        self._metin_penceresi("Yeni SMS", "Mesaj:", gonder, numara_sor=True)
    def _pin_iste(self, is_, sonra, mesaj):
        k = tk.Toplevel(self.kok)
        k.title("Telefon kilitli")
        k.attributes("-topmost", True)
        k.resizable(False, False)
        cer = ttk.Frame(k, padding=14)
        cer.pack()
        ttk.Label(cer, text=f"{mesaj} Bu işlem için kilidi açmam gerekiyor.",
                  font=("Segoe UI", 10, "bold")).pack(anchor="w")
        ttk.Label(cer, text="Telefonun PIN'i / şifresi (desen kilidi desteklenmez):").pack(anchor="w", pady=(8, 2))
        giris = ttk.Entry(cer, show="•", font=("Segoe UI", 12), width=24)
        giris.pack(fill="x")
        hatirla = tk.BooleanVar(value=True)
        if sys.platform == "win32":
            ttk.Checkbutton(cer, text="Hatırla (bu bilgisayarda Windows hesabınıza şifreli saklanır)",
                            variable=hatirla).pack(anchor="w", pady=(6, 0))
        def tamam(_=None):
            pin = giris.get().strip()
            if not pin:
                return
            k.destroy()
            self.adb.pin = pin
            if hatirla.get():
                pin_kaydet(self.ayar, pin)
            self._bilgi("Kilit açılıyor...")
            self._arka(is_, sonra)
        s = ttk.Frame(cer)
        s.pack(fill="x", pady=(10, 0))
        ttk.Button(s, text="Kilidi aç ve devam et", command=tamam).pack(side="right")
        ttk.Button(s, text="İptal", command=lambda: (k.destroy(), self._bilgi(
            "✖ Telefon kilitli olduğu için yapılamadı."))).pack(side="right", padx=4)
        giris.bind("<Return>", tamam)
        k.update_idletasks()
        k.geometry(f"+{(k.winfo_screenwidth() - k.winfo_reqwidth()) // 2}+{k.winfo_screenheight() // 3}")
        giris.focus_force()
    def _pin_unut(self):
        self.adb.pin = None
        pin_kaydet(self.ayar, None)
        self._bilgi("Kayıtlı PIN silindi.")
    def _kapat(self):
        self.calisiyor = False
        self.adb.kapat()
        if self.balon:
            self.balon.kapat()
        if self.ses_sureci and self.ses_sureci.poll() is None:
            self.ses_sureci.terminate()
        self.kok.destroy()
def main():
    terminal_var = sys.stdin is not None and sys.stdin.isatty()
    zorla = "--kurulum" in sys.argv
    if terminal_var:
        try:
            if not hazirla(zorla):
                input("Çıkmak için Enter...")
                return
        except (KeyboardInterrupt, EOFError):
            print("\nİptal edildi.")
            return
    elif not program_bul("adb") or not otomatik_baglan(Adb()):
        if sys.platform == "win32":
            python = sys.executable.replace("pythonw.exe", "python.exe")
            subprocess.Popen([python, os.path.abspath(__file__)],
                             creationflags=subprocess.CREATE_NEW_CONSOLE)
            return
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    kok = tk.Tk()
    Uygulama(kok)
    kok.mainloop()
if __name__ == "__main__":
    main()
