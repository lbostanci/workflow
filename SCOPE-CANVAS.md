# SCOPE-CANVAS.md — Proje kapsam tuvali, epic'ler ve efor

> Tarih: 2026-12-28. Tek sayfada: ne yapıyoruz, kimin için, neyi kapsıyor, neyi kapsamıyor, ne kadar sürer. Sayılar `DEVELOPMENT-SPECS.md`'den (görev başına AG) ve `GAP-ANALYSIS.md`'den gelir; burada epic'lere toplanır. AG = adam-gün. Bu dosya karar kaynağı değildir; karar `README.md §2`, görev tanımı `concepts/*.md`'dedir.

## 1. Tuval

| Alan | İçerik |
|---|---|
| **Problem** | .NET uygulamalarında iş akışları (onay, inceleme, çok adımlı işlem) ya uygulama koduna gömülüyor ya da ayrı bir BPM sunucusu kuruluyor. İlki değiştirilemez, ikincisi ağır; ikisi de çok sunuculu çalışmayı, versiyon geçişini ve ortamlar arası taşımayı kendi başına çözmüyor. |
| **Çözüm** | Gömülü, veritabanı destekli, koordinatörsüz .NET iş akışı motoru: süreç JSON şemayla tanımlanır, aynı DB'ye bağlı her uygulama örneği eşit çalışır, versiyonlar yan yana yaşar, değişiklikler paket hâlinde test → entegrasyon → prod taşınır. |
| **Hedef kullanıcılar** | (1) Motoru uygulamasına gömen .NET ekibi (host geliştiricisi); (2) süreç şemasını yazan analist / süreç sahibi (sıfır kodla `HttpCall`, koşul, SLA); (3) işletmen (operasyon): süreçleri izler, takılanı kurtarır, geçişi aktifleştirir. |
| **Değer önerisi** | Ayrı servis yok; iki veritabanı tek davranış; değişiklik yönetimi (paket, geçiş takvimi, ortam rolleri) motorun içinde; stil ve mimari kuralları makine tarafından zorlanır, farklı kişiler ve modeller aynı dokuda kod üretir. |
| **Kapsam içi (MVP)** | Şema modeli ve doğrulama · geçiş motoru · komut / timer / outbox · koşul ve ifade motorları · yerleşik action'lar · iş takvimi ve SLA · olaylar, metrikler, sorgu API'si · namespace yetkisi · SemVer çoklu aktif versiyon ve etki kontrolü · değişiklik paketi, geçiş takvimi, zip taşıma, ortam rolleri · tenant alanı · PostgreSQL + SQL Server · senaryo, 2-node ve yük testleri · örnek host |
| **Kapsam dışı (MVP)** | Tasarımcı ekran · hazır HTTP API servisi · paralel dallar (fork/merge) · child sürecin gerçekten çalışması · tenant sorgu filtresi · Localization API · simülasyon (PreExecution) · çoklu takvim · partitioning / bulk API · MySQL / Oracle / SQLite |
| **Teslimatlar** | NuGet paketleri (`Core`, `Persistence.*`, `Expressions.*`, `Actions.Builtin`), `samples/InvoiceApproval` örnek host, `schemas/scheme.schema.json` (GAP A4), host kılavuzu (`docs/`, GAP C2), CI ile yeşil test seti (InMemory + Postgres + SQL Server) |
| **Kısıtlar** | .NET 10 LTS, C# 14, EF Core 10; yeni bağımlılık yalnız §5 kararıyla; `sealed record`, `TimeProvider`, keyed DI, snake_case DB; `TreatWarningsAsErrors`; public API dokümanda yoksa yok |
| **Varsayımlar** | 3 geliştirici, haftada 4.5 etkili gün, görevler dalga sırasına uyar, dokümandaki tip adları bağlayıcı, Dalga 0'dan önce GAP-ANALYSIS C3 ve P-00'a bağlı A/B kararları kapanır |
| **Başarı ölçütleri** | `InvoiceApproval` tüm senaryoları üç store'da geçer; 2-node simülasyonunda hiçbir timer/outbox çift çalışmaz; 10k açık süreçte timer gecikmesi p95 < 2 s, komut p95 < 150 ms (Postgres) (GAP C1); paket test → prod zip ile taşınıp tek çağrıyla aktifleşir; `dotnet format --verify-no-changes` ve mimari testleri CI'da zorunlu |
| **Başlıca riskler** | P-00 imzası GAP kararları kapanmadan yazılırsa yeniden iş (≈ 10 AG); DynamicExpresso / NCalc kum havuzu; E-03 (15 AG) tek kişide; çok node önbellek geçersizleme; B geliştiricisinin Dalga 4–5 yığını takvimi belirler |

