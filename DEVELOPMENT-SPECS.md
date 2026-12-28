# Geliştirme Spec'leri ve Adam-Gün Tahminleri

> `README.md §2`'deki 31 kararı ve `concepts/*.md`'deki görevleri **teslim edilebilir spec paketlerine** böler ve her birine adam-gün (AG) maliyeti yazar. Görevlerin tam tanımı kavram dosyalarında; burada yalnız paketleme, sıra ve maliyet var. Sayılar `README.md §8` dalgalarıyla uyumludur; dalga "ne zaman", spec "ne teslim edilir" sorusuna cevap verir.
> Son güncelleme: 2026-12-24

## 0. Tahmin varsayımları
- **1 AG** = bir kıdemli .NET geliştiricisinin bir iş günü (≈ 6 etkili saat). Orta kıdem için sayıları 1.4 ile çarp.
- Her görevin maliyetine **dahil:** kabul testleri (AGENTS.md §4), `dotnet format` ve mimari testlerine uyum, `dotnet build -warnaserror` temizliği, kavram dosyası güncellemesi, PR incelemesine cevap. **Dahil değil:** PR inceleyen kişinin süresi, ürün kararı toplantıları, ekran/tasarımcı (motor dışı), prod kurulum.
- HTTP API yalnız `samples/InvoiceApproval` host'u kadar (Minimal API, kimlik doğrulama yok). Gerçek bir API servisi ayrı bir projedir (README §4 v3).
- Her spec'in toplamına görevler arası entegrasyon için **%10** eklenmiştir ("Toplam" sütunu). Program düzeyinde ayrıca **%20 risk payı** (§4).
- Tahminler üç noktalı değil tek değerdir; belirsizliği yüksek görevler `±` ile işaretlidir ve §4'te ayrıca listelenir.

## 1. Spec paketleri — özet

| # | Spec | Kararlar | Görevler | Dalga | AG (görevler) | Toplam AG |
|---|---|---|---|---|---|---|
| S0 | Proje iskeleti, CI, stil ve mimari kilitleri | #1, #14, #17, #33 | W0-01, W0-02, W0-03, W0-04 | 0 | 4.5 | 5 |
| S1 | Şema modeli, parser, validator | #2, #4, #6, #10, #12 | K-00…K-02, K-04…K-09, K-12, K-16, K-17 | 1–4 | 20 | 22 |
| S2 | Stage ve Call Activity modeli | #16, #19, #20, #21 | K-18, SP-01, SP-02, O-06 | 1, 3, 5, 6 | 6.5 | 7 |
| S3 | Namespace ve tasarım zamanı yetkisi | #22, #23 | N-01, N-02, N-03 | 1, 3, 5 | 7.5 | 8.5 |
| S4 | SemVer versiyonlama ve etki kontrolü | #24, #25 | V-01, V-02 | 1, 6 | 8 | 9 |
| S5 | Persistence (Abstractions, InMemory, EF ortak katman, PostgreSQL, SQL Server) | #8, #15, #18, #32 | P-00, P-10, P-11, P-12 | 3, 4–6 | 28 | 31 |
| S6 | Koşul, kısıt ve ifade motorları | #5 | K-13, K-14, X-01, X-02, R-14 | 4, 5 | 9 | 10 |
| S7 | Geçiş motoru çekirdeği | #13 | K-11, R-01, R-02, R-03, R-10, R-11, R-13, R-15 | 5, 6 | 24 | 26.5 |
| S8 | Komut yüzeyi, timer, outbox, hata ve timeout | #9, #11, #13 | K-15, R-04, R-05, R-06, R-07, R-08, R-09, R-12 | 4, 7, 8 | 20 | 22 |
| S9 | Instance yönetimi, göç ve runtime fasadı | — | R-16, R-17, R-18 | 8 | 9 | 10 |
| S10 | Gözlemlenebilirlik ve SLA | #10, #11 | O-01, O-02, O-03, O-04, O-05 | 1, 5–8 | 13 | 14.5 |
| S11 | Tenant alanı | #8 | T-01 | 5 | 2 | 2 |
| S12 | Değişiklik paketi, bağlam, geçiş takvimi, taşıma, diff | #26–#31 | E-01, E-02, E-03, E-04 | 3, 4, 7 | 27 | 30 |
| S13 | Doğrulama, örnek host, yük testi | — | S-01…S-05, örnek host | 9 | 21 | 23 |
| S15 | Yerleşik action paketi (SetParameter, HttpCall, PublishEvent, Log) | #34 | A-01, A-02, A-03 | 7 | 9 | 10 |
| | **MVP toplamı** | | **73 satır** | | **208.5** | **230.5** |
| S14 | v1.1: Call Activity yürütme, MergeAssistant, SignalProcess | #21, #31, #34 | SP-03, E-05, A-04 | 10 | 14 | 15.5 |
| | **MVP + v1.1** | | | | **222.5** | **246** |

Program risk payı (%20) ile **MVP ≈ 275 AG**, MVP + v1.1 ≈ 290 AG. Takvim karşılığı §3.

## 2. Spec paketleri — ayrıntı

Her paket: amaç, kapsam (kararlar), görevler ve tahminleri, bitti kriteri, bağımlılık, riskler.

