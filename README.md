# Workflow Engine — Proje Durumu

> Bu doküman projenin "tek doğru kaynağı"dır. Görev alan herkes (insan veya agent) önce [AGENTS.md](AGENTS.md)'yi, sonra bunu okur.
> Kavram tanımları ve **görev listeleri** için: [concepts/README.md](concepts/README.md) (her kavram ayrı dosya, her dosyanın sonunda "Görevler")
> Proje yapısı ve kodlama kuralları: [PROJECT-STRUCTURE.md](PROJECT-STRUCTURE.md)
> Yapım sırası ve paralellik: bu dosya §8 · Spec paketleri ve adam-gün tahminleri: [DEVELOPMENT-SPECS.md](DEVELOPMENT-SPECS.md)
> Son güncelleme: 2026-12-24

---

## 1. Proje özeti

Genel amaçlı, .NET'e gömülü (embedded library) bir iş akışı motoru. Referans alınan ürün:
[Optimajet Workflow Engine .NET](https://docs.workflowengine.io/) — "aynısının daha iyisi" hedefleniyor.
Referansın ücretli sunduğu çoklu-sunucu çalışması, gözlemlenebilirlik ve outbox deseni çekirdeğe alınıyor.

**Durum:** Kavram modeli dondu, görev listeleri yazıldı. Kod yazılmadı. 2026-12-11: Stage katmanı, Call Activity (bileşen alt süreç), Namespace + tasarım zamanı yetkisi ve SemVer versiyonlama + aktif versiyon kümesi + etki kontrolü tasarımı eklendi (karar #19–#25; `concepts/stage.md`, `concepts/subprocess.md`, `concepts/namespace.md`, `concepts/versioning.md`). 2026-12-17: Değişiklik paketi, değişiklik bağlamı, geçiş (release) ve ortamlar arası zip export/import tasarımı eklendi (karar #26–#28; `concepts/change-package.md`). 2026-12-24: Ortam rolleri (entegrasyon = prod aynası), geçiş takvimi test'te, Freeze yaşam döngüsü, birleştirme paketi, SchemeDiff (karar #29–#31); sağlayıcı-bağımsız persistence, SQL Server MVP'de (karar #32); stil ve mimari kilitleri, `PATTERNS.md`, çoklu-ajan talimat yüzeyi (karar #33); yerleşik action paketi `HttpCall`/`SetParameter`/`PublishEvent`/`Log` (karar #34). 2026-12-28: `GAP-ANALYSIS.md` yazıldı — 16 eksik, çoğu P-00 imzasına dokunuyor. 2026-12-29: `schemas/scheme.schema.json` (karar #35, GAP A4 kapandı). **Sonraki adım: GAP-ANALYSIS C3 ve A/B kararları, sonra §8 Dalga 0.**

---

## 2. Karar günlüğü

| # | Karar | Tarih |
|---|-------|-------|
| 1 | Platform: .NET (modern .NET), gömülü kütüphane, ayrı servis yok | 2026-10-22 |
| 2 | Şema formatı: JSON (referans XML kullanıyor) | 2026-10-22 |
| 3 | Hedef: genel amaçlı motor, domain'e özel değil | 2026-10-22 |
| 4 | İsimlendirme: referansın terimleri aynen (Scheme, Activity, Transition, Command, ProcessInstance, Actor, Rule, Action, Timer...) | 2026-10-22 |
| 5 | Expression değerlendirme: `IExpressionEvaluator` soyutlaması; NCalc ve DynamicExpresso ayrı paketler; şemada `engine` alanı; runtime'da izin listesi | 2026-10-22 |
| 6 | Action / Rule / Expression referansları şemada **nesne** (`{ "name": ..., "parameter": {...} }`), string değil | 2026-10-22 |
| 7 | Scheme'e artan `version` (int) eklenir; referansta sadece GUID + `isObsolete` var — **#24 ile değişti:** SemVer, `isActive` | 2026-10-22 |
| 8 | `TenantId` her kayıtta nullable sütun olarak ilk günden; filtreleme davranışı MVP dışı | 2026-10-22 |
| 9 | Outbox action MVP'de | 2026-10-22 |
| 10 | Süre hesabı takvim-duyarlı: `DurationMs` (duvar saati) + `WorkingDurationMs` (iş takvimi) birlikte tutulur | 2026-10-22 |
| 11 | SLA tanımı ve eşik timer'ları MVP'de → **Work Calendar da MVP'de** (bağımlılık) | 2026-10-22 |
| 12 | Transition'da en az bir condition yoksa validator **hata** verir (referans sessizce ateşlemiyor) | 2026-10-22 |
| 13 | Node rol ayrımı (`NodeRoles: Commands | Timers | Outbox | Sla`) MVP'ye alındı; motor ayrı worker host olarak ölçeklenebilir | 2026-11-03 |
| 14 | Görev kimlikleri: `K` Core, `P` Persistence, `R` Runtime, `O` Observability, `X` Expressions, `T` Tenant, `SP` Subprocess, `N` Namespace (#23), `V` Versioning (#24), `E` Change Package / Export-Import (#26), `A` Builtin Actions (#34), `S` Scenarios | 2026-11-03 |
| 15 | Persistence transaction'ı **ambient** `IUnitOfWork` (`AsyncLocal`) ile; store'lar parametre almaz | 2026-11-03 |
| 16 | Fork içeren şema MVP'de validator hatası (`SCH090`); sessiz yok sayma yok | 2026-11-03 |
| 17 | Platform **.NET 10 LTS**, C# 14 | 2026-11-03 |
| 18 | ORM **EF Core 10** (Npgsql provider, EF migrations). Dapper kullanılmaz. `SKIP LOCKED` / `RETURNING` / `ON CONFLICT` gibi sorgular EF üzerinden ham SQL (`SqlQuery<T>`, `ExecuteSqlAsync`) — #32 ile sağlayıcı-bağımsız katmana taşındı | 2026-11-03 |
| 19 | **Stage katmanı** MVP'de: şemada `stages[]`, activity'de `stage`; davranışı değiştirmez, `StageStay` + `StageEntered/Exited` event + stage SLA üretir (`concepts/stage.md`) | 2026-12-11 |
| 20 | Bileşen alt süreç modeli **ayrı şemaya referans** (Call Activity: activity'de `subprocess { scheme, version, inputs, outputs, onParentExit }`, transition'da `Subprocess` trigger). Inlining (kopyalama) yapılmaz; aynı-şema fork yalnız paralel child için, v2 | 2026-12-11 |
| 21 | Call Activity **modeli ve validator'ı MVP'de** (SP-02, `SCH091–096`), **davranışı v1.1** (SP-03, Dalga 10). MVP'de call activity içeren şema `SCH096` ile reddedilir | 2026-12-11 |
| 22 | **Namespace** şemanın kimliğinin parçası: `namespace/code`, benzersizlik `(tenant, namespace, code, version)`; hiyerarşik (`finance.invoicing`), kayıt tablosu yok (şemalardan türetilir); `visibility: private | public` bileşen görünürlüğü (`concepts/namespace.md`) | 2026-12-11 |
| 23 | **Tasarım zamanı yetkisi** namespace grant'larıyla: `(desen, özne: servis/departman/rol/kimlik, izinler: Read/Create/Update/Activate/Manage — `Activate` #25 ile `Obsolete`'in yerini aldı)`, wildcard yalnız son segmentte (`finance.*`), deny-by-default, tek yüzey `SchemeCatalog`, host `ISubjectResolver` ile login kullanıcıyı özneye çevirir. `Execute` kapsam dışı (v2). Görev öneki `N` | 2026-12-11 |
| 24 | **SemVer versiyonlama**: `version: "1.1.3"` yazar verir, `isObsolete` yerine `isActive`; aynı `namespace/code` altında **birden fazla aktif** versiyon olabilir; her referans (`subprocess.version`, `CreateInstance`, göç) wildcard desen (`1.1.*`, `1.*`, `*`; yalnız sondan) verir ve **kullanım anında** en yüksek aktif versiyona çözülür; yeni kayıt **pasif doğar**; üzerine yazma yeni `schemeId` + `supersededBy`. Görev öneki `V` (`concepts/versioning.md`) | 2026-12-11 |
| 25 | **Etki kontrolü**: aktif kümeyi veya aktif tanımı değiştiren her işlem (`SetActive`, üzerine yazma) referans veren aktif parent'ları tarar; çözümlemesi boşa düşen veya `inputs/outputs` eşlemesi kırılan parent → işlem durur, `force` ile geçilir ve audit event'i üretilir. "Save as": `SuggestNextVersion` (patch+1), mevcut versiyon adı → onay (`SchemeVersionExistsException`) → validasyon + etki raporu → vazgeçilebilir | 2026-12-11 |
| 26 | **Değişiklik paketi** (`ChangeNumber`, ortam içinde benzersiz): değişiklikler seçilen şema versiyonları/takvimler olarak pakette toplanır; numara dışarıdan gelir; `Open → Frozen → Released`, yan çıkış `Cancelled` (#30 ile adlandırıldı); export yalnız donmuş paketten, içerik donma hash'iyle uyuşmalı; her export revizyon kaydı, zip saklanır. Import iki adım (plan → uygula), tek transaction, versiyonlar pasif gelir, hedefte aynı numaralı `Imported` paket oluşur. Motor servis + format verir, HTTP/ekran host'un. Görev öneki `E` (`concepts/change-package.md`) | 2026-12-17 |
| 27 | **Değişiklik bağlamı**: süreç bir paket/geçiş numarasıyla açılırsa çözümleme önce paketin öğelerine bakar (pasif olsa da kullanılır), yoksa varsayılan; child'lar bağlamı miras alır; kaydetme de bağlamla yapılır (`SaveOptions.Context`, pakete otomatik öğe). **Yalnız `EnvironmentRole = Development` (test) ortamda** (#29 ile daraltıldı; önceki `AllowChangeContext` bayrağı kalktı). İki paket aynı şemada yan yana çalışır | 2026-12-17 |
| 28 | **Geçiş (release) ve takvim**: geçiş **test ortamında** yazılır (numara, `PlannedAt`, `CutoffAt`; API ile uzaktan oluşturulur/güncellenir), donmuş paketler **açık çağrıyla** dahil edilir (otomatik dahil olma yok); aynı `namespace/code` için farklı versiyon = çakışma, çözülmeden mühür yok ve geçiş bağlamı o şema için hata verir; çözüm "birini seç" ya da birleştirme paketi (#30). Geçiş paketleriyle birlikte tek zip olarak taşınır, yalnız etkin öğeler; her ortamda **toplu aktifleştirme** tek etki kontrolü (`CheckBatch`) + "bağımlılığı pasif" kuralı; geçişin önceden aktif yaptığı ama artık etkin olmayan versiyonlar pasife alınır (`ActivatedVersions`). Geçiş her zaman yeniden açılabilir (yeni revizyon); paket export sonrası değişmez. `Production`'da aktifleştirme geçişi ve paketlerini `Released` yapar, `Released` geçişe yeni revizyon kabul edilmez; diğer ortamlar `MarkReleased` ile işaretlenir | 2026-12-17 (rev. 2026-12-24) |
| 29 | **Ortam rolleri** `EnvironmentRole { Development, Staging, Production }`: yazma (şema kaydı, paket, geçiş) ve bağlam yalnız `Development`; `Staging` **prod'un aynasıdır**, yalnız import + geçiş aktifleştirme + export; test orada geçiş aktifleştirilerek bağlamsız yapılır; düzeltme test'te yeni paket, geçişe yeni revizyon. Ortam sırası zorlanmaz, `originChain` kaydedilir | 2026-12-24 |
| 30 | **Paket yaşam döngüsü ve birleştirme paketi**: `Freeze` içeriği dondurur ve paketi takvime aday yapar (`Unfreeze` yalnız export edilmemiş, geçişte değil, birleştirilmemişse); `Cancel` yan çıkış (`deleteUnusedVersions` isteğe bağlı). Birleştirme paketi yalnız **donmuş** kaynaklardan (≥ 2, üst sınır yok, zincirleme serbest, bir kaynak tek birleştirmede): çakışmayan öğeler kopyalanır, çakışanlar `PendingMerges`; geliştirici birleşik versiyonu yazar; geçişe dahil edilince kaynakları geçişten çıkar; `Released` kaskadı kaynaklara iner | 2026-12-24 |
| 31 | **SchemeDiff ve `basedOn`** MVP'de: her versiyon "farklı kaydet"in çıktığı versiyonu `basedOn` olarak taşır (hash dışı); `SchemeDiff` iki versiyonu öğe (`name`) ve alan yolu düzeyinde karşılaştırır, `designer` hariç; üçlü karşılaştırma (`ThreeWay`) saf fonksiyon olarak Core'da. Birleştirme yardımcısı (önizle / seç / uygula, `MergeAssistant`) **v1.1** (E-05); MVP'de birleştirme tasarımcıda elle | 2026-12-24 |
| 32 | **Sağlayıcı değiştirilebilir persistence, MVP'de PostgreSQL + SQL Server**: `Persistence.Abstractions` → `Persistence.EntityFramework` (ortak `WorkflowDbContext`, LINQ store'lar) → `Persistence.PostgreSql` / `Persistence.SqlServer` (yalnız `ISqlDialect`, tip eşlemesi, migration assembly'si). Ham SQL yalnız dialect'in beş metodunda (claim, sayaç upsert, yüzdelik); sağlayıcıya özgü tip yok; `tenant_key` computed sütun; saat `TimeProvider`'dan. Sözleşme testleri üç hedefte koşar (InMemory, Postgres, SQL Server 2019+/Azure SQL). Postgres birincil geliştirme hedefi kalır; P-12 Dalga 5 | 2026-12-24 |
| 33 | **Tek elden çıkmış kod**: farklı geliştiriciler ve farklı yapay zekâ modelleri aynı dokuyu üretsin diye kural **makineyle zorlanır**: `.editorconfig` stil kuralları `error`, `EnforceCodeStyleInBuild`, `AnalysisMode=All`, CI'da `dotnet format --verify-no-changes`, reflection tabanlı mimari testleri (`tests/WorkflowEngine.Architecture.Tests`), `PATTERNS.md` desen kataloğu (her tekrar eden yapının kopyalanacak tam örneği), K-00 **altın görev** (tek kişi yazar, katalog ondan güncellenir), PR şablonu + kontrol listesi, tüm ajan araçları için tek talimat kaynağı `AGENTS.md` (`CLAUDE.md`, `GEMINI.md`, `.github/copilot-instructions.md`, `.cursor/rules`, `.windsurfrules` yalnız ona yönlendirir). Dil kuralı: kod/log/exception İngilizce, `//` yorum Türkçe ve yalnız "neden". W0-04 | 2026-12-24 |
| 34 | **Yerleşik action paketi MVP'de** (`WorkflowEngine.Actions.Builtin`, `o.UseBuiltinActions()`): `SetParameter`, `HttpCall`, `PublishEvent`, `Log` — şemadaki `parameter` ile sürülür, sıfır C# ile dış servis çağrısı, parametre hesabı ve olay yayını. Ortak altyapı: `{Param}` şablonu (+ `process.*`, `now`), `=` önekli ifade (mevcut `IExpressionEvaluator`), `IActionParameterSchema` ile kaydetme anında `SCH031` (hata) / `SCH032` (ad kayıtlı değil, uyarı). `HttpCall` yalnız host'ta tanımlı adlı `HttpClient` ile; şemada mutlak URL ve secret yok; `response.map` JSON yol → parametre, `onError` ile hata parametreye ve seçici retry, otomatik `Idempotency-Key`. Şema içinde kod yok (Roslyn yok). `SignalProcess` v1.1. Bağımlılık `Microsoft.Extensions.Http` (§5). Görevler A-01…A-03, Dalga 7 | 2026-12-24 |
| 35 | **JSON Schema sözleşmesi**: `schemas/scheme.schema.json` (draft 2020-12) şema biçiminin bağlayıcı tanımıdır; kavram dosyalarındaki alan listeleri ve K-04 record'ları ile senkron tutulur, model değişikliği aynı PR'da şemayı günceller. Enum yazımı kanonik: parametre `type`, `visibility`, `mode`, `backoff` küçük harf; diğer enum'lar PascalCase (parser okurken duyarsız). Yerleşik action parametreleri (`SetParameter`, `HttpCall`, `PublishEvent`, `Log`) şemada `if/then` ile tanımlı. Yapısal kurallar burada (SCH005 min 1 condition, trigger alan zorunlulukları, mutlak URL yasağı); çapraz referans kuralları `SchemeValidator`'da. CI `scripts/validate-scheme.py` ile örnek şemayı doğrular (GAP A4 kapandı) | 2026-12-29 |

---

## 3. MVP kapsamı (dondurulmuş)

### 3.1 Model
- Scheme (JSON, `namespace`, `code`, `visibility`, `schemeId`, `version` SemVer, `isActive`, `definitionHash`, `stages[]`); tam ad `namespace/code`; versiyon desenleri `1.1.*` ile en yüksek aktif versiyona çözülür; `SchemeCatalog` save / save-as / aktif-pasif akışları etki kontrollü (karar #24, #25)
- Namespace grant: `(pattern, subjectType, subject, permissions, tenantId)` — şema kataloğu yetkisi; `SchemeCatalog` tek yüzey, `ISubjectResolver` host'tan (karar #22, #23)
- Değişiklik paketi / geçiş: `ChangePackage(changeNumber, items, Open|Frozen|Released|Cancelled, origin, sources?)`, `Release(releaseNumber, plannedAt, cutoffAt, packages, resolutions, activatedVersions)`, `ChangeContext` ile test ortamında paket versiyonlarıyla çalıştırma, birleştirme paketi, zip export/import geçmişi, toplu aktifleştirme, `EnvironmentRole`; `ChangePackageService` tek yüzey; `SchemeDiff` + `basedOn` (karar #26–#31)
- Stage: `name`, `order`, `displayName`, `sla`, `annotations` — activity gruplaması; davranışsız, gözlemlenebilirlik için (karar #19)
- Activity: `name`, `state`, `stage`, `isInitial`, `isFinal`, `isForSetState`, `isAutoSchemeUpdate`, `implementation[]`, `exceptionsHandlers[]`, `executionTimeout`, `idleTimeout`, `sla`, `annotations`, `subprocess` (Call Activity; model MVP, davranış v1.1)
- Transition: `from`, `to`, `classifier`, `trigger` (Command / Auto / Timer / Subprocess), `conditions[]` (+And/Or), `restrictions[]` (+And/Or), `annotations`
- Command: `name`, `inputParameters[]`
- Parameter: `name`, `type`, `purpose` (Temporary / Persistence / System), `isIndexed`
- Condition: Always / Action / Expression / Otherwise
- Actor + Rule (`IRuleProvider.Check`, `GetIdentities`)
- Action: inline (`IWorkflowAction`, DI'dan çözülür) + **outbox** (aynı transaction'da kuyruğa yazılır, worker çalıştırır)
- Yerleşik action'lar: `SetParameter`, `HttpCall`, `PublishEvent`, `Log` — şablon + ifade ile sıfır kod; `SCH031/032` parametre doğrulaması (karar #34)
- Timer: Interval / Time / Date / DateAndTime / Expression; `w` prefix'li takvim-duyarlı birimler
- Work Calendar: haftalık çalışma günleri/saatleri + tatiller + saat dilimi; MVP'de tek `default`
- SLA (activity üzerinde): `expected`, `warnAt[]`, `breachAt`, `calendar`
- Annotation
- Modelde alan var, davranış yok: Subprocess (`rootProcessId`, `parentProcessId`, `nestingLevel`, fork alanları, Call Activity `subprocess` bloğu), Localization, PreExecution, Impersonation, `DisablePersist*`

### 3.2 Runtime
- Stateless: her komut yükle → yürüt → kaydet; bellekte yalnız şema cache'i
- `ProcessInstance.Version` ile optimistic concurrency
- `LockedBy` / `LockedUntil` lease (yetim `Running` tespiti için)
- Status: Initialized / Running / Idled / Finalized / Terminated / Error (referansla aynı)
- Timer worker: kilitli batch claim (`FOR UPDATE SKIP LOCKED` / `UPDLOCK, READPAST`, `ISqlDialect`); koordinatörsüz çoklu node
- Bounded worker pool (`Channel<T>`) — timer ve auto-transition zincirleri
- Action'lar `async` + `CancellationToken` zorunlu
- API: `CreateInstanceAsync`, `GetAvailableCommandsAsync`, `ExecuteCommandAsync`, `SetStateAsync`, `SetActivityWith/WithoutExecutionAsync`, `ResumeAsync`, `GetProcessStatusAsync`, `GetCurrentActivityNameAsync`, `GetCurrentStateNameAsync`, `UpdateSchemeIfInactiveAsync` (pasifleştirme runtime'da değil, `SchemeCatalog.SetActiveAsync`'te)
- Geçiş algoritması: bkz. [concepts/workflow-runtime.md](concepts/workflow-runtime.md)

### 3.3 Gözlemlenebilirlik
- `ActivityStay` tablosu: her activity ziyareti bir satır (`enteredAt`, `exitedAt`, `durationMs`, `workingDurationMs`, `enteredVia`, `exitedVia`, `exitTrigger`, `identityId`, `visitNo`, `slaDeadlineAt`, `tenantId`)
- `StageStay` tablosu: her stage ziyareti bir satır, aynı sütun deseni (karar #19)
- `ProcessInstance.CurrentActivityEnteredAt`, `CurrentStage`, `CurrentStageEnteredAt`
- `IWorkflowEventSink` event'leri: ProcessCreated, ActivityEntered, ActivityExited, StageEntered, StageExited, TransitionExecuted, CommandRejected, ProcessFinalized/Errored/Terminated, TimerScheduled/Fired/Missed, SlaWarning/Breached/Recovered, OutboxItemFailed, LeaseExpired
- Sink'ler: Outbox (aynı transaction, process-başına `sequence` ile sıralı), In-process, OpenTelemetry
- Metrikler: `workflow.activity.dwell_seconds`, `workflow.activity.active_count`, `workflow.stage.dwell_seconds`, `workflow.stage.active_count`, `workflow.sla.breach_total`, `workflow.sla.warning_total`, `workflow.transition.duration_ms`, `workflow.timer.lag_seconds`, `workflow.outbox.pending`, `workflow.outbox.failed`
- Sorgu API: `GetActivityStaysAsync`, `QueryStaysAsync`, `GetStageStaysAsync`, `QueryStageStaysAsync`, `GetOverdueProcessesAsync`, `GetSlaStatusAsync`
- SLA eşikleri timer tablosunu kullanır; durumu değiştirmez, yalnız event üretir (IdleTimeout'tan farkı bu)

### 3.4 Persistence
- Arayüzler: `ISchemeStore` (anahtar `SchemeRef` + `SchemeVersion`), `INamespaceGrantStore`, `IChangePackageStore`, `IReleaseStore`, `IPackageBlobStore`, `IProcessStore`, `ITimerStore`, `IHistoryStore`, `IOutboxStore`, `ICalendarStore`
- Sağlayıcılar: PostgreSQL ve SQL Server (ikisi MVP, ortak EF katmanı + `ISqlDialect`; karar #32), InMemory (test)
- Bir geçiş = tek transaction (instance + parametre + history + stay + timer + outbox)
- Parametreler tek JSON sütunu (`jsonb` / `nvarchar(max)`); `isIndexed` olanlar ayrı tabloda
- `WorkflowRuntime` tablosu: node id, heartbeat, kabul ettiği iş türleri (komut / timer)
- History ve ActivityStay append-only; retention/arşiv `ArchiveStaysOlderThanAsync`

### 3.5 Katmanlar
```
Core          → model, parser/validator, executor, condition seçimi (saf, I/O yok)
Persistence   → store arayüzleri + Postgres + InMemory
Runtime       → instance yaşam döngüsü, komut/timer/SLA yürütme, worker pool, outbox worker
Extensibility → IWorkflowAction, IRuleProvider, IExpressionEvaluator, IWorkflowEventSink, ISubjectResolver
Expressions   → .NCalc, .DynamicExpresso (ayrı paketler)
Host/API      → HTTP API, designer (MVP dışı)
```

---

## 4. Sonraki sürümler

- **v1.1 (MVP'nin hemen ardından, Dalga 10):** Call Activity yaşam döngüsü (SP-03) — stage arkasında ayrı şemadan child süreç; `samples/CreditCheck`. Birleştirme yardımcısı `MergeAssistant` (E-05). Yerleşik `SignalProcess` action'ı (başka sürece komut; alt süreç sinyaliyle birlikte)
- **v2:** node rol ayrımı (sadece komut / sadece timer), yetim recovery politikaları, Subprocess fork/merge (paralel child, SP-04), Localization, PreExecution (simülasyon), çoklu takvim, namespace meta tablosu + `Execute` izni + deny grant'ı, versiyon aralık operatörleri (`^`, `~`) + ön-sürüm etiketi + pasif parent taraması, grant taşıma varsayılanı + takvim versiyonlama + ortam sırası zorlama + `TerminateByContext` + paket içinde tenant eşleme + prod acil düzeltme yolu (`Emergency` izni)
- **v3:** history/stay partitioning, bulk API, HTTP API, Designer, diğer veritabanı sağlayıcıları (MySQL / Oracle / SQLite), istemci SDK'ları
- Tüm kapsamın görev düzeyinde maliyeti: [DEVELOPMENT-SPECS.md §7](DEVELOPMENT-SPECS.md) (MVP ≈ 277, v1.1 ≈ 18.5, v2 ≈ 79, v3 ≈ 185 AG risk payıyla; toplam ≈ 560 AG)

---

## 5. Açık sorular
Format: `- [Görev] soru — önerilen cevap — tarih — durum (bekliyor | uygulandı, onay bekliyor | kapatıldı #karar)`. Protokol: `AGENTS.md §5`.

- [SP-03] Call Activity davranışı MVP'de mi, hemen sonrasında mı? — Model ve validator MVP'de (SP-02), davranış v1.1 (Dalga 10); kritik yol uzamaz, migration kırılmaz — 2026-12-11 — uygulandı, onay bekliyor (#21)
- [O-06] Stage düzeyinde SLA istenir mi? — Evet: activity SLA'sı ile aynı `SlaDefinition`, stage'e ilk girişte kurulur, stage içi geçişte silinmez; `samples/InvoiceApproval` Approval stage'ine 5 wdays/80% eklendi — 2026-12-11 — uygulandı, onay bekliyor (#19)
- [K-18] `samples/InvoiceApproval/scheme.json`'a `stages[]` ve activity `stage` alanları eklendi (kabul testleri için gerekli) — 2026-12-11 — uygulandı, onay bekliyor
- [N-03] Instance açma / komut yürütme (`Execute`) namespace yetkisine girsin mi? — Hayır, MVP'de yalnız tasarım zamanı (katalog); Execute `IRuleProvider`'da kalır, v2'de isteğe bağlı izin — 2026-12-11 — uygulandı, onay bekliyor (#23)
- [N-02] Namespace'ler için ayrı kayıt/meta tablosu gerekir mi? — Hayır, şemaların `namespace` alanından türetilir; `displayName` gibi meta v2 — 2026-12-11 — uygulandı, onay bekliyor (#22)
- [N-01] `samples/InvoiceApproval/scheme.json`'a `"namespace": "finance.invoicing"` eklendi — 2026-12-11 — uygulandı, onay bekliyor
- [V-02] Yeni kaydedilen versiyon aktif mi pasif mi doğsun? — Pasif; aktif yapma ayrı işlem ve etki kontrollü, böylece `1.1.*` kullanan parent denenmemiş versiyonu almaz; ilk versiyon için de böyle — 2026-12-11 — uygulandı, onay bekliyor (#24)
- [V-02] Aktif bir versiyonun üzerine yazma serbest mi? — Evet, ama etki kontrolünden geçer; yeni `schemeId` + eski kayıt `supersededBy`, raporlarda aynı versiyon adı iki tanımı kapsayabilir, `schemeId` ayırt eder — 2026-12-11 — uygulandı, onay bekliyor (#25)
- [V-02] Pasif parent'lar etki taramasına girsin mi? — Hayır; kırıklıkları kendileri aktif yapılırken yakalanır. Pasif parent taraması v2 — 2026-12-11 — uygulandı, onay bekliyor (#25)
- [V-01] `samples/InvoiceApproval/scheme.json`'da `"version": "1.0.0"`, `"isActive": true` — 2026-12-11 — uygulandı, onay bekliyor
- [E-03] Bağlam çözümlemesi override mi birleştirme mi? — Override: pakette desene uyan versiyon varsa yalnız paket adayları; aksi hâlde hotfix (`1.0.9`) aktif `1.1.3` varken `1.*` ile test edilemezdi — 2026-12-17 — uygulandı, onay bekliyor (#27)
- [E-03] Çözülmemiş çakışmada geçiş bağlamı ne yapsın? — Hata (`ReleaseConflictException`); sessizce en yükseği seçmez — 2026-12-17 — uygulandı, onay bekliyor (#28)
- [E-03] Geçiş zip'i kaybeden versiyonları taşısın mı? — Hayır, yalnız etkin öğeler; kaybedenler manifest'te adıyla — 2026-12-17 — uygulandı, onay bekliyor (#28)
- [E-03] İçe alınan versiyonlar aktif mi gelsin? — Pasif; `ApplyActivation` seçeneği kaynaktaki aktifliği uygular — 2026-12-17 — uygulandı, onay bekliyor (#26)
- [E-03] Ortam sırası (test→int→prod) zorlansın mı? — Hayır; `originChain` kaydedilir, `AllowedSourceEnvironments` isteğe bağlı — 2026-12-17 — uygulandı, onay bekliyor (#26)
- [E-01] `EnvironmentName` ve `EnvironmentRole` zorunlu seçenek oldu (R-01 `WorkflowEngineOptions`); yoksa başlangıçta `OptionsValidationException` — 2026-12-17 — uygulandı, onay bekliyor
- [E-03] Entegrasyonda bağlam olsun mu? — Hayır; entegrasyon prod'un aynasıdır, test geçiş aktifleştirilerek yapılır (`EnvironmentRole.Staging`) — 2026-12-24 — uygulandı, onay bekliyor (#29)
- [E-03] Geçiş takvimi nerede yazılır? — Test ortamında (`Development`), API ile uzaktan; geçiş paketleriyle birlikte taşınır — 2026-12-24 — uygulandı, onay bekliyor (#28)
- [E-03] Paket "kapatma" ne demek? — Geliştirme bitti, takvime aday: `Freeze`; otomatik dahil olma yok, `AttachPackagesAsync` açık çağrı — 2026-12-24 — uygulandı, onay bekliyor (#30)
- [E-03] Birleştirme paketi kaynakları hangi durumda olmalı? — `Frozen`; ≥ 2 kaynak, zincirleme serbest — 2026-12-24 — uygulandı, onay bekliyor (#30)
- [E-04] Birleştirme yardımcısı (taban seç, farkları göster, seçerek uygula) MVP'de mi? — `SchemeDiff` + `basedOn` MVP (E-04), yardımcı v1.1 (E-05) — 2026-12-24 — uygulandı, onay bekliyor (#31)
- [P-12] SQL Server hedef sürümü? — 2019+ ve Azure SQL (`nvarchar(max)` + `ISJSON`; 2025 `json` tipi yok) — 2026-12-24 — uygulandı, onay bekliyor (#32)
- [P-11] Birincil geliştirme hedefi hangi DB? — PostgreSQL kalır; SQL Server aynı sözleşme testleriyle eş zamanlı yeşil tutulur, CI'da iki iş — 2026-12-24 — uygulandı, onay bekliyor (#32)
- [A-02] `Microsoft.Extensions.Http` (`IHttpClientFactory`) bağımlılığı yalnız `Actions.Builtin` paketinde — Evet (Microsoft paketi, host zaten kullanıyor) — 2026-12-24 — uygulandı, onay bekliyor (#34)
- [A-01] Yerleşik action parametre doğrulaması nerede? — Core validator değil (DI gerekir), `SchemeCatalog.SaveAsync`'te `SCH031` hata / `SCH032` uyarı — 2026-12-24 — uygulandı, onay bekliyor (#34)
- [R-18] Outbox action ve webhook süreç parametresini nasıl yazar? — `WorkflowRuntime.SetPersistentParameterAsync` / `SetPersistentParametersAsync` API'ye eklendi (optimistic, `Running` iken `false`, `Finalized`/`Terminated` → `ProcessNotMutableException`, `ParametersChanged` event); süreci ilerletme ayrı `ExecuteCommandAsync`; `ActionContext.OutboxItemId` idempotency için — 2026-12-24 — uygulandı, onay bekliyor
- [K-09] `schemas/scheme.schema.json` yazıldı; örnek şema ve `builtin-actions.md` HttpCall örneği doğrulandı, 17 negatif vaka reddedildi — 2026-12-29 — uygulandı, onay bekliyor (#35)
- [K-09] .NET içinde JSON Schema doğrulaması (`JsonSchema.Net` bağımlılığı) gerekli mi? — Hayır: CI'da `scripts/validate-scheme.py` (python + jsonschema) yeterli; host'a şema dosyası NuGet içeriği olarak verilir — 2026-12-29 — açık
- [K-01/K-17] `annotation-localization.md` "localizedName command/activity üzerinde" diyor; `ActivityDefinition` record'unda alan yok, örnek şemada da yok — önerilen: activity'de `localizedName` olmasın, `localization.states` yeterli; metni düzelt — 2026-12-29 — açık
- [R-12] `RetryPolicy(maxAttempts, backoff, initialDelay)` alanları yalnız örnekte; `backoff` değer kümesi tanımsız — önerilen: `exponential | linear | fixed`, varsayılan `exponential`, üst sınır `maxDelay` — 2026-12-29 — açık (şemada şimdilik yalnız `exponential`)
- [W0-04] `Microsoft.CodeAnalysis.BannedApiAnalyzers` + `BannedSymbols.txt` eklensin mi (yeni bağımlılık, yalnız derleme zamanı)? — Evet; alternatif mimari testinde IL taraması — 2026-12-24 — bekliyor
- [E-03] Prod'a acil düzeltme yolu (geçişsiz tek paket import + aktifleştirme) olsun mu? — Önerilen: v2'de ayrı `Emergency` izniyle; MVP'de her şey test → int → prod zincirinden geçer — 2026-12-24 — bekliyor

---

## 6. Sonraki adım
§8 Dalga 0: solution iskeleti + K-00 + K-01/K-02/K-05/K-06/K-07/K-08 (hepsi paralel yapılabilir).

---

## 7. Dosyalar
- `AGENTS.md` — görev alan herkesin giriş noktası: okuma sırası, görev seçme/sahiplenme, bitirme, soru protokolü
- `README.md` — bu dosya
- `schemas/scheme.schema.json` — şema JSON biçiminin bağlayıcı tanımı (karar #35); `scripts/validate-scheme.py` örnek şemayı doğrular
- `samples/InvoiceApproval/scheme.json` + `README.md` — kabul testlerinin ortak örnek şeması ve kapsadığı özellikler
- `PROJECT-STRUCTURE.md` — solution yapısı, teknik kurallar, görev şablonu, isimlendirme
- `SCOPE-CANVAS.md` — kapsam tuvali, epic haritası (EP-01…EP-15), harcanan / kalan efor, kilometre taşları; yönetim özeti, görev kaynağı değil
- `GAP-ANALYSIS.md` — tasarım eksikleri çalışma listesi (A: MVP boşlukları, B: çok sunucu riskleri, C: süreç); **Dalga 0 başlamadan C3, P-00 claim edilmeden A1–A5, B1, B4 kapanmalı**
- `concepts/README.md` — kavram dizini; her kavram kendi dosyasında, sonunda **Görevler** bölümü:
  - `concepts/scheme.md`, `namespace.md`, `versioning.md`, `change-package.md`, `stage.md`, `activity.md`, `transition.md`, `command.md`, `parameter.md`, `condition.md`, `actor-rule.md`, `action.md`, `builtin-actions.md`, `timer.md`, `work-calendar.md`, `sla.md`, `process-instance.md`, `workflow-runtime.md`, `persistence.md`, `observability.md`, `expression.md`, `tenant.md`, `subprocess.md`, `annotation-localization.md`
- `team-overview.html` — ekip için paylaşılabilir özet sayfa (bu dokümanlara yönlendirir)

---

## 8. Yapım planı — sıra ve paralellik

Kural: bir görev, **Girdi** satırındaki görevler bitmeden başlamaz. İlerleme sütunu ve görev işaretleri `PROJECT-STRUCTURE.md §Görev durumu takibi` kuralına göre her PR'da güncellenir; güncel tablo için `scripts/task-status.sh`. Aynı dalgadaki görevler birbirinden bağımsızdır, paralel yapılır. Görevin tam tanımı ilgili kavram dosyasının "Görevler" bölümünde; burada yalnız sıra var.

| Dalga | Görevler (paralel) | Dosya | Çıktı / kilometre taşı | İlerleme |
|---|---|---|---|---|
| **0 — iskelet** | W0-01 Solution · W0-02 CI · W0-03 task-status.sh · W0-04 Stil ve mimari kilitleri (tanımlar aşağıda) | — | `dotnet build` yeşil; stil ihlali derlemeyi düşürür; mimari testleri koşar | 0/4 |
| **1 — temel tipler** | K-00 WorkDuration · K-01 Activity · K-02 Transition · K-05 Command · K-06 Parameter+ParameterBag · K-07 Actor · K-08 Timer · K-18 Stage · N-01 Namespace/SchemeRef · V-01 SchemeVersion/VersionPattern · O-03 Meter | timer, activity, transition, command, parameter, actor-rule, stage, namespace, versioning, observability | Tüm model record'ları; hepsi bağımsız, 11 kişi paralel çalışabilir. **K-00 altın görevdir:** önce o biter, tek inceleyiciden geçer, `PATTERNS.md` gerçek koduyla güncellenir; diğerleri onu kopyalar | 0/11 |
| **2 — şema** | K-04 SchemeDefinition · K-16 WorkCalendar · K-17 Annotation/Localization | scheme, work-calendar, annotation-localization | K-04 yalnız dalga 1'e bağlı; K-16 yalnız K-00'a | 0/3 |
| **3 — parse & arayüzler** | K-09 JSON parser · K-12 Extensibility arayüzleri · P-00 Persistence.Abstractions · SP-01 Subprocess fork alanları · N-02 Grant modeli + `INamespaceGrantStore` · E-01 ChangePackage/Release modeli + store'lar · E-02 Paket formatı (zip) | scheme, condition, persistence, subprocess, namespace, change-package | `samples/InvoiceApproval/scheme.json` parse edilir; tüm arayüzler derlenir; zip round-trip | 0/7 |
| **4 — çekirdek yürütme** | K-10 Validator · K-13 RestrictionEvaluator · K-14 ConditionPipeline · K-15 TimerDueCalculator · P-10 InMemory · X-01 NCalc · X-02 DynamicExpresso · E-04 SchemeDiff + `basedOn` · **P-11 EF ortak katman + PostgreSQL (başlar, dalga 6'ya kadar sürer)** | scheme, transition, condition, timer, persistence, expression, change-package | Core birim testleri tamam; InMemory sözleşme testleri yeşil; iki versiyon arası fark okunur | 0/9 |
| **5 — selector & runtime iskeleti** | K-11 TransitionSelector · R-01 Runtime iskeleti/pool/heartbeat · R-02 ProcessInstance · R-10 Rule provider'lar · R-13 CalendarResolver · R-14 Evaluator resolver · O-02 Event sink'ler · T-01 TenantId taşıma · SP-02 Call Activity modeli+validator · N-03 SchemeCatalog + NamespaceAuthorizer · P-12 SQL Server sağlayıcı | transition, workflow-runtime, process-instance, actor-rule, work-calendar, expression, observability, tenant, subprocess, namespace, persistence | Henüz geçiş yok; her parça ayrı test edilir; sözleşme testleri SQL Server'da da yeşil | 0/11 |
| **6 — geçiş motoru** | **R-03 TransitionExecutor** (kritik yol) + ona bağlı olarak aynı dalgada yazılan: R-11 ActionRunner · O-01 StayWriter · R-15 StatusResolver · O-06 Stage gözlemlenebilirliği · V-02 SchemeResolver + ImpactChecker + katalog akışları | workflow-runtime, action, observability, process-instance, stage, versioning | **İlk uçtan uca geçiş:** `CreateInstance` → `ExecuteCommand` → `Idled`; auto zincir çalışır; stage event'leri üretilir; save-as / aktif-pasif / etki raporu InMemory'de çalışır | 0/6 |
| **7 — komut yüzeyi & arka plan** | R-08 GetAvailableCommands · R-09 ExecuteCommand · R-04 TimerWorker · R-12 OutboxWorker · R-06 ExceptionHandler · O-04 SlaScheduler · E-03 ChangePackageService (bağlam, export/import, geçiş, toplu aktifleştirme) · A-01 Şablon + SetParameter + Log + SCH031/032 · A-02 HttpCall · A-03 PublishEvent | command, timer, action, activity, sla, change-package, builtin-actions | Timer ateşler, outbox action çalışır, SLA event üretir; iki InMemory "ortam" arasında paket taşınır ve bağlamla çalışır; `CreditCheck` sıfır kodla dış servis çağırır | 0/10 |
| **8 — tamamlayıcılar** | R-05 Lease expiry · R-07 Timeout'lar · R-16 SetState/Resume · R-17 Scheme göçü · O-05 Sorgu API · R-18 Runtime fasadı | workflow-runtime, activity, process-instance, observability | API yüzeyi tamam | 0/6 |
| **9 — doğrulama** | S-01 Scenarios test altyapısı (JSON şema + komut dizisi → beklenen state, data-driven) · S-02 `InvoiceApproval` tam senaryo seti · S-03 Postgres + SQL Server entegrasyon (Testcontainers, iki sağlayıcı aynı senaryo seti) · S-04 2-node simülasyon (aynı DB, iki runtime, timer/outbox çift çalışmıyor) · S-05 yük testi (10k instance, timer lag) · `samples/InvoiceApproval` host | — | **MVP tamam** | 0/5 |
| **10 — v1.1 (MVP sonrası)** | SP-03 Call Activity yaşam döngüsü (`samples/CreditCheck`, `InvoiceApproval/scheme.v2.json`) · E-05 MergeAssistant (birleştirme önizle/seç/uygula) · A-04 SignalProcess | subprocess, change-package, builtin-actions | Stage arkasında ayrı şemadan child süreç uçtan uca; birleştirme paketinde bekleyen şema yardımcıyla birleşir; süreçler arası komut | 0/3 |

### Kritik yol
K-00 → K-01/K-02 → K-04 → K-09/K-12 → P-00 → P-10 → K-11 → R-02 → **R-03** → R-09 → R-04 → S-02. Bu zincirdeki gecikme MVP'yi geciktirir; diğer her şey bunun etrafına paralel yerleşir. Stage (K-18, O-06), Call Activity modeli (SP-02) ve Namespace (N-01…N-03) kritik yola girmez; R-03 stage yazıcısını arayüz üzerinden çağırır. Tek dikkat: N-01'in `SchemeRef`'i ve V-01'in `SchemeVersion`'ı P-00'daki `ISchemeStore` imzalarına ve K-04'e girer, bu yüzden N-01 ve V-01 Dalga 1'de bitmeli. V-02 (`SchemeResolver`) R-17/R-18'in (Dalga 8) girdisidir; Dalga 6'da R-03'e paralel yazılır. E-01'in `ContextKind/ContextNumber` alanları `ProcessInstanceRecord`'a (P-00) girer, bu yüzden E-01 P-00 ile aynı dalgada ve aynı PR'da koordine edilir; E-03 O-05'in (Dalga 8) `ListByContextAsync` gövdesini sağlar, O-05 delegasyonu yazar.

### Paralellik özeti
- Dalga 1: 11 bağımsız görev.
- Dalga 3: 7 görev; E-01 ve P-00 kayıt tipini paylaşır, diğerleri bağımsız.
- Dalga 4: 8 bağımsız görev + Postgres uzun süreli.
- Dalga 5: 11 bağımsız görev (P-12 yalnız P-11'in ortak katmanını bekler).
- R-03 tek kişilik; dalga 6'da diğer dördü ona yardımcı parçaları hazırlar, V-02 bağımsız ilerler.
- EF ortak katman + Postgres (P-11) dalga 4'te başlar, sözleşme testleri InMemory ile aynı olduğu için Runtime geliştirmesi InMemory üzerinde ilerler; SQL Server (P-12) ortak katman bitince dalga 5'te başlar; ikisinin dalga 9'dan önce yetişmesi yeterli.

### Dalga 0 — görev tanımı (başka dosyası yok)
**[ ] W0-01 · Solution iskeleti**
- **Girdi:** yok.
- **Çıktı:** `WorkflowEngine.sln`, `PROJECT-STRUCTURE.md`'deki her proje için `.csproj` (boş, derlenir), `Directory.Build.props` (net10.0, LangVersion 14, Nullable, ImplicitUsings, TreatWarningsAsErrors, `<IsPackable>` yalnız `src/`), `Directory.Packages.props` (Central Package Management; Teknoloji yığını tablosundaki paketler sürümleriyle), `.editorconfig`, `.gitignore`, `global.json`.
- **Adımlar:** proje referansları Katman bağımlılıkları şemasına göre (Core hiçbir şeye referans vermez; test projeleri ilgili src'ye); `tests/` xUnit + FluentAssertions + NSubstitute; `tests/WorkflowEngine.PostgreSql.Tests` Testcontainers.PostgreSql; `samples/InvoiceApproval` console host `Microsoft.Extensions.Hosting`.
- **Kabul testi:** `dotnet build -warnaserror` ve `dotnet test` (0 test) yeşil; her projede bir `AssemblyMarker` sınıfı.

**[ ] W0-02 · CI**
- **Çıktı:** `.github/workflows/ci.yml` — build, test, Postgres servis container'ı (Testcontainers Docker gerektirir), `scripts/task-status.sh --check`, `python scripts/validate-scheme.py` (JSON Schema, karar #35).
- **Kabul testi:** PR'da workflow yeşil.

**[ ] W0-03 · scripts/task-status.sh**
- **Çıktı:** `scripts/task-status.sh` (bash + awk/grep; harici bağımlılık yok).
- **Adımlar:** `concepts/*.md` ve `README.md`'deki `### [x|~| |!] <ID>` başlıklarını tara; ID → dalga eşlemesi için `README.md §8` tablosundaki ID listesini oku; `concepts/README.md` Görevler sütununu ve `README.md §8` İlerleme sütununu yeniden yaz; `--check` modunda dosyaları değiştirmeden fark varsa çıkış kodu 1; `--summary` konsola dalga bazlı tablo.
- **Ek (GAP-ANALYSIS kapısı):** `GAP-ANALYSIS.md` tablolarını okur; "Son karar noktası" sütunundaki görev `[~]` ise ve satır `Açık`/`Tartışılıyor` ise uyarı basar; `--check` modunda hata.
- **Kabul testi:** bir başlığı `[x]` yapıp çalıştır → iki tabloda da yansır; `--check` temiz repoda 0, kirli repoda 1.

**[ ] W0-04 · Stil ve mimari kilitleri**
- **Girdi:** W0-01.
- **Çıktı:** `.editorconfig` (genişletilmiş), `Directory.Build.props` ayarları, `src/GlobalUsings.cs`, `tests/WorkflowEngine.Architecture.Tests/*`, `.github/workflows/ci.yml`'e format ve mimari adımları, `.githooks/pre-commit`.
- **Adımlar:**
  1. `Directory.Build.props`: `EnforceCodeStyleInBuild=true`, `AnalysisLevel=latest-all`, `AnalysisMode=All`, `GenerateDocumentationFile=true` (public API için CS1591 açık, `internal`'da yok), `TreatWarningsAsErrors=true`. `.editorconfig`: tüm `dotnet_*`/`csharp_*` stil kuralları `error`; `PATTERNS.md §0` maddelerinin karşılığı olan IDE kuralları (file-scoped namespace, `using` sırası, braces, `var` tercihi, ifade gövdesi, erişim belirteci zorunlu, `readonly` alan, `this.` yok, `_camelCase` alan adı, PascalCase sabit) açıkça yazılır; bilinçli kapatılanlar (`CA2007`, `CA1848` LoggerMessage zaten zorunlu olduğu için gereksiz değil → açık) yorumla gerekçeli.
  2. `GlobalUsings.cs` her `src/` projesine `Directory.Build.props` üzerinden `<Compile Include>` ile: `System`, `System.Collections.Generic`, `System.Collections.Immutable`, `System.Linq`, `System.Threading`, `System.Threading.Tasks`; `tests/` için ek `Xunit`, `FluentAssertions`.
  3. `tests/WorkflowEngine.Architecture.Tests` (xUnit + reflection, ek kütüphane yok), her kural bir test: katman bağımlılıkları (`Core` → hiçbir `WorkflowEngine.*`; `Persistence.EntityFramework` → sağlayıcı paketi yok; `Runtime` → `Persistence.Abstractions` yalnız), public tipler `sealed`/`abstract`/`static`/`interface`, async metot `Async` eki ve son parametre `CancellationToken`, public imzada `List<T>`/`Dictionary<,>` yok, `WorkflowException` türevleri `sealed` ve adı `Exception` ile biter, enum değerleri açıkça numaralı (`= 0`), `ISqlDialect` dışında `SqlQuery`/`ExecuteSql` çağrısı yok (IL tarama: `Microsoft.EntityFrameworkCore.RelationalDatabaseFacadeExtensions` referansı yalnız iki yardımcı metotta), options sınıfları dışında public setter yok. Boş solution'da hepsi geçer; her dalga yeni assembly'leri otomatik kapsar (`WorkflowEngine.*.dll` taraması).
  4. CI'ya adımlar: `dotnet format --verify-no-changes --severity error`, `dotnet test tests/WorkflowEngine.Architecture.Tests`. `.githooks/pre-commit` aynı format komutunu çalıştırır; `git config core.hooksPath .githooks` README'de kurulum satırı.
  5. Yasaklı API'ler: `Microsoft.CodeAnalysis.BannedApiAnalyzers` + `BannedSymbols.txt` (`DateTimeOffset.UtcNow`, `DateTime.Now/UtcNow`, `Task.Result`, `Task.Wait`, `Thread.Sleep`, `Stopwatch.StartNew`, `Guid.NewGuid` Runtime dışı, `Newtonsoft.Json`). Bağımlılık kararı §5'te; onaylanmazsa aynı liste mimari testinde IL taramasıyla.
- **Kabul testi:** stil ihlali içeren örnek dosya (`this.`, blok namespace, `DateTimeOffset.UtcNow`) derlemeyi düşürür; `dotnet format --verify-no-changes` kirli dosyada 1 döner; mimari testleri boş solution'da yeşil, `Core`'a `Runtime` referansı eklenince kırmızı; sahte `public List<T> Foo()` imzası kırmızı.

### Dalga 9 — Scenarios görev tanımları (başka dosyası yok)
- **[ ] S-01** `tests/WorkflowEngine.Scenarios/ScenarioRunner.cs`: `scenario.json` = `{ scheme: "path", steps: [ { create: {params} } | { command: "Approve", identity: "u1", params: {} } | { advanceTime: "2 wdays" } | { runTimers: true } | { runOutbox: true } | { expect: { activity, state, status, parameters: {}, events: [types], stays: [{activity, visitNo, closed}] } } ] }`. `FakeTimeProvider`, InMemory store, `InProcessEventSink`. xUnit `Theory` ile `Scenarios/**/*.json` otomatik keşif.
- **[ ] S-02** `InvoiceApproval` için en az 12 senaryo: mutlu yol, otherwise dalı, yetkisiz komut, timer kaçışı, SLA uyarı+breach+recover, condition exception → Error, SetState ile kurtarma, outbox retry → failed, scheme göçü, eşzamanlı komut, Resume, PreventExecution.
- **[ ] S-03** Aynı senaryolar `PostgreSqlFixture` ile (Testcontainers); yalnız store değişir.
- **[ ] S-04** İki `WorkflowRuntime` aynı Postgres'e; 200 timer; toplam ateşlenme = 200; outbox item'lar bir kez.
- **[ ] S-05** 10k instance oluştur, 10k timer due; `timer.lag_seconds` p95 < 5 s (`BatchSize=200`, 4 node simülasyonu); rapor README'ye.
