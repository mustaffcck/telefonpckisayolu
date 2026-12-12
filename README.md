# Telefon Kontrol Merkezi

Android telefonunuzu bilgisayardan yönetin: bildirimleri görün, mesajları yanıtlayın, aramaları cevaplayın, telefon ekranını PC'den kontrol edin. Sürekli telefona bakmanıza gerek kalmaz.

## Özellikler

- **Kayan baloncuk:** Masaüstünde her pencerenin üstünde duran, sürüklenebilen bir baloncuk. Yeni bildirim sayısını gösterir, tıklayınca bildirim paneli açılır.
- **Bildirimler:** Telefondaki tüm bildirimler PC'de listelenir. Telefon ekranından da silinebilir.
- **Mesaj yanıtlama:** WhatsApp, Telegram, SMS, Instagram vb. mesajlara panelden yazıp yanıt verilir. Telefon kilitliyse kilit PIN ile açılır, iş bitince telefon tekrar kilitlenir.
- **Aramalar:** Gelen arama baloncukta görünür. PC'den cevaplanır, reddedilir ya da kapatılır. Arama sesi PC hoparlöründen dinlenebilir.
- **Ekran kontrolü:** Telefon ekranı PC'de açılır, fare ve klavyeyle kontrol edilir ([scrcpy](https://github.com/Genymobile/scrcpy) ile).
- **Diğer:** SMS gönderme, numara arama, ekran görüntüsü, ses / ana ekran / geri tuşları, pil durumu.

## Gereksinimler

- Windows 10 / 11
- Android 11 veya üstü bir telefon (USB ile bağlanacaksa daha eski sürümler de olur)
- Python 3.9+ (yoksa `baslat.bat` kurmayı önerir)

ADB ve scrcpy ilk açılışta, onayınızla otomatik kurulur.

## Kurulum ve çalıştırma

1. Depoyu indirin:
   ```
   git clone https://github.com/KULLANICI_ADI/telefon-kontrol-merkezi.git
   ```
2. **`baslat.bat`** dosyasına çift tıklayın.
3. İlk açılışta terminal:
   - Eksik dosyaları (adb, scrcpy) kontrol eder ve kurulmasını sorar.
   - Telefon bağlı değilse kısa sorularla USB veya Wi-Fi ile bağlatır.
4. Her şey hazır olunca program açılır. Sonraki açılışlarda soru sorulmaz.

Kurulum sorularını baştan tekrarlamak için:

```
baslat.bat --kurulum
```

### Telefonda yapılması gerekenler

1. **Ayarlar > Telefon hakkında > Yapı numarası**'na 7 kez dokunun (Geliştirici seçenekleri açılır).
2. **Geliştirici seçenekleri**'nde:
   - USB ile: **USB hata ayıklama**'yı açın.
   - Wi-Fi ile: **Kablosuz hata ayıklama**'yı açın.
3. Xiaomi / Tecno / Infinix / Oppo telefonlarda **USB hata ayıklama (Güvenlik ayarları)**'nı da açın. Yoksa PC'den dokunma ve yazma çalışmaz.
4. (İsteğe bağlı) Türkçe karakterli yanıt için program ADBKeyboard'u telefona kurmayı önerir.

## Gizlilik

- Tüm iletişim bilgisayar ile telefon arasında yerel olarak (USB veya ev ağı) yapılır. Hiçbir veri internete gönderilmez.
- Telefon PIN'i yalnızca "Hatırla" seçilirse saklanır. PIN, Windows hesabınıza bağlı olarak (DPAPI) şifrelenir ve `telefon_kontrol_ayar.json` dosyasında tutulur.
- Bu dosya `.gitignore` ile depoya **yüklenmez**. Kayıtlı PIN'i programdaki "🔒 Kayıtlı PIN'i sil" düğmesiyle silebilirsiniz.

## Sınırlamalar

- **iPhone desteklenmez.** Apple, telefonu bilgisayardan bu şekilde yönetmeye izin vermiyor.
- **Arama sesi:** PC'den dinlemek için scrcpy 3.2+ gerekir. Bazı üreticiler buna izin vermez.
- **PC mikrofonu:** Konuşma için PC mikrofonu kullanılamaz, telefonun kendi mikrofonu kullanılır.
- **Desen kilidi** ile kilitli telefonların kilidi açılamaz (PIN / şifre desteklenir).

## Dosyalar

| Dosya | Açıklama |
|---|---|
| `telefon_kontrol.py` | Programın kendisi |
| `baslat.bat` | Çift tıklayarak başlatma |
| `telefon_kontrol_ayar.json` | Kişisel ayarlar (otomatik oluşur, depoya yüklenmez) |
| `telefon_kontrol_log.txt` | İşlem günlüğü (otomatik oluşur, depoya yüklenmez) |