### S0 · Proje iskeleti, CI, stil ve mimari kilitleri — 5 AG
**Amaç:** boş solution derlensin, CI yeşil, görev durumu script'i çalışsın; stil ve mimari kuralları ilk koddan önce makineyle zorlansın (karar #33).
| Görev | AG | Not |
|---|---|---|
| W0-01 Solution iskeleti (projeler, `Directory.Build.props`, `TreatWarningsAsErrors`, analyzer'lar) | 1.5 | PROJECT-STRUCTURE ağacı birebir |
| W0-02 CI (`dotnet build -warnaserror`, test, Testcontainers için Docker servisi) | 1 | |
| W0-03 `scripts/task-status.sh` | 0.5 | `concepts/*.md` işaretlerini tarar, README §8 sayaçlarını yazar |
| W0-04 Stil ve mimari kilitleri (`.editorconfig` error, `AnalysisMode=All`, `GlobalUsings`, mimari testleri, format CI adımı, pre-commit) | 1.5 | boş solution'da yeşil; her yeni assembly otomatik kapsanır |
**Bitti:** `dotnet build` ve boş test koşusu CI'da yeşil; stil ihlali içeren örnek dosya derlemeyi düşürür; mimari testleri koşar. **Bağımlılık:** yok. **Risk:** düşük.

### S1 · Şema modeli, parser, validator — 20 AG
**Amaç:** `samples/InvoiceApproval/scheme.json` parse edilir, doğrulanır, hash'lenir; tüm model record'ları hazır.
| Görev | AG | Not |
|---|---|---|
| K-00 `WorkDuration` + `DurationParser` — **altın görev** | 3 | `"2 wdays"`, `"1 d 3 h"`, ms; tek kişi yazar, tek inceleyici; `PATTERNS.md` gerçek koddan güncellenir (+1.5 AG) |
| K-01 `ActivityDefinition` | 1 | |
| K-02 `TransitionDefinition` | 1 | condition/restriction And/Or ağaçları |
| K-05 `CommandDefinition` | 0.5 | |
| K-06 `ParameterDefinition` + `ParameterBag` | 1.5 | tip dönüşümü, persistent/temporary |
| K-07 `ActorDefinition` | 0.5 | |
| K-08 `TimerDefinition` | 1 | |
| K-16 `WorkCalendar` | 2 | iş günü/saat hesabı, tatil listesi |
| K-17 Annotation / Localization modeli | 1 | |
| K-04 `SchemeDefinition` | 1.5 | `FrozenDictionary` lazy erişim, yardımcılar |
| K-09 JSON parser + `DefinitionHash` | 2 | STJ ayarları, converter'lar, kanonik JSON |
| K-10 `SchemeValidator` (SCH001–SCH098 arası tüm kurallar, `schemeLookup` kancası) | 4 ± 1 | en büyük parça; namespace/versiyon/call activity kuralları dahil |
| K-12 Extensibility arayüzleri (`IWorkflowAction`, `IWorkflowCondition`, `IRuleProvider`, …) | 1 | |
**Bitti:** örnek şema parse → serialize → parse eşit; validator tüm kodlar için test; hash `designer` değişiminde sabit. **Bağımlılık:** S0. **Risk:** K-10'da kural sayısı; SP-02 ve V-01 kuralları da buraya eklendiği için kaymaya açık.

### S2 · Stage ve Call Activity modeli — 7 AG
**Amaç:** `stages[]` ve `subprocess {}` şemada tanımlanır ve doğrulanır; stage süreleri ölçülür. Davranış (child süreç) v1.1 (S14).
| Görev | AG | Not |
|---|---|---|
| K-18 `StageDefinition` | 0.5 | |
| SP-01 Fork model alanları (parse edilir, SCH090 ile reddedilir) | 1 | |
| SP-02 Call Activity modeli + validator (SCH091–096, `MappingValidator`) | 3 | |
| O-06 Stage gözlemlenebilirliği (`StageStayWriter`, event'ler, stage SLA) | 2 | S10'daki `StayWriter` kalıbını izler |
**Bitti:** stage girilince/çıkınca event ve stay kaydı; call activity'li şema doğrulanır. **Bağımlılık:** S1, O-01. **Risk:** düşük.

### S3 · Namespace ve tasarım zamanı yetkisi — 8.5 AG
**Amaç:** `namespace/code` kimliği, wildcard grant'lar, `SchemeCatalog` tek yetkili yüzey.
| Görev | AG | Not |
|---|---|---|
| N-01 `SchemeRef`, `NamespacePattern`, desen eşleme | 1.5 | |
| N-02 Grant modeli, `INamespaceGrantStore`, `ISchemeStore` versiyon anahtarları | 2 | InMemory + Postgres store (P-10/P-11 ile aynı PR değil, aynı kişi) |
| N-03 `NamespaceAuthorizer` + `SchemeCatalog` (Read/Create/Update/Activate/Manage, `ISubjectResolver`) | 4 | V-02 akışları sonradan bunun üstüne biner |
**Bitti:** grant tablosuna göre katalog işlemleri reddedilir/geçer; örnek grant seti testi. **Bağımlılık:** S1, P-00. **Risk:** düşük.

### S4 · SemVer versiyonlama ve etki kontrolü — 9 AG
**Amaç:** `1.1.*` desen çözümlemesi, çoklu aktif versiyon, save-as, üzerine yazma, etki raporu.
| Görev | AG | Not |
|---|---|---|
| V-01 `SchemeVersion`, `VersionPattern`, çözümleme kuralı, `basedOn` alanı | 2 | |
| V-02 `SchemeResolver`, `ImpactChecker` (`Check`, `CheckBatch`, "bağımlılığı pasif"), `SaveAsync`/`SetActiveAsync` akışları, `IContextResolver` arayüzü | 6 ± 1 | parent tarama + eşleme kontrolü SP-02'ye dayanır |
**Bitti:** `SaveOptions { Overwrite, Force }` akışı; aktif/pasif değişiminde kıran parent yakalanır; batch tek rapor. **Bağımlılık:** S1, S3, SP-02. **Risk:** etki kontrolü kapsamı büyüyebilir (eşleme tipi kontrolü).

### S5 · Persistence — 31 AG
**Amaç:** tüm store arayüzleri, InMemory sağlayıcı, sağlayıcıdan bağımsız EF Core 10 ortak katmanı, PostgreSQL ve SQL Server sağlayıcıları (yalnız `ISqlDialect` + migration), üç hedefte aynı sözleşme testleri (karar #32).
| Görev | AG | Not |
|---|---|---|
| P-00 Persistence.Abstractions (kayıt tipleri, 10+ store arayüzü, ambient `IUnitOfWork`) | 3 | imzalar bağlayıcı; N-01/V-01/E-01 alanları içerir |
| P-10 InMemory sağlayıcı + sözleşme test seti | 4 | sözleşme testleri burada yazılır, P-11 ve P-12 aynısını koşar |
| P-11 EF ortak katman (DbContext, entity'ler, LINQ store'lar, `ISqlDialect`, `tenant_key`) + PostgreSQL (dialect, migration'lar, `SKIP LOCKED`) | 14 ± 3 | Dalga 4'te başlar, 6'ya kadar sürer; en büyük tek görev; ortak katman ayrımı +2 AG |
| P-12 SQL Server sağlayıcı (dialect: `UPDLOCK/READPAST`, `OUTPUT`, sayaç upsert; tip eşlemesi; migration'lar; Testcontainers `MsSql`; CI ikinci iş) | 7 ± 2 | Dalga 5; P-11 ortak katmanı bitince |
**Bitti:** aynı sözleşme testleri InMemory, Postgres ve SQL Server'da yeşil; `P12_SameSchemaAsPostgres` geçer. **Bağımlılık:** S1 (kayıt tipleri). **Risk:** yüksek; EF Core 10 sağlayıcı sürüm uyumu, dialect dışına SQL sızması (test ile kilitli), SQL Server sayaç upsert'inde kilitlenme.

### S6 · Koşul, kısıt ve ifade motorları — 10 AG
| Görev | AG | Not |
|---|---|---|
| K-13 `RestrictionEvaluator` (actor + rule + And/Or) | 2 | |
| K-14 `ConditionEvaluatorPipeline` (Always, Otherwise, Action, Expression) | 2 | |
| X-01 NCalc paketi | 2 | |
| X-02 DynamicExpresso paketi | 2 | |
| R-14 Evaluator resolver + izin listesi | 1 | keyed DI |
**Bitti:** örnek şemanın tüm koşulları iki motorda aynı sonucu verir; izin dışı motor reddedilir. **Bağımlılık:** S1. **Risk:** düşük.

### S7 · Geçiş motoru çekirdeği — 26.5 AG
**Amaç:** ilk uçtan uca geçiş: `CreateInstance → ExecuteCommand → Idled`; auto zincir; lease; worker pool.
| Görev | AG | Not |
|---|---|---|
| K-11 `TransitionSelector` (seçim algoritması, öncelik, Otherwise) | 3 | |
| R-01 Runtime iskeleti, `WorkflowEngineOptions` (EnvironmentName/Role dahil), `BoundedWorkerPool`, heartbeat, DI | 4 | |
| R-02 `ProcessInstance`, `ProcessStatus` | 2 | |
| R-03 `TransitionExecutor` (kritik yol: lease, pre/post action, auto zincir, hata, history) | 8 ± 2 | tek kişi; diğerleri ona parça hazırlar |
| R-10 Yerleşik rule provider'lar | 2 | |
| R-11 Inline `ActionRunner` | 2 | |
| R-13 `CalendarResolver` | 1 | |
| R-15 `StatusResolver` (status geçişleri, hata kuralı) | 2 | |
**Bitti:** InMemory üzerinde örnek şema ilk komuttan `Idled`'a; iki node'da aynı instance'ı aynı anda işleme `ConcurrencyException`. **Bağımlılık:** S1, S5 (P-10), S6. **Risk:** yüksek; R-03 tasarımdaki algoritmanın tamamını taşır.

### S8 · Komut yüzeyi, timer, outbox, hata ve timeout — 22 AG
| Görev | AG | Not |
|---|---|---|
| K-15 `TimerDueCalculator` (takvim-duyarlı) | 2 | |
| R-08 `GetAvailableCommands` (kısıt + actor filtresi) | 2 | |
| R-09 `ExecuteCommand` | 3 | |
| R-04 `TimerWorker` (`SKIP LOCKED`, batch, node rolü) | 3 | |
| R-12 Outbox enqueue + worker (retry, idempotency) | 3 | |
| R-06 Exception handler yürütme | 2 | |
| R-07 Execution & Idle timeout | 2 | |
| R-05 Lease expiry, yetim kurtarma | 3 | |
**Bitti:** timer ateşler, outbox action bir kez çalışır, çöken node'un işi devralınır. **Bağımlılık:** S7. **Risk:** orta; çift çalışma (S-04 simülasyonu) burada yakalanır.

### S9 · Instance yönetimi, göç ve runtime fasadı — 10 AG
| Görev | AG | Not |
|---|---|---|
| R-16 `SetState` / `SetActivity` / `Resume` | 3 | |
| R-17 Pasif şemadan instance göçü (`UpdateSchemeIfInactiveAsync`, bağlam geçirir) | 3 | |
| R-18 `WorkflowRuntime` fasadı, `CreateInstanceParams.Context`, sorgu metotları | 3 | |
**Bitti:** public API yüzeyi tamam, kavram dosyalarındaki imzalarla birebir. **Bağımlılık:** S7, S8, O-05, V-02. **Risk:** düşük.

### S10 · Gözlemlenebilirlik ve SLA — 14.5 AG
| Görev | AG | Not |
|---|---|---|
| O-03 `Meter`, OTel metrik adları, trace | 2 | Dalga 1'de başlar |
| O-02 Event modeli, zarf, sink'ler (bağlam alanları dahil) | 2 | |
| O-01 `ActivityStay` yazımı (`DurationMs` + `WorkingDurationMs`) | 2 | |
| O-04 `SlaScheduler` (eşik timer'ları, `SlaBreached`) | 3 | |
| O-05 Sorgu API'si (stay, event, `ListByContextAsync`, `StayQuery.Context`) | 4 | |
**Bitti:** örnek süreçte her activity/stage için stay satırı, SLA aşımı event'i, metrikler OTel exporter'da görünür. **Bağımlılık:** S7. **Risk:** düşük.

### S11 · Tenant alanı — 2 AG
| Görev | AG | Not |
|---|---|---|
| T-01 `TenantId` her kayıt ve sorguya | 2 | filtreleme davranışı v2 (T-02) |

### S12 · Değişiklik paketi, bağlam, geçiş takvimi, taşıma, diff — 30 AG
**Amaç:** `CHG-xxxx` paketleri, test ortamında bağlamla çalıştırma, Freeze, geçiş takvimi, zip export/import, toplu aktifleştirme, ortam rolleri, `SchemeDiff`.
| Görev | AG | Not |
|---|---|---|
| E-01 `ChangePackage`/`Release` modeli, 3 store arayüzü, 7 tablo, `ContextKind/Number` | 5 | InMemory + Postgres |
| E-02 Manifest, zip yazıcı/okuyucu (deterministik, hash doğrulama) | 3 | BCL `System.IO.Compression` |
| E-04 `SchemeDiff`, `ThreeWay`, `basedOn` | 4 | saf Core, testi kolay |
| E-03 `ChangePackageService`: paket/geçiş yaşam döngüsü, `ContextResolver`, `ReleaseConflictDetector`, birleştirme paketi, `ImportPlanner`, `ActivateReleaseAsync`, rol koruması, event/metrik, 22 senaryo testi | 15 ± 4 | en belirsiz görev; örnek host uçları S13'te |
**Bitti:** üç InMemory "ortam" (Development/Staging/Production) arasında hikâyenin 15 adımı test olarak yeşil. **Bağımlılık:** S4, S3, O-05, SP-02. **Risk:** yüksek; servis yüzeyi 30 metot, çok sayıda durum geçişi. İki PR'a bölünmesi önerilir: E-03a paket + bağlam + export/import, E-03b geçiş takvimi + birleştirme + toplu aktifleştirme (≈ 7 + 8 AG).

### S13 · Doğrulama, örnek host, yük testi — 23 AG
| Görev | AG | Not |
|---|---|---|
| S-01 Scenarios test altyapısı (JSON şema + komut dizisi → beklenen state) | 3 | |
| S-02 `InvoiceApproval` tam senaryo seti | 4 | |
| S-03 Postgres + SQL Server entegrasyon (Testcontainers, sözleşme + senaryo, iki sağlayıcı) | 3 | |
| S-04 2-node simülasyon (aynı DB, timer/outbox çift çalışmıyor) | 3 | |
| S-05 Yük testi (10k instance, timer gecikmesi) | 3 ± 1 | ölçüm + ayar döngüsü |
| Örnek host: Minimal API, `concepts/change-package.md` "Örnek host uçları" tamamı, süreç uçları, `ISubjectResolver` sahte implementasyonu | 5 | motorun parçası değil ama MVP teslimine dahil |
**Bitti:** README §8 "MVP tamam". **Bağımlılık:** her şey. **Risk:** orta; yük testinde bulunan sorunlar S5/S7'ye geri döner (risk payından karşılanır).

### S15 · Yerleşik action paketi — 10 AG
**Amaç:** sık dış entegrasyon ve parametre işleri için sıfır C# ile çalışan action'lar; `HttpCall` şema parametreleriyle dış servis çağırır, cevabı parametrelere yazar (karar #34).
| Görev | AG | Not |
|---|---|---|
| A-01 `ParameterTemplate` (şablon + `=`ifade), `IActionParameterSchema`, `SetParameter`, `Log`, `SCH031/032` kayıt anı doğrulaması | 3 | şablon motoru A-02 ve A-03'ün temeli |
| A-02 `HttpCall` (adlı `HttpClient`, `body` şablon/ifade, `response.map` JSON yol, `onError`, seçici retry, `Idempotency-Key`, örnek şemada `CreditCheck`) | 5 ± 1 | `Microsoft.Extensions.Http`; sahte `HttpMessageHandler` testleri |
| A-03 `PublishEvent` (`Custom.<ad>` event) | 1 | |
**Bitti:** `InvoiceApproval` kredi kontrolü hiç C# yazmadan `HttpCall` ile çalışır (`A02_InvoiceApprovalCreditCheckZeroCode`). **Bağımlılık:** S7 (R-11, R-14), S8 (R-12), S9 (R-18 `SetPersistentParametersAsync`), S10 (O-02), S3 (N-03 `SchemeCatalog`). **Risk:** orta; JSON yol ve ifade bağlamı (`$` + parametreler) sınırlarının net tutulması.

### S14 · v1.1 — 15.5 AG
| Görev | AG | Not |
|---|---|---|
| SP-03 Call Activity yaşam döngüsü (`CallActivityStarter`, `SubprocessSignalHandler`, `samples/CreditCheck`) | 6 | |
| E-05 `MergeAssistant` (önizle / seç / uygula; host uçları) | 6 | E-04 `ThreeWay` üstüne |
| A-04 `SignalProcess` yerleşik action (başka sürece komut, outbox üzerinden) | 2 | SP-03 sinyal altyapısıyla ortak |

### v2 backlog (tahmin kaba, spec yazılmadı)
Görev görev tablo ve v3 ile genel toplam §7'de (v2 ≈ 55 AG, v3 ≈ 129 AG görev; tüm kapsam risk payıyla ≈ 560 AG).

## 3. Takvim: ekip büyüklüğüne göre

Kritik yol (README §8): K-00 → K-02 → K-04 → K-09 → P-00 → P-10 → K-11 → R-02 → R-03 → R-09 → R-04 → S-02 = 3 + 1 + 1.5 + 2 + 3 + 4 + 3 + 2 + 8 + 3 + 3 + 4 = **37.5 AG seri** (K-00 altın görev olarak 3 AG). Ekip ne kadar büyürse büyüsün MVP bundan kısa sürmez; P-11 (12 AG) ve E-03 (15 AG) ikinci ve üçüncü uzun zincirlerdir.

| Ekip | Teorik (230.5 / n) | Kritik yol + kayıp | Beklenen MVP süresi | v1.1 |
|---|---|---|---|---|
| 2 geliştirici | 115 AG | — | **~31 hafta** | +2 hafta |
| 3 geliştirici | 77 AG | — | **~21 hafta** | +1.5 hafta |
| 4 geliştirici | 58 AG | 37.5 AG'ye yakın | **~15 hafta** | +1 hafta |
| 6 geliştirici | 38 AG | kritik yol bağlar | **~10 hafta** | +1 hafta |

Süreler %20 risk payı (230.5 → 277 AG) ve haftada 4.5 etkili gün ile hesaplanmıştır; 6 kişide kritik yol (37.5 × 1.2 ≈ 45 AG) belirleyicidir. Seçilen ekip **3 kişi**; görev dağılımı §3.1'de. Dört kişi verimlilik tepe noktası olurdu (B'nin Dalga 4–5 bloğu bölünür); altıncı kişiden sonra kritik yol beklemesi başlar.

### 3.1 Üç kişilik dağılım (seçilen ekip)

Roller: **A — motor (kritik yol sahibi)**, **B — persistence, değerlendirme motorları, altyapı, doğrulama**, **C — katalog, versiyon, değişiklik paketi, gözlemlenebilirlik**. Her hücre `görev (AG)`; sayılar §2'deki görev tahminleri (entegrasyon payı ve risk payı hariç). Bir kişi dalgasını bitirince kendi sütununda bir sonraki dalgaya geçer; başka sütundaki görevi almaz (sahiplenme kuralı AGENTS.md §2).

| Dalga | A — motor | B — persistence / altyapı | C — katalog / paket / gözlem |
|---|---|---|---|
| 0 | W0-01 Solution (1.5) · W0-04 Stil ve mimari kilitleri (1.5) | W0-02 CI (1) · W0-03 task-status.sh (0.5) | — (W0-01 bitince Dalga 1'e başlar) |
| | **3** | **1.5** | **0** |
| 1 | K-00 WorkDuration — altın görev (3) · K-02 Transition (1) | K-06 Parameter+Bag (1.5) · K-08 Timer (1) · O-03 Meter (2) | K-01 Activity (1) · K-05 Command (0.5) · K-07 Actor (0.5) · K-18 Stage (0.5) · N-01 SchemeRef (1.5) · V-01 SchemeVersion (2) |
| | **4** | **4.5** | **6** |
| 2 | K-04 SchemeDefinition (1.5) | K-16 WorkCalendar (2) · K-17 Annotation/Localization (1) | — (SP-01'e erken başlar) |
| | **1.5** | **3** | **0** |
| 3 | K-09 JSON parser (2) · P-00 Persistence.Abstractions (3) | K-12 Extensibility arayüzleri (1) | SP-01 Fork alanları (1) · N-02 Grant modeli (2) · E-01 ChangePackage modeli + store'lar (5) · E-02 Paket formatı (3) |
| | **5** | **1** | **11** |
| 4 | P-10 InMemory (4) · X-01 NCalc (2) · X-02 DynamicExpresso (2) | K-13 RestrictionEvaluator (2) · K-14 ConditionPipeline (2) · K-15 TimerDueCalculator (2) · **P-11 EF ortak katman + PostgreSQL (14)** | K-10 Validator (4) · E-04 SchemeDiff (4) |
| | **8** | **20** | **8** |
| 5 | K-11 TransitionSelector (3) · R-02 ProcessInstance (2) · R-13 CalendarResolver (1) · R-14 Evaluator resolver (1) | R-01 Runtime iskeleti/pool/heartbeat (4) · R-10 Rule provider'lar (2) · O-02 Event sink'ler (2) · T-01 TenantId (2) · **P-12 SQL Server (7)** | SP-02 Call Activity modeli+validator (3) · N-03 SchemeCatalog + Authorizer (4) |
| | **7** | **17** | **7** |
| 6 | **R-03 TransitionExecutor (8)** · R-11 ActionRunner (2) · R-15 StatusResolver (2) | — (P-11/P-12 sarkar) | V-02 SchemeResolver + ImpactChecker (6) · O-01 StayWriter (2) · O-06 Stage gözlemlenebilirliği (2) |
| | **12** | **0** | **10** |
| 7 | R-08 GetAvailableCommands (2) · R-09 ExecuteCommand (3) · R-04 TimerWorker (3) · A-01 Şablon + SetParameter + Log (3) | R-12 Outbox (3) · R-06 ExceptionHandler (2) · **A-02 HttpCall (5)** | O-04 SlaScheduler (3) · O-05 Sorgu API (4) · R-17 Scheme göçü (3) · A-03 PublishEvent (1) |
| | **11** | **10** | **11** |
| 8 | R-16 SetState/Resume (3) · R-18 Runtime fasadı (3) | R-05 Lease expiry (3) · R-07 Timeout'lar (2) | **E-03 ChangePackageService (15)** |
| | **6** | **5** | **15** |
| 9 | S-01 Scenarios altyapısı (3) · S-02 InvoiceApproval senaryoları (4) · örnek host (5) | S-03 Postgres + SQL Server entegrasyon (3) · S-04 2-node simülasyon (3) · S-05 yük testi (3) | — (E-03 sarkar; sonra S-02'ye paket senaryoları) |
| | **12** | **9** | **0** |
| **Toplam görev AG** | **69.5** | **71** | **68** |
| **+%10 entegrasyon** | **76.5** | **78** | **75** |
| **+%20 risk (≈ hafta, 4.5 gün/hafta)** | **92 AG ≈ 20 hafta** | **94 AG ≈ 21 hafta** | **90 AG ≈ 20 hafta** |

Toplam 208.5 görev AG = §1 ile aynı. Yerleşik action'lar (A-01…A-03) Dalga 7'de üç kişiye dağıtıldı; örnek host A'ya geçti (B'nin Dalga 9 yükü dengelendi). Dalga sayıları "en erken başlangıç"tır; tablo O-05'i ve R-17'yi C'nin sırasında E-03'ten **önce** tutar (E-03 `ListByContextAsync`'i O-05 arayüzüne yazar), bu yüzden C'de Dalga 7/8 yerleri resmi dalgadan farklı görünür.

**Bekleme noktaları ve neden böyle:**
- **A hiç beklemez:** zinciri kendi sütununda (K-00 → K-02 → K-04 → K-09 → P-00 → P-10 → K-11 → R-02 → R-03 → R-09 → R-04 → S-02). R-04 için K-15 (B, Dalga 4) ve R-13/R-14 kendi elinde; A-01 şablon motoru R-11/R-14 bitince, örnek host S-02 ile birlikte. A'nın işi ≈ 20 haftada biter.
- **B'nin yükü Dalga 4–5'te (37 AG) toplanır:** P-11 P-00 bitince (≈ 4. hafta) başlar, P-12 onun ortak katmanını bekler. Bu blok ≈ 10 hafta sürer; bu sırada A ve C kendi dalgalarını bitirir. B Dalga 7–8'de A'nın R-03'ünden sonra R-12/R-06/R-05/R-07'yi alır, Dalga 9'da en ağır doğrulama yükünü taşır (host dahil 14 AG).
- **C'nin yükü Dalga 8'de E-03 (15 AG)** — V-02, N-03, O-05 ve R-17 kendi elinde bittikten sonra; E-03'ün tek dış bağımlılığı SP-02 (kendi) ve O-02 (B, Dalga 5, erken biter). E-03 ikiye bölünürse (E-03a paket/bağlam/taşıma 7, E-03b geçiş/birleştirme/aktifleştirme 8) ilk yarı Dalga 7'ye çekilebilir.
- **İnceleme:** A, B ve C'nin PR'larını; B ve C birbirininkini. K-00 altın görev incelemesi üçünün ortak işi (yarım gün, risk payından).

**Takvim sonucu:** ≈ **21 hafta** (üç sütun dengede, B'nin Dalga 4–5 bloğu belirler); §3 tablosundaki "3 geliştirici ≈ 21 hafta" satırıyla uyumlu. Dört kişiye çıkılırsa B'nin Dalga 4–5 bloğu ikiye bölünür ve süre ≈ 15 haftaya iner (§3 tablosu).

## 4. Riskler ve belirsiz tahminler
| Görev | Tahmin | Belirsizlik | Neden | Azaltma |
|---|---|---|---|---|
| P-11 EF ortak katman + PostgreSQL | 14 | ± 3 | EF Core 10, dialect ayrımı, jsonb, migration'lar, 15+ tablo | Dalga 4'te erken başla; sözleşme testleri P-10'da hazır olsun |
| P-12 SQL Server | 7 | ± 2 | `READPAST` sıralama garantisi, sayaç upsert kilitlenmesi, filtreli index sözdizimi | dialect testlerini P-11 ile aynı sınıftan türet; CI'da baştan iki konteyner |
| A-02 HttpCall | 5 | ± 1 | JSON yol + ifade bağlamı, `onError` sınıflandırması, outbox yazımında `SetPersistentParametersAsync` yarışı | şema alanlarını `JsonParameterSchema` ile kilitle; sahte handler ile tablo-sürümlü testler |
| E-03 ChangePackageService | 15 | ± 4 | 30 metot, 4 durum makinesi, 3 ortam simülasyonu | iki PR'a böl (E-03a/E-03b); hikâye adımlarını test olarak önce yaz |
| R-03 TransitionExecutor | 8 | ± 2 | lease, auto zincir, hata yolu, history tek yerde | tek kişi, dalga 6'da başka iş verme; R-11/R-15/O-01 arayüzden |
| K-10 Validator | 4 | ± 1 | ~30 kural, `schemeLookup` kancası | kuralları tablo-sürümlü test et |
| V-02 ImpactChecker | 6 | ± 1 | parent tarama maliyeti, eşleme kontrolü | `CheckBatch` ile tek tarama; büyük katalogta ölçüm S-05'e |
| S-05 Yük testi | 3 | ± 1 | bulunan sorun başka spec'e döner | risk payından karşılanır |

Toplam belirsizlik ≈ ± 15 AG; %20 risk payı (≈ 46 AG) bunu ve S-05'in geri dönüşlerini kapsar.

## 5. Teslim sırası (spec düzeyinde)
S0 → S1 (+S3, S4 başlangıçları, O-03) → S5 (P-00, P-10) + S6 + S2 → S7 → S8 + S10 + S12 + S15 → S9 → S13 → S14. Her spec'in bitişi README §8'de bir dalga kilometre taşına denk gelir; ilerleme `scripts/task-status.sh` ile görev düzeyinde izlenir, spec düzeyinde bu tablo elle güncellenir.

## 6. Yapılacak işler listesi (düz dilde)
Her satır bir görev; "Ne yapılacak" teknik olmayan okuyucu için, ayrıntı kavram dosyasında. Kim = §3.1 dağılımı (A motor, B persistence/altyapı, C katalog/paket/gözlem). AG = görev tahmini.

| # | Dalga | Görev | Ne yapılacak | Kim | AG |
|---|---|---|---|---|---|
| 1 | 0 | W0-01 Solution iskeleti | Tüm projeleri boş olarak oluştur; derleme ayarları (uyarı = hata) | A | 1.5 |
| 2 | 0 | W0-04 Stil ve mimari kilitleri | Kod stilini derleyiciye zorlat; format kontrolü ve mimari testlerini CI'ya koy | A | 1.5 |
| 3 | 0 | W0-02 CI | GitHub Actions: derle, test et; Postgres ve SQL Server konteynerleri | B | 1 |
| 4 | 0 | W0-03 task-status.sh | Görev işaretlerini tarayıp ilerleme tablolarını güncelleyen script | B | 0.5 |
| 5 | 1 | K-00 WorkDuration (altın görev) | "2 iş günü", "30 sn" gibi süre ifadelerini çözen tip; ilk örnek kod, desen kataloğu bundan güncellenir | A | 3 |
| 6 | 1 | K-02 Transition | Geçiş tanımı modeli: nereden nereye, hangi koşulla, kim tetikler | A | 1 |
| 7 | 1 | K-06 Parameter + ParameterBag | Süreç parametre tanımı ve tip güvenli parametre çantası | B | 1.5 |
| 8 | 1 | K-08 Timer | Zamanlayıcı tanımı modeli | B | 1 |
| 9 | 1 | O-03 Meter | Metrik adları ve OpenTelemetry ölçer | B | 2 |
| 10 | 1 | K-01 Activity | Adım (activity) tanımı modeli | C | 1 |
| 11 | 1 | K-05 Command | Komut tanımı modeli | C | 0.5 |
| 12 | 1 | K-07 Actor | Aktör (kim yapabilir) tanımı | C | 0.5 |
| 13 | 1 | K-18 Stage | Aşama (adım gruplama) tanımı | C | 0.5 |
| 14 | 1 | N-01 SchemeRef | `namespace/code` kimliği ve wildcard desen eşleme | C | 1.5 |
| 15 | 1 | V-01 SchemeVersion | SemVer versiyon tipi, `1.1.*` deseni, "en yüksek eşleşen aktif" kuralı, `basedOn` | C | 2 |
| 16 | 2 | K-04 SchemeDefinition | Şemanın kök modeli; tüm parçaları birleştirir | A | 1.5 |
| 17 | 2 | K-16 WorkCalendar | İş takvimi: iş günü/saat, tatil, takvime göre süre hesabı | B | 2 |
| 18 | 2 | K-17 Annotation / Localization | Ek açıklama ve çeviri modeli | B | 1 |
| 19 | 3 | K-09 JSON parser | Şema JSON'unu okuma/yazma, içerik parmak izi (hash) | A | 2 |
| 20 | 3 | P-00 Persistence.Abstractions | Tüm veritabanı arayüzleri ve kayıt tipleri; sağlayıcıdan habersiz | A | 3 |
| 21 | 3 | K-12 Extensibility arayüzleri | Dış kod takma noktaları: action, condition, rule, evaluator | B | 1 |
| 22 | 3 | SP-01 Fork alanları | Paralel dal alanları modelde var; MVP'de doğrulayıcı reddeder | C | 1 |
| 23 | 3 | N-02 Grant modeli | Namespace yetki kayıtları ve store'u | C | 2 |
| 24 | 3 | E-01 ChangePackage modeli | Değişiklik paketi ve geçiş kayıtları, store'lar, 7 tablo | C | 5 |
| 25 | 3 | E-02 Paket formatı | Zip manifest, deterministik yazıcı/okuyucu, hash doğrulama | C | 3 |
| 26 | 4 | P-10 InMemory | Bellek içi veritabanı sağlayıcısı + tüm sözleşme testleri | A | 4 |
| 27 | 4 | X-01 NCalc | NCalc ifade motoru paketi | A | 2 |
| 28 | 4 | X-02 DynamicExpresso | DynamicExpresso ifade motoru paketi | A | 2 |
| 29 | 4 | K-13 RestrictionEvaluator | Kısıt değerlendirme: bu komutu bu kişi verebilir mi | B | 2 |
| 30 | 4 | K-14 ConditionPipeline | Koşul değerlendirme zinciri (Always / Otherwise / Action / Expression) | B | 2 |
| 31 | 4 | K-15 TimerDueCalculator | Takvime duyarlı zamanlayıcı vade hesabı | B | 2 |
| 32 | 4 | P-11 EF ortak katman + PostgreSQL | EF Core ortak katman, store'lar, Postgres dialect, migration'lar | B | 14 |
| 33 | 4 | K-10 Validator | Şema doğrulayıcı; tüm SCH kuralları (namespace, versiyon, bileşen dahil) | C | 4 |
| 34 | 4 | E-04 SchemeDiff | İki şema versiyonu arasındaki farkı öğe düzeyinde çıkarma; üçlü karşılaştırma | C | 4 |
| 35 | 5 | K-11 TransitionSelector | Hangi geçişin ateşleneceğini seçen algoritma | A | 3 |
| 36 | 5 | R-02 ProcessInstance | Süreç örneği modeli ve durumları | A | 2 |
| 37 | 5 | R-13 CalendarResolver | Sürece hangi takvimin uygulanacağı | A | 1 |
| 38 | 5 | R-14 Evaluator resolver | İfade motoru seçimi ve izin listesi | A | 1 |
| 39 | 5 | R-01 Runtime iskeleti | Motor ayarları (ortam adı/rolü), worker havuzu, node kalp atışı, DI | B | 4 |
| 40 | 5 | R-10 Rule provider'lar | Yerleşik aktör kuralları | B | 2 |
| 41 | 5 | O-02 Event sink'ler | Olay modeli, zarf, yayın | B | 2 |
| 42 | 5 | T-01 TenantId | Tenant alanının her kayda ve sorguya taşınması | B | 2 |
| 43 | 5 | P-12 SQL Server | SQL Server dialect, tip eşlemesi, migration'lar; CI'da ikinci DB | B | 7 |
| 44 | 5 | SP-02 Call Activity modeli | Bileşen alt süreç tanımı ve doğrulaması (davranış v1.1) | C | 3 |
| 45 | 5 | N-03 SchemeCatalog + Authorizer | Yetki kontrollü şema kataloğu; tek yetkili yüzey | C | 4 |
| 46 | 6 | R-03 TransitionExecutor | Geçiş motorunun kalbi: kilit, action'lar, otomatik zincir, hata yolu, geçmiş | A | 8 |
| 47 | 6 | R-11 ActionRunner | Satır içi action çalıştırma | A | 2 |
| 48 | 6 | R-15 StatusResolver | Süreç durum geçişleri ve hata kuralı | A | 2 |
| 49 | 6 | V-02 SchemeResolver + ImpactChecker | Versiyon çözümleme, etki kontrolü, kaydet / farklı kaydet / aktif-pasif akışları | C | 6 |
| 50 | 6 | O-01 StayWriter | Adımda kalış sürelerinin yazımı (duvar saati + iş saati) | C | 2 |
| 51 | 6 | O-06 Stage gözlemlenebilirliği | Aşama süreleri, olayları, aşama SLA'sı | C | 2 |
| 52 | 7 | R-08 GetAvailableCommands | Kullanıcının o an verebileceği komutlar | A | 2 |
| 53 | 7 | R-09 ExecuteCommand | Komut yürütme | A | 3 |
| 54 | 7 | R-04 TimerWorker | Vadesi gelen zamanlayıcıları işleyen arka plan işi | A | 3 |
| 55 | 7 | R-12 Outbox | Güvenilir action kuyruğu ve işleyicisi (tekrar, bir kez çalışma) | B | 3 |
| 56 | 7 | R-06 ExceptionHandler | Adım hata işleyicilerinin yürütülmesi | B | 2 |
| 57 | 7 | O-04 SlaScheduler | SLA eşik zamanlayıcıları ve ihlal olayı | C | 3 |
| 58 | 7 | O-05 Sorgu API | Kalış, olay ve değişiklik bağlamı sorguları | C | 4 |
| 59 | 7 | R-17 Scheme göçü | Çalışan süreci yeni şema versiyonuna taşıma | C | 3 |
| 60 | 7 | A-01 Şablon + SetParameter + Log | `{Param}` şablonu ve `=` ifadesi; parametre yazan ve log atan yerleşik action'lar; kayıt anı parametre doğrulaması | A | 3 |
| 61 | 7 | A-02 HttpCall | Sıfır kodla dış HTTP servisi çağır: şablonlu istek, cevabı JSON yolla parametrelere yaz, hatayı parametreye yaz, seçici tekrar | B | 5 |
| 62 | 7 | A-03 PublishEvent | Şemadan özel olay yayınla | C | 1 |
| 63 | 8 | R-16 SetState / Resume | Süreci elle belirli adıma alma, duranı devam ettirme | A | 3 |
| 64 | 8 | R-18 Runtime fasadı | Dışarıya açılan tek API yüzeyi ve sorgu metotları | A | 3 |
| 65 | 8 | R-05 Lease expiry | Çöken node'un işini devralma | B | 3 |
| 66 | 8 | R-07 Timeout'lar | Çalışma ve bekleme zaman aşımları | B | 2 |
| 67 | 8 | E-03 ChangePackageService | Paket yaşam döngüsü, test bağlamı, geçiş takvimi, birleştirme, export/import, toplu aktifleştirme | C | 15 |
| 68 | 9 | S-01 Scenarios altyapısı | JSON senaryo → beklenen durum test çatısı | A | 3 |
| 69 | 9 | S-02 InvoiceApproval senaryoları | Örnek süreç için tam senaryo seti (12+) | A | 4 |
| 70 | 9 | S-03 Postgres + SQL Server entegrasyon | Aynı testler gerçek iki veritabanında | B | 3 |
| 71 | 9 | S-04 2-node simülasyon | İki motor aynı DB'de; zamanlayıcı/outbox çift çalışmıyor | B | 3 |
| 72 | 9 | S-05 Yük testi | 10k süreç, zamanlayıcı gecikmesi ölçümü | B | 3 |
| 73 | 9 | Örnek host | Minimal API örnek uygulama; şema, süreç, paket, geçiş uçları; sahte kredi servisi | A | 5 |
| | | **MVP toplamı** | | | **208.5** |
| 74 | 10 | SP-03 Call Activity yaşam döngüsü | Bileşen alt sürecin gerçekten açılması, sonucunun parent'a dönmesi | v1.1 | 6 |
| 75 | 10 | E-05 MergeAssistant | Birleştirme yardımcısı: taban seç, farkları göster, seçerek uygula | v1.1 | 6 |
| 76 | 10 | A-04 SignalProcess | Yerleşik action: başka bir sürece komut gönder | v1.1 | 2 |

## 7. Tüm kapsam maliyeti (MVP + v1.1 + v2 + v3)
MVP §1–§6'da görev düzeyinde; v1.1 görevleri kavram dosyalarında tanımlı; v2 ve v3 için spec yazılmadı, tahminler **büyüklük mertebesi**dir ve belirsizlik payı daha yüksektir (v2 %30, v3 %30; Designer ± %50). Sayılar AG.

### 7.1 v1.1 — MVP'nin hemen ardından (Dalga 10)
| Görev | Ne | AG |
|---|---|---|
| SP-03 Call Activity yaşam döngüsü | Bileşen alt süreç gerçekten açılır, `inputs/outputs` eşlenir, sonucu parent'ı ilerletir; `onParentExit`; `samples/CreditCheck`, `InvoiceApproval/scheme.v2.json` | 6 |
| E-05 MergeAssistant | Birleştirme paketinde bekleyen şema için taban seç, farkları göster, seçerek uygula | 6 |
| A-04 SignalProcess | Yerleşik action: başka bir sürece komut gönderme (outbox üzerinden, alt süreç sinyaliyle ortak altyapı) | 2 |
| **v1.1 görev toplamı** | | **14** |
| +%10 entegrasyon | | 15.5 |
| +%20 risk | | **18.5** |

### 7.2 v2 — spec yazılacak
| Konu | Ne | AG | Belirsizlik |
|---|---|---|---|
| SP-04 Fork / merge | Paralel child'lar, parametre kopyalama ve birleştirme stratejileri, `MergeViaSetState`, çocuk silme | 10 | ± 4 |
| T-02 Tenant bağlamı | `ITenantContext`, otomatik sorgu filtresi, tenant başına katalog / ifade izin listesi / takvim | 5 | ± 2 |
| R-19 Localization API | Şema metinlerinin dile göre çözümlenmesi, kültür fallback'i | 3 | ± 1 |
| Node rol ayrımı + yetim politikaları | Yalnız komut / yalnız timer / yalnız outbox node'ları, `IProcessRestorer` ile özelleştirilebilir kurtarma | 5 | ± 2 |
| PreExecution (simülasyon) | `preExecutionImplementation` ile "ne olurdu" koşusu, kalıcı değişiklik yok, rapor | 5 | ± 2 |
| Çoklu takvim | Activity / timer / SLA düzeyinde takvim seçimi, takvim öncelik kuralı | 3 | ± 1 |
| Namespace v2 | Namespace meta tablosu, `Execute` izni (çalışma zamanı), deny grant'ı | 4 | ± 1 |
| Versiyonlama v2 | Aralık operatörleri `^`, `~`, ön-sürüm etiketi (`1.2.0-beta`), pasif parent taraması etki raporunda | 4 | ± 1 |
| Değişiklik paketi v2 | Grant taşıma varsayılanı (1), takvim versiyonlama (3), ortam sırası zorlama (1), `TerminateByContext` (2), paket içinde tenant eşleme (2), prod acil düzeltme yolu `Emergency` izni (3) | 12 | ± 4 |
| HttpCall v2 | Sayfalama, XML cevap, `[*]` JSON yol | 4 | ± 1 |
| **v2 görev toplamı** | | **55** | ± 19 |
| +%10 entegrasyon | | 60.5 | |
| +%30 risk | | **≈ 79** | |

### 7.3 v3 — ürünleşme
| Konu | Ne | AG | Belirsizlik |
|---|---|---|---|
| History / stay partitioning + retention | Zaman bölümlü tablolar, arşivleme ve silme politikaları, sorgu API'si bölüm farkında | 6 | ± 2 |
| Bulk API | Toplu komut, toplu sorgu, toplu şema göçü; sayfalı ve iptal edilebilir | 5 | ± 2 |
| Diğer veritabanı sağlayıcıları | MySQL, Oracle, SQLite: her biri yalnız `ISqlDialect` + migration + Testcontainers CI (≈ 5 × 3) | 15 | ± 5 |
| HTTP API servisi | ASP.NET Core Minimal API: runtime + katalog + paket / geçiş uçlarının tamamı, kimlik doğrulama / `ISubjectResolver`, OpenAPI, API sürümleme, rate limit, tenant başlığı, dağıtım paketi (container) | 25 | ± 8 |
| İstemci SDK'ları | .NET ve TypeScript istemcileri (OpenAPI'den üretim + el yazımı sarmalayıcı) | 8 | ± 3 |
| Designer | Web tasarımcı (React): şema çizimi (activity / transition / stage), özellik panelleri, canlı doğrulama (SCH kodları), versiyon ve diff görünümü, değişiklik paketi / geçiş takvimi ekranları, yetkiye göre yüzey; motor dışı ayrı yetkinlik (frontend) | 70 | ± 35 |
| **v3 görev toplamı** | | **129** | ± 55 |
| +%10 entegrasyon | | 142 | |
| +%30 risk | | **≈ 185** | |

### 7.4 Genel toplam
| Kapsam | Görev AG | +%10 entegrasyon | Risk payıyla | 3 kişiyle süre (4.5 gün/hafta) | Birikimli |
|---|---|---|---|---|---|
| MVP (Dalga 0–9) | 208.5 | 230.5 | 277 (%20) | ≈ 21 hafta | 21 hafta |
| v1.1 (Dalga 10) | 14 | 15.5 | 18.5 (%20) | ≈ 1.5 hafta | 22.5 hafta |
| v2 | 55 | 60.5 | 79 (%30) | ≈ 6 hafta | 28.5 hafta |
| v3 | 129 | 142 | 185 (%30) | ≈ 14 hafta | ≈ 42.5 hafta |
| **Tümü** | **406.5** | **448.5** | **≈ 560** | | **≈ 42 hafta ≈ 10 ay** |

Notlar:
- v3'ün yarısından fazlası Designer'dır ve frontend yetkinliği ister; mevcut üç kişilik .NET ekibine eklenmezse v3 süresi uzar ya da Designer dışarıdan alınır. Designer çıkarılırsa v3 ≈ 75 AG risk payıyla, tüm kapsam ≈ 450 AG ≈ 33 hafta.
- v2 ve v3 kalemleri kavram dosyasına yazıldıkça §2 biçiminde spec'e dönüşür ve bu tablodaki sayı güncellenir; o zamana kadar bütçe için üst sınır olarak okunmalı.
- HTTP API servisi ve Designer motorun değil ürünün parçasıdır; ayrı repo / ayrı teslim planı makul.
