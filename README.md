# Ders Notları MCP

Ders notlarını, ödev dosyalarını ve teslim tarihlerini Claude’a tek tek yapıştırmadan arayın. Ders Notları MCP, Python 3.10+ ile çalışan, yalnızca standart kütüphaneyi kullanan küçük bir stdio sunucusudur. Sunucu bilgisayarınızda çalışır ve seçtiğiniz klasörü salt okunur olarak açar. Sunucu ve kurulum sayfası için hesap, API anahtarı veya ücret gerekmez.

[Tarayıcıda kullan · Kurulum yapılandırması oluşturucu](https://oguzhankaygin.github.io/ders-notlari-mcp/)

Üç kullanım yolu vardır.

1. **Yerel kural modu.** Arama, başlık çıkarma, teslim ayrıştırma, çalışma planı ve tekrar sorusu üretimi Python’da yürütülür. İnternet ve LLM gerekmeden terminalden JSON-RPC isteği gönderilebilir.
2. **Claude Desktop.** Yerel sunucuyu masaüstü uygulamasına ekleyin ve sohbet içinde ders notlarınızı sorgulayın.
3. **Claude Code.** Yerel sunucuyu CLI’a ekleyin ve aynı araçları proje oturumunda kullanın.

## Hızlı başlangıç

Depoyu indirin ve terminali depo kökünde açın. İsterseniz önce iki kurgusal ders içeren örnek klasörü oluşturun. Komut var olan örnek ders klasörlerinin üzerine yazmaz.

```sh
python3 -m ders_notlari ornek-olustur "/mutlak/yol/Ders Örneği"
python3 -m ders_notlari --kok "/mutlak/yol/Ders Örneği"
```

Windows’ta Python kurulumunuza göre `python3` yerine `python` kullanın. İkinci komut stdin’de JSON-RPC mesajı bekler. Terminalden çıkmak için stdin’i kapatın veya Ctrl+C tuşlayın.

Notlarınızı aşağıdaki gibi düzenleyebilirsiniz. Üst düzey klasörler ders olarak görünür. Kökün doğrudan içindeki notlar genel arama ve kaynaklarda da görünür.

```text
Ders Notlarım/
├── Veri Yapıları/
│   ├── notlar.md
│   └── teslimler.md
└── İşletim Sistemleri/
    ├── surecler.txt
    └── teslimler.md
```

Her `teslimler.md` dosyasına bir teslimi bir madde olarak yazın.

```markdown
- 2026-12-05 | Ödev 3 | Yığın uygulamasını teslim et
- 5 Aralık 2026 | Proje | Kısa raporu yükle
```

`.ics` dosyalarında `VEVENT` blokları okunur. Tek bir olay için varsa `DUE`, yoksa `DTSTART` kullanılır. Tarih tek başına verilebilir. Saatli değerler Türkiye tarihine çevrilir ve saat dilimsiz değerler Türkiye saati sayılır.

## Claude Desktop kurulumu

Claude Desktop’ta **Ayarlar → Geliştirici → Yapılandırmayı Düzenle** seçeneğini açın. Kuruluma göre dosya yolu değişebileceği için uygulamanın açtığı dosyayı kullanın. Varsayılan yollar aşağıdadır. [Yerel MCP sunucularını bağlama kılavuzu](https://modelcontextprotocol.io/docs/develop/connect-local-servers)

| Sistem | `claude_desktop_config.json` |
| --- | --- |
| macOS | `~/Library/Application Support/Claude/claude_desktop_config.json` |
| Windows | `%APPDATA%\Claude\claude_desktop_config.json` |
| Linux | `~/.config/Claude/claude_desktop_config.json` |

Aşağıdaki örnekte iki mutlak yolu kendi yollarınızla değiştirin. `PYTHONPATH` içinde `ders_notlari/` klasörünü barındıran **depo kökünü** gösterir. Python masaüstü uygulamasının PATH’inde bulunmuyorsa `command` için Python çalıştırılabilir dosyasının mutlak yolunu yazın.

```json
{
  "mcpServers": {
    "ders-notlari": {
      "command": "python3",
      "args": ["-m", "ders_notlari", "--kok", "/home/ogrenci/Ders Notlarım"],
      "env": {"PYTHONPATH": "/home/ogrenci/ders-notlari-mcp"}
    }
  }
}
```

Windows’ta `command` genellikle `python` olur. JSON’da tek ters bölü `\\` olarak yazılır. Örneğin `C:\Users\ogrenci\Ders Notlarım` yolu JSON’da `"C:\\Users\\ogrenci\\Ders Notlarım"` olur. Yapılandırma oluşturucu bunu otomatik yapar.

Mevcut bir `mcpServers` nesneniz varsa yalnızca `ders-notlari` girdisini onun içine ekleyin. Dosyayı kaydedin, Claude Desktop’ı tamamen kapatıp yeniden açın ve araç listesinde sunucuyu kontrol edin.

## Claude Code kurulumu

Claude Code’un çalışacağı dizin depo kökü ise şu komutu kullanabilirsiniz.

```sh
claude mcp add ders-notlari -- python3 -m ders_notlari --kok /mutlak/yol
```

Başka bir proje dizininden çalıştırmak için depo kökünü sunucunun `PYTHONPATH` değişkenine ekleyin. Boşluklu yolları tırnak içinde tutun. Windows’ta oluşturucunun PowerShell çıktısını kullanabilirsiniz. Claude Code’da `/mcp` veya terminalde `claude mcp list` ile bağlantıyı kontrol edin. [Claude Code MCP kurulumu](https://code.claude.com/docs/en/mcp)

```sh
claude mcp add --env 'PYTHONPATH=/mutlak/yol/ders-notlari-mcp' --transport stdio ders-notlari -- python3 -m ders_notlari --kok '/mutlak/yol/Ders Notlarım'
```

## Örnek sohbet soruları

- “Önümüzdeki iki haftanın teslimlerini tarihe göre sırala. Tarihini okuyamadıklarını en altta göster.”
- “Veri Yapıları notlarımda yığın konusunu bulup kaynak dosya ve satır numaralarıyla açıkla.”
- “Bu haftaki teslimlerime göre 6 saatlik çalışma planı oluştur.”
- “`Veri Yapıları/notlar.md` dosyasının başlık ağacını çıkar.”
- “Veri Yapıları notlarımdan 10 tekrar sorusu çıkar ve bana tek tek sor.”

## Çevrimdışı tekrar soruları

Depo kökünde aşağıdaki komutu çalıştırın. `--ders` verilmezse kökteki erişilebilir Markdown ve metin notları taranır. Varsayılan 30 sorudur ve `--en-fazla` ile 1–200 arası bir sayı seçilebilir.

```sh
python3 -m ders_notlari sorular --kok "/mutlak/yol/Ders Notlarım" --ders "Veri Yapıları" --en-fazla 10
```

Dosya ve satır numaralarını görmek için `--bicim json` ekleyin. MCP’de `tekrar_sorulari` aracı aynı soruları ve aktarım için `markdown` alanını verir. `yol` ile köke göre bir not veya alt klasör seçebilirsiniz. `karistir: true` ile sıralama karıştırılır. Aynı notlar ve aynı `tohum` aynı sırayı üretir. Tohum verilmezse 0 kullanılır. Claude’da `tekrar_quizi` istemine ders adı vererek soruları tek tek yanıtlayabilir ve kaynaklı geri bildirim alabilirsiniz.

### Tekrar Kartları’na aktar

1. Terminaldeki varsayılan Markdown çıktısını veya MCP sonucundaki `markdown` alanını kopyalayın.
2. Metni [Tekrar Kartları](https://oguzhankaygin.github.io/tekrar-kartlari/) sayfasındaki not alanına yapıştırın.
3. Her `S:` soru satırı ve hemen altındaki `C:` cevap satırı bir kart olarak işlenir. Çok satırlı cevaplar noktalı virgülle birleştirilir.

## MCP nasıl çalışır?

İstemci Python’u bir alt süreç olarak başlatır. İstekler stdin’e, yanıtlar stdout’a UTF-8 JSON-RPC 2.0 olarak gider. Her mesaj tek satırdır. `id` alanı istemcinin yanıtı doğru istekle eşleştirmesini sağlar. Aşağıdaki istek ve yanıtlar gerçek stdio testindeki `Ders/not.md` örneğinden gelir. [MCP yaşam döngüsü](https://modelcontextprotocol.io/specification/2025-06-18/basic/lifecycle)

**1. Sürüm ve yetenekleri öğrenin.** İstemci `initialize` gönderir. Sunucunun yanıtından sonra istemci `notifications/initialized` bildirimini yollar. Bildirimin `id` alanı yoktur ve sunucu cevap vermez.

```jsonl
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"test","version":"1"}}}
{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-06-18","capabilities":{"tools":{},"resources":{},"prompts":{}},"serverInfo":{"name":"ders-notlari","version":"0.1.0"}}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
```

**2. Araçları keşfedin.** İstemci `tools/list` çağırır.

```json
{"jsonrpc":"2.0","id":2,"method":"tools/list"}
```

Yanıtın `result.tools` dizisindeki `not_oku` kaydı, `yol` alanını zorunlu tutar ve satır aralığı alanlarını tanımlar.

```json
{"name":"not_oku","description":"Bir metin notunu veya belirtilen satır aralığını okur.","inputSchema":{"type":"object","properties":{"yol":{"type":"string","minLength":1,"maxLength":4096},"baslangic_satiri":{"type":"integer","minimum":1,"maximum":524289,"default":1},"satir_sayisi":{"type":"integer","minimum":1,"maximum":524289}},"required":["yol"],"additionalProperties":false}}
```

**3. Bir aracı çağırın.** İstemci adı ve argümanları `tools/call` ile gönderir. Sunucu argümanları doğrular, köke göre dosyayı bulur ve hem okunabilir metni hem yapılandırılmış sonucu döndürür.

```jsonl
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"not_oku","arguments":{"yol":"Ders/not.md","satir_sayisi":1}}}
{"jsonrpc":"2.0","id":3,"result":{"content":[{"type":"text","text":"Ders/not.md · 2 satır\n# Yığın\n"}],"structuredContent":{"yol":"Ders/not.md","baslangic_satiri":1,"bitis_satiri":1,"toplam_satir":2,"icerik":"# Yığın\n","utf8_hata_toleransi":false}}}
```

`resources/list` erişilebilir notları `ders://` URI’leriyle sunar. `resources/read` bu URI’lerden birini okur. `prompts/list` ve `prompts/get`, kaynak dosya ve satır numarası isteyen `sinav_hazirligi`, `konu_ozeti` ve `tekrar_quizi` istemlerini açar.

## Güvenlik ve gizlilik

- Sunucu yalnızca `--kok` ile belirlenen dizindeki dosyaları okur. Göreli yollarda `/` kullanın. Mutlak yollar, `..` parçaları ve çözümlendiğinde kök dışına çıkan sembolik bağlar engellenir. Kök içi bağlarda hem görünen yol hem hedef, erişim kurallarını karşılamalıdır.
- Noktayla başlayan bileşenler (`.env` dahil), `id_rsa*`, `*.key` ve `*.pem` engellenir. Okunabilen uzantılar `.md .txt .tex .py .java .c .cpp .js .ts .csv .json .ics` ile sınırlıdır. Uygulama not dosyalarına yazmaz. Örnek oluşturma ayrı bir komuttur.
- Kurulum sayfası, girilen yolları ağ üzerinden göndermez ve tarayıcı depolamasına kaydetmez. Service worker yalnızca site dosyalarını önbelleğe alır.
- MCP süreci ağ isteği göndermez. Claude’a bağlandığınızda istemcinin araç sonuçlarını Claude’a iletebileceğini göz önünde bulundurun. İzin verilen bir not dosyasının içinde de özel bilgi olabilir. Paylaşmak istediğiniz klasörü seçin.

## Sınırlamalar

- Dosya boyutu en çok 512 KB, bir JSON-RPC yanıtı en çok 60.000 karakter ve kaynak listesi en çok 200 dosyadır. Kısaltmalar belirtilir. Uzun notları satır aralığıyla okumak daha fazla içeriği erişilebilir kılar. Geçersiz UTF-8 baytları değiştirme karakteriyle gösterilir ve araç bunu bildirir.
- Arama, sorgudaki bütün terimlerin aynı satırda alt dize olarak bulunmasını ister. Markdown başlık eşleşmeleri önce gelir. `aksan_duyarsiz: true` ile ünlü ve ünsüzlerin birleşen aksan işaretleri kaldırılır. Türkçedeki `ı` ve `i` ayrı kalır. Tarama alt klasörlerdeki sembolik dizin bağlarına girmez.
- İçindekiler çıkarma temel ATX (`#`) ve Setext başlıklarını destekler. Takvimde tarih aralığı ya da tekrar kuralları (`RRULE`) genişletilmez.
- Plan bugünden sonraki yedi günlük pencereye göre yakın teslimlere öncelik verir, aynı gün için proje/final gibi ağır işleri önce alır. Mümkünse iş bloklarını teslimden önceki güne kadar yerleştirir. Bugün teslim edilecek işler için bugünü kullanır. Süreler tahminidir ve kalan bütçenin tamamı kullanılmayabilir.
- Soru üreticisi dilin anlamını çözümlemez. Başlık ve ilk paragraf veya maddesi, 3–8 maddelik listeler, kısa terim–açıklama biçimleri, işaretli veya ardışık soru-cevap satırları ve `{{boşluk}}` kalıplarını arar. Virgülsüz tanım cümlelerinde terim ilk sözcüktür. Kod blokları ve dosya başındaki YAML ön bilgisi atlanır. Aynı sorunun ilk kaynağı tutulur. Cevaplar 400 karakterle sınırlıdır.
- Sunucu MCP 2025-06-18 stdio akışını uygular. Kaynakların ve istemlerin sohbet arayüzündeki sunumu istemciye bağlıdır.

## Yerel geliştirme ve test

```sh
python3 -m http.server -d docs
python3 -m unittest discover -s tests
npm test
for dosya in docs/*.js docs/lib/*.js; do node --check "$dosya" || exit; done
```

Tarayıcıda `http://localhost:8000` adresini açın. Python testleri gerçek bir stdio alt süreci başlatır ve dosya sınırlarını doğrular. Node 22 testleri yapılandırma üreticisini, service worker’ı ve manifesti doğrular.

## Gerekli bilgiler

Yok.
