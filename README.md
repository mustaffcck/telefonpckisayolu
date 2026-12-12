# Telefon Kontrol Merkezi

Android telefonunuzu (ve iPhone bildirimlerinizi) bilgisayardan yönetin: bildirimleri görün, mesajları yanıtlayın, aramaları cevaplayın, telefon ekranını PC'den kontrol edin. Sürekli telefona bakmanıza gerek kalmaz.

## Özellikler

- **Kayan baloncuk:** Masaüstünde her pencerenin üstünde duran, sürüklenebilen bir baloncuk. Yeni bildirim sayısını gösterir, tıklayınca bildirim paneli açılır.
- **Bildirimler:** Telefondaki tüm bildirimler PC'de listelenir. Telefon ekranından da silinebilir.
- **Mesaj yanıtlama:** WhatsApp, Telegram, SMS, Instagram vb. mesajlara panelden yazıp yanıt verilir. Telefon kilitliyse kilit PIN ile açılır, iş bitince telefon tekrar kilitlenir.
- **Aramalar:** Gelen arama baloncukta, rehberde kayıtlı adıyla görünür. **PC'den cevapla** ile görüşme bilgisayarın mikrofonu ve hoparlörüyle yapılır (telefon PC'ye Bluetooth ile eşleştirilmiş olmalı). Reddetme ve kapatma da PC'den yapılır.
- **Ekran kontrolü:** Telefon ekranı PC'de açılır, fare ve klavyeyle kontrol edilir ([scrcpy](https://github.com/Genymobile/scrcpy) ile).
- **iPhone:** iPhone bildirimleri Microsoft **Telefon Bağlantısı** (Phone Link) üzerinden baloncukta görünür. Yanıtlar ve aramalar Telefon Bağlantısı'nda yapılır (aramalar orada PC mikrofonu ve hoparlörüyle olur).
- **Renkli kurulum ekranı:** Kurulan her paket indirme ilerlemesi, kurulduğu klasör ve dosyalarıyla birlikte gösterilir.
- **Diğer:** SMS gönderme, numara arama, ekran görüntüsü, ses / ana ekran / geri tuşları, pil durumu.

## Gereksinimler

- Windows 10 / 11
- Android 11 veya üstü bir telefon (USB ile bağlanacaksa daha eski sürümler de olur) ve/veya bir iPhone
- Python 3.9+ (yoksa `baslat.bat` kurmayı önerir)

İlk açılışta telefon türü (Android / iPhone / ikisi) sorulur; gereken her şey (ADB, scrcpy, ses paketi, Telefon Bağlantısı, Windows bildirim paketi) onayınızla otomatik kurulur. Elle kurmak için: `pip install -r requirements.txt`

## Kurulum ve çalıştırma

1. Depoyu indirin:
   ```
   git clone https://github.com/mustaffcck/telefonpckisayolu.git
   cd telefonpckisayolu\pctelefonkisayolu
   ```
   Ya da GitHub'da **Code > Download ZIP** ile indirip `pctelefonkisayolu` klasörünü açın.
2. **`baslat.bat`** dosyasına çift tıklayın.
3. İlk açılışta terminal:
   - Eksik dosyaları (adb, scrcpy) kontrol eder ve kurulmasını sorar.
   - Telefon bağlı değilse kısa sorularla USB veya Wi-Fi ile bağlatır.
4. Her şey hazır olunca program açılır. Sonraki açılışlarda soru sorulmaz.

Kurulum sorularını baştan tekrarlamak için:

```
baslat.bat --kurulum
```

### iPhone için

1. Kurulumda telefon türü olarak **iPhone** (veya **İkisi de**) seçin.
2. Açılan Telefon Bağlantısı'nda iPhone'u seçip QR kodu iPhone kamerasıyla okutun, Bluetooth eşleştirmesini onaylayın.
3. iPhone > Ayarlar > Bluetooth > bilgisayarınız (i) > **Bildirimleri Göster** ve **Kişileri Eşzamanla**'yı açın.
4. Windows'un bildirimlere erişim izni istenirse açın (kurulum ayarı kendisi açar).

### Android telefonda yapılması gerekenler

1. **Ayarlar > Telefon hakkında > Yapı numarası**'na 7 kez dokunun (Geliştirici seçenekleri açılır).
2. **Geliştirici seçenekleri**'nde:
   - USB ile: **USB hata ayıklama**'yı açın.
   - Wi-Fi ile: **Kablosuz hata ayıklama**'yı açın.
3. Xiaomi / Tecno / Infinix / Oppo telefonlarda **USB hata ayıklama (Güvenlik ayarları)**'nı da açın. Yoksa PC'den dokunma ve yazma çalışmaz.
4. (İsteğe bağlı) Türkçe karakterli yanıt için program ADBKeyboard'u telefona kurmayı önerir.
5. (İsteğe bağlı) Aramaları PC mikrofonu ve hoparlörüyle yapmak için telefonu bilgisayara **Bluetooth** ile bir kez eşleştirin. Kurulum bunu sorar ve Windows Bluetooth ayarlarını açar.

## Gizlilik

- Tüm iletişim bilgisayar ile telefon arasında yerel olarak (USB veya ev ağı) yapılır. Hiçbir veri internete gönderilmez.
- Telefon PIN'i yalnızca "Hatırla" seçilirse saklanır. PIN, Windows hesabınıza bağlı olarak (DPAPI) şifrelenir ve `telefon_kontrol_ayar.json` dosyasında tutulur.
- Bu dosya `.gitignore` ile depoya **yüklenmez**. Kayıtlı PIN'i programdaki "🔒 Kayıtlı PIN'i sil" düğmesiyle silebilirsiniz.

## Sınırlamalar

- **iPhone kısıtlı desteklenir.** Apple, telefonu bilgisayardan yönetmeye izin vermediği için iPhone bildirimleri yalnızca görüntülenir. Yanıtlar Telefon Bağlantısı'nda yapılır (program yanıtınızı panoya kopyalayıp Telefon Bağlantısı'nı açar). Silme yalnızca PC'deki kopyayı siler; ekran kontrolü yoktur.
- **PC'den görüşme:** PC mikrofonu ve hoparlörü için telefonun Bluetooth ile eşleştirilmiş olması gerekir. Bluetooth yoksa yalnızca dinleme yapılır (scrcpy 3.2+). Yankıyı önlemek için kulaklık önerilir.
- Telefon Bluetooth ile PC'ye bağlıyken Android, aramaları telefondan cevaplasanız da sesi PC'ye yönlendirebilir. Telefonun arama ekranından ses çıkışını değiştirebilirsiniz.
- **Desen kilidi** ile kilitli telefonların kilidi açılamaz (PIN / şifre desteklenir).

## Dosyalar

| Dosya | Açıklama |
|---|---|
| `telefon_kontrol.py` | Programın kendisi |
| `baslat.bat` | Çift tıklayarak başlatma |
| `requirements.txt` | Python paketleri (PC'den görüşme için) |
| `telefon_kontrol_ayar.json` | Kişisel ayarlar (otomatik oluşur, depoya yüklenmez) |
| `telefon_kontrol_log.txt` | İşlem günlüğü (otomatik oluşur, depoya yüklenmez) |