## 2. Epic haritası

Her epic bir **senaryo** ile tanımlanır: epic bittiğinde bu senaryo uçtan uca çalışır. "Spec" sütunu `DEVELOPMENT-SPECS.md §1`'e, "Görevler" `concepts/*.md`'ye bağlanır. Durum bugün hepsi için aynı: **tasarım tamam, kod yok**.

| Epic | Senaryo (bitince ne çalışır) | Spec | Görevler | Dalga | Görev AG | +%10 |
|---|---|---|---|---|---|---|
| **EP-01 Temel ve kalite kilitleri** | Boş solution derlenir; CI `dotnet format`, mimari testleri ve `-warnaserror` ile PR'ı reddeder; `task-status.sh` ilerlemeyi ve GAP kapısını raporlar | S0 | W0-01…W0-04 | 0 | 4.5 | 5 |
| **EP-02 Şema modeli ve doğrulama** | `InvoiceApproval/scheme.json` parse edilir, SCH hataları satır-yol ile raporlanır; stage, Call Activity, takvim, timer, parametre, çeviri modelleri hazır | S1, S2 | K-00…K-02, K-04…K-09, K-12, K-16…K-18, SP-01, SP-02, O-06 | 1–6 | 26.5 | 29 |
| **EP-03 Kalıcılık: PostgreSQL + SQL Server** | Aynı sözleşme testleri InMemory, Postgres ve SQL Server'da geçer; timer ve outbox claim'i iki node'da çakışmaz; migration tek node tarafından koşar | S5 | P-00, P-10, P-11, P-12 | 3–6 | 28 | 31 |
| **EP-04 Koşul ve ifade motorları** | `Amount > 10000 && Vendor.Risk == 'High'` NCalc ya da DynamicExpresso ile değerlendirilir; izin listesi dışı tip ve üye reddedilir | S6 | K-13, K-14, X-01, X-02, R-14 | 4–5 | 9 | 10 |
| **EP-05 Geçiş motoru ve çoklu node** | Süreç oluşturulur, komutla ilerler, Auto zincirini tamamlar, inline action çalışır, lease ile iki node aynı instance'ı almaz; iş takvimiyle süre hesaplanır | S7 | K-11, R-01, R-02, R-03, R-10, R-11, R-13, R-15 | 5–6 | 24 | 26.5 |
| **EP-06 Komut yüzeyi, timer, outbox, kurtarma** | Kullanıcı için uygun komutlar listelenir; timer vadesinde ateşler; outbox action tekrar denenir; çöken node'un işi devralınır; takılan süreç `SetState`/`Resume` ile kurtarılır, çalışan süreç yeni versiyona göçer; tek `WorkflowRuntime` fasadı | S8, S9 | K-15, R-04…R-09, R-12, R-16…R-18 | 4, 7–8 | 29 | 32 |
| **EP-07 Yerleşik action paketi** | Analist C# yazmadan `HttpCall` ile kredi servisini çağırır, cevabı parametrelere yazar, `SetParameter` ile hesap yapar, `PublishEvent` ile olay yayınlar; şema kaydında parametre hatası SCH031 ile yakalanır | S15 | A-01, A-02, A-03 | 7 | 9 | 10 |
| **EP-08 Gözlemlenebilirlik ve SLA** | Her adım/aşama kalışı kaydedilir; olaylar sink'lere gider; OpenTelemetry metrik ve izleri; SLA eşiği aşılınca uyarı/ihlal; "hangi adımda ne kadar bekleniyor" sorgusu | S10 | O-01…O-05 | 1, 5–8 | 13 | 14.5 |
| **EP-09 Namespace, versiyonlama, tenant** | `finans.fatura/FaturaOnayi` 1.2.0 ve 1.3.0 yan yana aktif; çalışan süreç kendi versiyonunda biter; pasifleştirmeden önce etki raporu; wildcard yetkiyle kim ne yapar; tenant anahtarı her kayıtta | S3, S4, S11 | N-01…N-03, V-01, V-02, T-01 | 1, 3, 5, 6 | 17.5 | 19.5 |
| **EP-10 Değişiklik paketi ve ortamlar arası taşıma** | `CHG-1041` test ortamında iki ayrı değişiklikle karışmadan denenir, geçişe eklenir, çakışma görülür, zip ile entegrasyona ve prod'a taşınır, tek çağrıyla aktifleşir; prod yazmayı reddeder | S12 | E-01…E-04 | 3, 4, 7 | 27 | 30 |
| **EP-11 Doğrulama, örnek host, yük testi** | JSON senaryoları üç store'da; 2-node simülasyonu; 10k süreç yük testi hedefleri; Minimal API örnek host şema/süreç/paket/geçiş uçlarıyla | S13 | S-01…S-05, örnek host | 9 | 21 | 23 |
| | **MVP toplamı (EP-01…EP-11)** | | 73 görev | 0–9 | **208.5** | **230.5** |
| **EP-12 Uçtan uca teslim tamamlayıcıları** | Süreç sonlandırılır ve silinir (KVKK); başarısız outbox kayıtları listelenir ve yeniden denenir; "benim bekleyen işlerim" sorgusu; `scheme.schema.json` ile editör desteği; komut tekrarı idempotent; health check; çok node önbellek geçersizleme, migration kilidi, saat kayması, rolling upgrade, takvim saat dilimi, ifade kum havuzu; performans eşikleri; host kılavuzu | GAP A1–A6, B1–B6, C1–C2 | yeni görevler (karar sonrası kimlik alır) | 0–9'a dağılır | 23.5 | 26 |
| | **Uçtan uca çalışan teslim (EP-01…EP-12)** | | | | **232** | **256.5** |
| **EP-13 v1.1** | Stage arkasındaki Call Activity gerçekten child süreç açar ve sonucu parent'ı ilerletir; birleştirme yardımcısı; `SignalProcess` | S14 | SP-03, E-05, A-04 | 10 | 14 | 15.5 |
| **EP-14 v2 — olgunlaşma** | Paralel dallar, tenant filtresi, Localization, node rolleri, simülasyon, çoklu takvim, namespace/versiyon/paket v2, HttpCall v2 | §7.2 | SP-04, T-02, R-19 + 7 konu | — | 55 | 60.5 |
| **EP-15 v3 — ürünleşme** | Partitioning, bulk API, MySQL/Oracle/SQLite, HTTP API servisi, istemci SDK'ları, web tasarımcı | §7.3 | 6 konu | — | 129 | 142 |
| | **Tüm kapsam** | | | | **430** | **474.5** |

