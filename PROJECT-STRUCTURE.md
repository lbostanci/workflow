# Proje Yapısı ve Ortak Kurallar

> Her kavramın görev listesi bu dosyaya dayanır. Bir görevi yapmaya başlamadan önce burayı bir kez oku.

## Solution yapısı
```
WorkflowEngine.sln
src/
  WorkflowEngine.Core/                 # model, parser/validator, executor — I/O yok
    Model/                             # SchemeDefinition, ActivityDefinition, TransitionDefinition, ...
    Parsing/                           # JSON → model, SchemeValidator
    Execution/                         # TransitionSelector, ConditionEvaluatorPipeline, RestrictionEvaluator
    Abstractions/                      # IWorkflowAction, IWorkflowCondition, IRuleProvider, IExpressionEvaluator, IWorkflowEventSink, IWorkCalendar, ISubjectResolver
    Time/                              # DurationParser ("2 wdays"), WorkCalendar
    Transfer/                          # PackageManifest, PackageWriter/Reader (zip; System.IO.Compression)
    Diff/                              # SchemeDiff, DiffEntry, ThreeWay (öğe düzeyinde fark, saf)
  WorkflowEngine.Persistence.Abstractions/   # ISchemeStore, INamespaceGrantStore, IChangePackageStore, IReleaseStore, IPackageBlobStore, IProcessStore, ITimerStore, IHistoryStore, IOutboxStore, ICalendarStore, IRuntimeNodeStore, IUnitOfWork
  WorkflowEngine.Persistence.InMemory/
  WorkflowEngine.Persistence.EntityFramework/  # EF Core 10 ortak katman: WorkflowDbContext, Entities/, Configurations/, Stores/ (LINQ), ISqlDialect, EfUnitOfWork — sağlayıcı paketi referansı yok
  WorkflowEngine.Persistence.PostgreSql/     # Npgsql; PostgreSqlDialect, Migrations/, AddPostgreSqlPersistence
  WorkflowEngine.Persistence.SqlServer/      # Microsoft.EntityFrameworkCore.SqlServer; SqlServerDialect, Migrations/, AddSqlServerPersistence
  WorkflowEngine.Runtime/              # WorkflowRuntime, TransitionExecutor, TimerWorker, SlaScheduler, OutboxWorker, HeartbeatService, DI extensions
    Subprocess/                        # CallActivityStarter, SubprocessSignalHandler (v1.1)
    Catalog/                           # SchemeCatalog, NamespaceAuthorizer (tasarım zamanı yetkisi), SchemeResolver, ImpactChecker (versiyon çözümleme, etki kontrolü)
    Transfer/                          # ChangePackageService, ContextResolver, ReleaseConflictDetector, ImportPlanner (paket, bağlam, geçiş takvimi, export/import); MergeAssistant (v1.1)
  WorkflowEngine.Observability/        # ActivityStay + StageStay yazımı, event sink'ler, OTel metrikleri, sorgu API
  WorkflowEngine.Expressions.NCalc/
  WorkflowEngine.Expressions.DynamicExpresso/
  WorkflowEngine.Actions.Builtin/      # SetParameter, HttpCall, PublishEvent, Log; JsonParameterSchema; Microsoft.Extensions.Http yalnız burada
tests/
  WorkflowEngine.Core.Tests/           # saf birim testleri
  WorkflowEngine.Runtime.Tests/        # InMemory store ile senaryo testleri
  WorkflowEngine.PostgreSql.Tests/     # Testcontainers ile entegrasyon
  WorkflowEngine.Scenarios/            # JSON şema + komut dizisi → beklenen state (data-driven)
  WorkflowEngine.Architecture.Tests/   # reflection tabanlı kural testleri: katman bağımlılığı, sealed, Async/ct, ham SQL yalnız ISqlDialect (W0-04)
  WorkflowEngine.SqlServer.Tests/      # Testcontainers MsSql ile aynı sözleşme testleri (P-12)
schemas/
  scheme.schema.json                   # şema JSON sözleşmesi (karar #35); K-09 ile senkron
scripts/
  validate-scheme.py                   # JSON Schema doğrulama (CI); task-status.sh W0-03
samples/
  InvoiceApproval/                     # concepts/scheme.md'deki örnek şema + minimal host
```

