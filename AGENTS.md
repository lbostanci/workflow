# AGENTS.md — Bu repoda çalışan agent'lar için giriş noktası

Bu dosya, insan ya da yapay, bu repoda görev alan herkesin **ilk** okuduğu dosyadır. Burada yazmayan bir şeyi uydurma; dokümanlarda yoksa §5'teki soru protokolünü uygula.

## 1. Okuma sırası (her oturumun başında)
1. `README.md` §1 Durum, §2 Karar günlüğü, §8 Yapım planı (hangi dalgadayız, ilerleme sütunu).
2. `PROJECT-STRUCTURE.md` tamamı (kurallar, teknoloji yığını, görev durumu takibi).
3. `PATTERNS.md` — desen kataloğu; yazacağın her yapının (record, store, worker, exception, kural, test, log) kopyalanacak örneği orada.
4. `concepts/README.md` — durum işaretli görev dizini.
5. Alacağın görevin kavram dosyası (`concepts/<kavram>.md`) — **tamamı**, yalnız Görevler bölümü değil; Tanım/Alanlar bölümleri görevin "neden"ini verir.
6. Görevin **Girdi**'sinde geçen görevlerin kavram dosyaları — ürettikleri tipleri oradan öğren, koddan tahmin etme.

## 2. Görev seçme ve sahiplenme
- Yalnız **aktif dalgadan** veya önceki dalgaların bitmemiş görevlerinden seç. Sonraki dalgaya geçme.
- Seçtiğin görevin Girdi'sindeki tüm görevler `[x]` olmalı. Değilse başka görev seç.
- `GAP-ANALYSIS.md`'de "Son karar noktası" sütunu seçtiğin görevi gösteren bir satır `Açık` ya da `Tartışılıyor` ise görevi **alma**; önce o maddeyi karara bağlat (README §5 protokolü). Özellikle P-00, K-09, K-16, R-01, R-14, P-11 bu kapıya tabidir.
- **Claim**: ilk işin, kavram dosyasındaki başlığı `[~] @<adın> <tarih>` yapıp commit'lemek. Bu commit sahiplik kilididir; `[~]` olan görevi başkası almaz.
- Bir agent aynı anda tek görev alır. Kritik yoldaki görevler (README §8 "Kritik yol") öncelikli.