## 3. Efor özeti

### 3.1 Şu ana kadar harcanan (tasarım aşaması)
| Ölçü | Değer |
|---|---|
| Süre | 2026-12-07 → 2026-12-28 (3 hafta), 10 commit, 5 çalışma günü |
| Üretilen | 37 doküman, ≈ 3.750 satır / ≈ 41.000 kelime: kavram modeli, 34 tasarım kararı, 78 görev tanımı (74 kavram + 4 Dalga 0) (Girdi / Çıktı / Adımlar / Kabul testi), spec paketleri, desen kataloğu, ajan kuralları, örnek şema, eksik analizi |
| Harcanan efor (tahmin) | **≈ 7 AG** insan zamanı (yapay zekâ destekli tasarım oturumları; commit takviminden türetildi) |
| Geleneksel eşdeğeri | ≈ 30 AG (aynı derinlikte mimari doküman, görev kırılımı ve tahmin için üç haftalık mimar + analist çalışması) |

### 3.2 Kalan ve toplam
| Kapsam | Görev AG | +%10 entegrasyon | Risk payıyla | 3 kişi, 4.5 gün/hafta | Birikimli takvim |
|---|---|---|---|---|---|
| MVP (EP-01…EP-11) | 208.5 | 230.5 | 277 (%20) | ≈ 21 hafta | 21 hafta |
| **Uçtan uca çalışan teslim** (EP-01…EP-12) | **232** | **256.5** | **≈ 308 (%20)** | **≈ 23 hafta** | **23 hafta** |
| + v1.1 (EP-13) | 14 | 15.5 | 18.5 (%20) | ≈ 1.5 hafta | 24.5 hafta |
| + v2 (EP-14) | 55 | 60.5 | 79 (%30) | ≈ 6 hafta | 30.5 hafta |
| + v3 (EP-15) | 129 | 142 | 185 (%30) | ≈ 14 hafta | ≈ 44.5 hafta |
| **Tüm kapsam** | **430** | **474.5** | **≈ 590** | | **≈ 10.5 ay** |
| Harcanan tasarım | ≈ 7 AG (geleneksel eşdeğeri ≈ 30) | | | | |