## Teknik kurallar
- .NET 10 LTS, `net10.0`. C# 14, `nullable` ve `implicit usings` açık, `TreatWarningsAsErrors`.
- Public tipler `sealed record` (model) veya `sealed class`. Mutable model yok; şema yüklendikten sonra değişmez.
- JSON: `System.Text.Json`, `camelCase`, enum'lar string (`JsonStringEnumConverter`), bilinmeyen alanlar **hata** (`UnmappedMemberHandling.Disallow`).
- Zaman: her yerde `DateTimeOffset`, DB'de UTC. `TimeProvider` enjekte edilir; `DateTimeOffset.UtcNow` doğrudan çağrılmaz.
- Id'ler: `Guid.CreateVersion7()` (zaman sıralı; index dostu).
- Veri erişimi: EF Core 10, sağlayıcıdan bağımsız ortak katman. LINQ varsayılan; `SKIP LOCKED`, `RETURNING`, `ON CONFLICT`, `percentile_cont` gibi yapılar **yalnız `ISqlDialect`** metotlarında, `SqlQuery<T>` / `ExecuteSqlAsync` ile ham SQL (interpolated-string parametreleme). EF entity'leri Abstractions record'larından ayrıdır; store eşler. Okuma yolunda `AsNoTracking()`.
- Süreler: şemada string (`"2 wdays"`, `"30 s"`, `"1 d 3 h"`, `"3600000"` ms), modelde `WorkDuration` record. Parser `Core/Time/DurationParser`.
- Async: tüm I/O `Task`, her imzada `CancellationToken ct` son parametre. `ConfigureAwait` kullanılmaz (kütüphane ama ASP.NET Core bağlamı yok).
- DI: `Microsoft.Extensions.DependencyInjection.Abstractions`. Action/Condition/Rule/Evaluator sınıfları container'dan `IServiceProvider.GetRequiredKeyedService` ile ad üzerinden çözülür (keyed services).
- Hatalar: `WorkflowException` tabanı; alt tipler `SchemeValidationException`, `ConcurrencyException`, `ProcessNotMutableException`, `CommandNotAvailableException`, `ActivityNotFoundException`, `SchemeNotFoundException`, `ExpressionException`, `NamespaceAccessDeniedException`, `InvalidNamespacePatternException`, `InvalidVersionPatternException`, `SchemeResolutionException`, `SchemeVersionExistsException`, `SchemeImpactException`, `PackageFormatException`, `TemplateParameterMissingException`, `ActionParameterException`, `HttpCallFailedException` (`IsRetryable`), `EnvironmentRoleException`, `ChangePackageFrozenException`, `ChangePackageStaleException`, `ChangeNumberConflictException`, `ChangeContextClosedException`, `PackageInReleaseException`, `PendingMergesException`, `SourceNotFrozenException`, `AlreadyMergedException`, `ReleaseConflictException`, `ReleaseCutoffException`, `ReleaseClosedException`, `ImportConflictException`.
- Loglama: `Microsoft.Extensions.Logging`, `LoggerMessage` source generator. Mesajlarda daima `ProcessId`, `SchemeCode`.
- Metrik: `System.Diagnostics.Metrics`, meter adı `WorkflowEngine`.
- Stil ve mimari **makineyle zorlanır** (karar #33, W0-04): `.editorconfig` kuralları `error`, `EnforceCodeStyleInBuild`, `AnalysisMode=All`, CI'da `dotnet format --verify-no-changes`, `tests/WorkflowEngine.Architecture.Tests`. Yazım deseni `PATTERNS.md`'den kopyalanır. Dil: kod/log/exception İngilizce, `//` yorum Türkçe ve yalnız "neden"; XML doc yalnız public API.
- Test: xUnit + FluentAssertions + NSubstitute. Postgres için Testcontainers. Her görevde "Kabul testi" bölümündeki testler yazılmadan görev bitmez.

## Teknoloji yığını

| Alan | Seçim | Not |
|---|---|---|
| Platform | .NET 10 LTS, C# 14 | NuGet paketleri; ayrı servis yok |
| JSON | `System.Text.Json` | şema, parametre `jsonb`, event payload |
| Model | `System.Collections.Immutable`, `FrozenDictionary` | değişmez şema |
| DI | `Microsoft.Extensions.DependencyInjection.Abstractions` | keyed services ile ad → implementasyon |
| Hosting | `Microsoft.Extensions.Hosting.Abstractions` | `BackgroundService` worker'lar |
| HTTP istemci | `Microsoft.Extensions.Http` (`IHttpClientFactory`) | yalnız `Actions.Builtin` (`HttpCall`); adlı istemciler host'ta tanımlanır (karar #34) |
| Loglama | `Microsoft.Extensions.Logging.Abstractions` | `LoggerMessage` source generator |
| Eşzamanlılık | `System.Threading.Channels` | bounded worker pool |
| Telemetri | `System.Diagnostics.Metrics`, `ActivitySource` | OTel uyumlu; exporter uygulamanın |
| Zaman | `TimeProvider` | testte `Microsoft.Extensions.TimeProvider.Testing` |
| Veritabanı | PostgreSQL 14+ **ve** SQL Server 2019+ / Azure SQL | ikisi MVP; Postgres birincil geliştirme hedefi; sağlayıcı değiştirilebilir (karar #32) |
| ORM | **EF Core 10** + `EFCore.NamingConventions` (ortak); `Npgsql.EntityFrameworkCore.PostgreSQL`, `Microsoft.EntityFrameworkCore.SqlServer` (sağlayıcı paketleri) | migrations sağlayıcı başına; ham SQL yalnız `ISqlDialect` |
| Expression | `NCalc`, `DynamicExpresso.Core` | ayrı paketler, izin listesi |
| Test | xUnit, FluentAssertions, NSubstitute, Testcontainers (`PostgreSql`, `MsSql`) | sözleşme testleri InMemory + Postgres + SQL Server |
| Kod kalitesi | .NET SDK analyzer'ları (`AnalysisMode=All`), `dotnet format`, reflection mimari testleri; `Microsoft.CodeAnalysis.BannedApiAnalyzers` (§5 bekliyor) | ek NuGet yok; yasaklı API listesi onaylanmazsa IL taramasıyla |
| **Kullanılmayan** | Dapper, MediatR, MassTransit, Hangfire, Roslyn scripting, Redis | kendi outbox/worker; koordinasyon DB üzerinden |
| v3 | ASP.NET Core Minimal API, MySQL / Oracle / SQLite sağlayıcıları (yalnız `ISqlDialect` + migration), React designer | |

## Katman bağımlılıkları (tek yönlü)
```
Expressions.* ─┐
Observability ─┼─► Runtime ─► Persistence.Abstractions ─► Core
Persistence.* ─┘                                            ▲
                                                 Core hiçbir şeye bağımlı değil
```

## Görev şablonu (her kavram dosyasında)
Her görev şu başlıkları içerir: **Girdi** (hangi dosyalar/arayüzler hazır olmalı), **Çıktı** (hangi tipler/dosyalar üretilir), **Adımlar**, **Kabul testi**. Görev kimliği `K-nn` (Core), `P-nn` (Persistence), `R-nn` (Runtime), `O-nn` (Observability), `X-nn` (Expressions), `T-nn` (Tenant), `SP-nn` (Subprocess), `N-nn` (Namespace), `V-nn` (Versioning), `E-nn` (Change Package / Export-Import), `A-nn` (Builtin Actions), `S-nn` (Scenarios) — README karar #14.

## Görev durumu takibi (zorunlu)

Her görev başlığı bir durum işareti taşır:

| İşaret | Anlam |
|---|---|
| `[ ]` | Başlanmadı |
| `[~]` | Devam ediyor — yanına kim ve ne zaman başladı: `[~] @ad 2026-11-05` |
| `[x]` | Tamamlandı — yanına tarih ve PR/commit: `[x] 2026-11-07 #42` |
| `[!]` | Bloke — yanına sebep |

Örnek: `### [~] K-04 · SchemeDefinition modeli — @lb 2026-11-05`

Kurallar:
1. Göreve başlarken **ilk commit** o kavram dosyasındaki başlığı `[~]` yapar. Aynı dalgada paralel çalışanlar kimin neyi aldığını buradan görür.
2. Kabul testi yeşil olup PR merge edildiğinde **aynı PR içinde** başlık `[x]` yapılır; görevin Çıktı'sında sapma varsa (dosya adı, imza) Adımlar/Çıktı metni gerçeğe göre düzeltilir. Doküman kodu yansıtır, planı değil.
3. Görevle ilgili bir tasarım kararı değiştiyse `README.md §2` karar günlüğüne satır eklenir ve kavram dosyasının ilgili bölümü güncellenir.
4. `README.md §8` tablosundaki dalga satırında ilerleme yazılır: `3/8 tamam`. Dalga bittiğinde satır **kalın** yapılır ve "Durum" satırı (§1) güncellenir.
5. `concepts/README.md` dizinindeki Görevler sütunu da aynı işaretleri taşır; bu dizin "neredeyiz" sorusunun tek bakışta cevabıdır.
6. Bu güncellemeler PR review'de kontrol edilir; doküman güncellenmemiş PR merge edilmez.
7. Bir şey otomatik güncellenmez; `scripts/task-status.sh` (Dalga 0'da yazılır) `concepts/*.md` içindeki işaretleri tarayıp özet tablo basar ve `concepts/README.md` + `README.md §8` ilerleme sayılarını yeniden üretir. Her PR öncesi çalıştırılır; CI'da fark varsa build kırılır.

## İsimlendirme
- Tipler İngilizce, referans terminolojisi: `SchemeDefinition`, `SchemeRef`, `SchemeVersion`, `VersionPattern`, `NamespacePattern`, `NamespaceGrant`, `WorkflowPrincipal`, `ImpactReport`, `ChangePackage`, `ChangeItem`, `Release`, `ChangeContext`, `PackageManifest`, `SchemeDiff`, `DiffEntry`, `ParameterTemplate`, `JsonParameterSchema`, `HttpCallParameters`, `StageDefinition`, `ActivityDefinition`, `TransitionDefinition`, `CommandDefinition`, `ParameterDefinition`, `ActorDefinition`, `TimerDefinition`, `SubprocessDefinition`, `ProcessInstance`, `WorkflowRuntime`.
- Enum'lar: `ProcessStatus`, `TriggerType`, `TransitionClassifier`, `ConditionType`, `ConcatenationType`, `RestrictionType`, `ParameterPurpose`, `TimerType`, `ActionMode`, `ExceptionHandlerType`, `SubprocessEvent`, `ParentExitPolicy`, `SchemeVisibility`, `NamespacePermission` (flags), `SubjectType`, `ImpactSeverity`, `PackageStatus`, `ReleaseStatus`, `PackageOrigin`, `ChangeItemKind`, `ContextKind`, `EnvironmentRole`, `DiffOp`.
- Tablolar `workflow_*` ön ekiyle, snake_case sütunlar her sağlayıcıda (`EFCore.NamingConventions`); sağlayıcıya özgü tip adları yalnız `ISqlDialect.ConfigureTypes`'ta.