## 3. Çalışma
- Görevin **Çıktı**'sındaki dosya adlarını ve yolları aynen kullan. **Adımlar**'daki tip adları, imzalar, enum değerleri bağlayıcıdır; farklı bir ad daha iyi görünse bile değiştirme — değiştirmek gerekiyorsa §5.
- `PROJECT-STRUCTURE.md` kuralları her satırda geçerli: `sealed record`, `TimeProvider`, `ct` son parametre, keyed DI, snake_case DB, `TreatWarningsAsErrors`.
- **Deseni kopyala, uydurma:** yeni bir store, worker, exception, validator kuralı, test sınıfı ya da log yazarken `PATTERNS.md`'deki örneğin yapısını birebir al. Desen yetersizse önce `PATTERNS.md`'i düzelt (aynı PR), sonra kodu yaz. Hangi model ya da kişi yazarsa yazsın kod aynı görünmeli (karar #33).
- Dil: kod, tanımlayıcı, XML doc, log ve exception mesajı İngilizce; `//` yorum Türkçe ve yalnız "neden"i anlatır; "ne yaptığını" anlatan yorum yazma.
- Commit'ten önce `dotnet format` çalıştır; CI `--verify-no-changes` ile reddeder. Mimari testleri (`tests/WorkflowEngine.Architecture.Tests`) kırmızıysa kuralı değil kodu düzelt; kural yanlışsa §5.
- Test: **Kabul testi** satırındaki her madde bir test metodu olur; adı `<Görev>_<ne>` (örn. `K11_AlwaysWinsOverExpression`). Kabul testinde yazmayan ama bariz olan kenar durumları da ekle.
- Başka görevin dosyasına dokunma. İhtiyacın olan tip henüz yoksa görevin Girdi'si eksik demektir → §5.
- Dalga 1'de `WorkDuration` (K-00) henüz yoksa geçici `string` kullanabilirsin; K-00 bitince değiştirilmesi için `// TODO(K-00)` bırak.

## 4. Bitirme (aynı PR içinde, hepsi zorunlu)
1. Kabul testleri + tüm test projeleri yeşil; `dotnet build -warnaserror` temiz.
2. Kavram dosyasında başlık `[x] <tarih> #<PR>`; Çıktı/Adımlar gerçekte yaptığınla uyuşmuyorsa metni düzelt (doküman kodu yansıtır).
3. `scripts/task-status.sh` çalıştır → `concepts/README.md` ve `README.md §8` ilerleme sayıları güncellenir. Script yoksa (Dalga 0 bitmemişse) elle güncelle.
4. Tasarım kararı değiştiyse `README.md §2`'ye yeni satır (#numarası, karar, tarih).
5. Dalga tamamlandıysa `README.md §1 Durum` satırını güncelle.
6. PR açıklaması: görev kimliği, Kabul testlerinin listesi, varsa sapmalar.

## 5. Soru / blokaj / çelişki protokolü
- Dokümanlar arası çelişki, eksik tanım veya Adımlar'ın uygulanamaz olması durumunda: tahmin yürütüp devam **etme**.
- Görev başlığını `[!] <sebep>` yap; `README.md §5 Açık sorular`a madde ekle: `- [Görev] soru — önerilen cevap — tarih`.
- Küçük ve geri alınabilir bir boşluksa (örneğin bir default değer), önerdiğin cevabı uygula, §5'e "uygulandı, onay bekliyor" diye yaz ve görevi `[~]` olarak sürdür.
- Geri alınması pahalı bir karar ise (tablo şeması, public API imzası, bağımlılık ekleme) `[!]`'de bekle.

## 6. Yapma
- Yeni NuGet bağımlılığı ekleme (Teknoloji yığını tablosunda yoksa → §5).
- Public API'de dokümanda olmayan metot/alan ekleme.
- Dalga sırasını atlama; "nasılsa lazım olacak" diye ileri görev yapma.
- Doküman güncellemesini "sonra yaparım" diye ayrı PR'a bırakma.
- `DateTimeOffset.UtcNow`, `Task.Result`, `async void`, `catch {}`.

## 7. Dosya haritası
| Dosya | Ne için |
|---|---|
| `AGENTS.md` | bu dosya; tüm ajan araçlarının tek kural kaynağı (`CLAUDE.md` yalnız `@AGENTS.md` import satırı taşır) |
| `.claude/settings.json` | Claude Code için önceden verilmiş komut izinleri (dotnet, git); force-push ve reset --hard yasak |
| `README.md` | durum, kararlar, MVP kapsamı, §8 yapım planı, §5 açık sorular |
| `PROJECT-STRUCTURE.md` | solution ağacı, kurallar, teknoloji yığını, durum takibi |
| `PATTERNS.md` | desen kataloğu: her tekrar eden yapının kopyalanacak tam örneği; K-00 (altın görev) sonrası gerçek koddan güncellenir |
| `GEMINI.md`, `.github/copilot-instructions.md`, `.cursor/rules/agents.mdc`, `.windsurfrules` | diğer ajan araçları için tek satırlık yönlendirme; kural içermez, hepsi `AGENTS.md`'ye gönderir |
| `.github/pull_request_template.md` | PR kontrol listesi (kabul testleri, format, mimari testleri, desen uyumu) |
| `.editorconfig`, `Directory.Build.props`, `tests/WorkflowEngine.Architecture.Tests` | stil ve mimari kilitleri (W0-04); kural buradan zorlanır |
| `DEVELOPMENT-SPECS.md` | kararların spec paketlerine bölünmüş hâli, görev başına adam-gün, ekip/takvim tahmini; görev tanımı için kaynak değil |
| `SCOPE-CANVAS.md` | kapsam tuvali ve epic bazlı efor özeti; yönetim için, görev tanımı için kaynak değil |
| `GAP-ANALYSIS.md` | tasarımda görülen eksikler; her satırın "son karar noktası" görevi var, o görev claim edilmeden satır kapanmalı (§2 kapı kuralı) |
| `concepts/README.md` | görev dizini (durumlu) |
| `concepts/*.md` | kavram + görevler |
| `samples/InvoiceApproval/scheme.json` | kabul testlerinin ortak örnek şeması |
| `schemas/scheme.schema.json` | şema JSON biçiminin bağlayıcı tanımı (karar #35); model değişince aynı PR'da güncellenir |
| `scripts/validate-scheme.py` | örnek şemayı JSON Schema'ya karşı doğrular (CI adımı) |
| `scripts/task-status.sh` | durum özetini üretir (Dalga 0'da yazılır) |
| `team-overview.html` | ekip özeti; geliştirme için kaynak değil |