"Uçtan uca çalışan teslim" tanımı: MVP + GAP-ANALYSIS A (kullanılabilirlik), B (çok sunucu güvenliği), C1–C2 (ölçüt ve kılavuz). Bu olmadan MVP derlenir ve testleri geçer ama işletmeye alınamaz: süreç silinemez, takılan outbox elle düzeltilir, ikinci node eski şemayı görür.

### 3.3 Kişi bazlı (3 geliştirici, `DEVELOPMENT-SPECS §3.1`)
| | A (Core / Runtime) | B (Persistence / Outbox / HttpCall) | C (Katalog / Paket / Gözlem) |
|---|---|---|---|
| MVP görev AG | 69.5 | 71 | 68 |
| EP-12 payı (öneri) | A1, A5, B3, B6, C1 ≈ 6 | A2, A6, B2, B4 ≈ 5 | A3, A4, B1, B5, C2 ≈ 12.5 |
| Toplam görev AG | ≈ 75.5 | ≈ 76 | ≈ 80.5 |
| Risk payıyla (×1.32) | ≈ 100 ≈ 22 hafta | ≈ 100 ≈ 22 hafta | ≈ 106 ≈ 23.5 hafta |

C'nin yükü E-03 ve EP-12'deki atama tablosu (A3) ile en yüksek; A3 "motor dışı" kararıyla kapanırsa C ≈ 75.5 ve takvim ≈ 22 hafta.

## 4. Kilometre taşları (3 kişi, Dalga 0 başlangıcı = hafta 0)

| Hafta | Kilometre taşı | Kanıt |
|---|---|---|
| −1 | GAP-ANALYSIS kararları (C3, A1–A5, B1, B4) | README §5 "onaylandı", GAP satırları `Taşındı` |
| 1 | EP-01: iskelet, CI, kilitler | boş solution yeşil, `dotnet format --verify-no-changes` CI'da |
| 4 | K-00 altın görev + şema parser çekirdeği | `scheme.json` parse, `PATTERNS.md` gerçek koddan |
| 8 | EP-02 + EP-04 + P-00/P-10 | validator tam, InMemory store sözleşme testleri |
| 12 | EP-05: ilk süreç uçtan uca InMemory'de | `InvoiceApproval` komutla ilerler, lease çalışır |
| 15 | EP-03 Postgres + SQL Server, EP-09 | aynı testler üç store'da; çoklu aktif versiyon |
| 18 | EP-06 + EP-07 + EP-08 | timer, outbox, HttpCall, SLA, metrikler |
| 20 | EP-10 | paket test → entegrasyon → prod zip ile |
| 23 | EP-11 + EP-12: **uçtan uca teslim** | senaryo seti, 2-node, yük hedefleri, örnek host, kılavuz |
| 24.5 | EP-13 v1.1 | child süreç, MergeAssistant, SignalProcess |

## 5. Açık kararlar (teslimi etkileyen)
1. GAP C3: `BannedApiAnalyzers`, prod acil düzeltme yolu, SQL Server 2019+, Postgres birincil — Dalga 0 öncesi.
2. GAP A3: atama tablosu motorda mı, host'ta mı — C'nin yükünü ve P-00 şemasını belirler.
3. Ekip: 3 kişi varsayımı; Designer (EP-15) için frontend yetkinliği yok.
4. v2/v3 spec'leri yazılmadı; EP-14/EP-15 sayıları üst sınır.
