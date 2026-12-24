# Persistence (Kalıcılık)

## Tanım
Şema, instance, parametre, geçmiş, timer, outbox ve takvim kayıtlarının saklanması. Tüm durum DB'de; motor stateless.

## Referans ne yapıyor
- `IPersistenceProvider` tek büyük arayüz; SQL Server, PostgreSQL, MySQL, Oracle, SQLite, MongoDB.
- Tablolar: `WorkflowScheme`, `WorkflowProcessScheme`, `WorkflowProcessInstance`, `WorkflowProcessInstancePersistence` (parametre/satır), `WorkflowProcessTransitionHistory`, `WorkflowProcessTimer`, `WorkflowInbox`, `WorkflowOutbox`, `WorkflowGlobalParameter`, `WorkflowRuntime`, `WorkflowSync`.
- Database versioning (otomatik şema güncelleme).

## Biz ne yapıyoruz
- Sorumluluğa göre bölünmüş arayüzler; sağlayıcı hepsini implement eder.
- **Sağlayıcı değiştirilebilir** (karar #32): MVP'de PostgreSQL **ve** SQL Server, `InMemory` testler için. Üç katman: `Persistence.Abstractions` (arayüzler, sağlayıcıdan habersiz) → `Persistence.EntityFramework` (ortak `WorkflowDbContext`, entity konfigürasyonları, LINQ store'lar) → `Persistence.PostgreSql` / `Persistence.SqlServer` (yalnız `ISqlDialect`, tip eşlemesi, migration assembly'si, `UseXxx()`). Sözleşme testleri üç hedefte de koşar; bir sağlayıcı diğerinden geri kalmaz.
- Sağlayıcıya özgü SQL yalnız `ISqlDialect`'in beş metodunda (claim, upsert-sequence, yüzdelik); başka yerde ham SQL **yasak**. Sağlayıcıya özgü tip (Postgres array/enum, `jsonb` içi index, SQL Server `hierarchyid` vb.) kullanılmaz. Saat her zaman `TimeProvider`'dan parametre olarak gelir, `now()`/`GETUTCDATE()` yok.
- Bir geçiş = tek transaction; `IUnitOfWork` ile store'lar aynı transaction'ı paylaşır.
- Parametreler tek JSON sütunu (`jsonb` / `nvarchar(max)`); `isIndexed` olanlar ayrı tablo.
- Migration: EF Core migration'ları sağlayıcı başına ayrı assembly'de, `MigrateAsync()` startup'ta.

## Arayüzler
```csharp
ISchemeStore      // Save, GetById, GetByRef, ListVersions, FindReferrers, ListHeaders, SetActive, Supersede, DropUnused — anahtar SchemeRef(namespace, code) + SchemeVersion
IChangePackageStore / IReleaseStore / IPackageBlobStore   // değişiklik paketi, geçiş, export/import geçmişi, zip blob (change-package.md)
INamespaceGrantStore // Add, Remove, ListForSubjects, ListByPattern — tasarım zamanı yetkisi (namespace.md)
IProcessStore     // Create, Get, UpdateWithVersion, AcquireLease, ReleaseLease, FindExpiredLeases, Query
IHistoryStore     // AppendTransition, AppendStay, CloseStay, GetStays, QueryStays, Archive
ITimerStore       // Register, ClaimDue(batch), Complete, Reschedule, DeleteByProcess
IOutboxStore      // Enqueue, ClaimDue(batch), MarkDone, MarkFailed, Pending/Failed counts
ICalendarStore    // Get, Save, List
IRuntimeNodeStore // Heartbeat, ListActive, Remove
IUnitOfWork       // Begin, Commit, Rollback — tüm store'lar aynı transaction'da
```

## Tablolar
| Tablo | İçerik | Not |
|---|---|---|
| `WorkflowScheme` | namespace, code, schemeId, version (SemVer), isActive, supersededBy, hash, definition (jsonb), tenantId | Kayıtlar değişmez; üzerine yazma yeni kayıt + `supersededBy` |
| `WorkflowProcessInstance` | bkz. [Process Instance](process-instance.md) | `Version` ile optimistic |
| `WorkflowIndexedParameter` | processId, name, value (text/numeric/datetime), tenantId | Sorgulanabilir parametreler |
| `WorkflowTransitionHistory` | processId, transition, from, to, trigger, identityId, executedAt | Append-only |
| `WorkflowActivityStay` | bkz. [Observability](observability.md) | Append-only, süre odaklı |
| `WorkflowProcessTimer` | bkz. [Timer](timer.md) | kilitli batch claim (`ISqlDialect.ClaimTimers`) |
| `WorkflowOutbox` | processId, sequence, kind (Action/Event), payload, attempts, nextAttemptAt, claimedBy/Until, status | kilitli batch claim (`ISqlDialect.ClaimOutbox`) |
| `WorkflowCalendar` | name, definition (jsonb), tenantId | |
| `WorkflowRuntimeNode` | nodeId, lastHeartbeat, roles | Yetim/lease tespiti |

## İndeksler (kritik)
- `ProcessInstance (Status, CurrentActivityName, CurrentActivityEnteredAt)` — overdue sorgusu
- `ProcessTimer (NextExecutionAt) WHERE ClaimedUntil IS NULL` — filtreli (Postgres partial / SQL Server filtered; `now()` filtrede kullanılmaz, iki tarafta da immutable olmadığı için)
- `Outbox (NextAttemptAt, Status) WHERE Status = Pending` — filtreli
- `ActivityStay (SchemeCode, ActivityName, EnteredAt)` — rapor

## Sağlayıcı bağımsızlığı
`ISqlDialect` (`Persistence.EntityFramework`):
```csharp
public interface ISqlDialect
{
    FormattableString ClaimTimers(DateTimeOffset now, int batch, string nodeId, DateTimeOffset leaseUntil);
    FormattableString ClaimOutbox(DateTimeOffset now, int batch, string nodeId, DateTimeOffset leaseUntil);
    FormattableString NextOutboxSequence(Guid processId);
    FormattableString StayPercentiles(StayQuery q);           // O-05 istatistik
    void ConfigureTypes(ModelBuilder b);                      // JSON / blob / zaman sütun tipleri
}
```
| Kavram | PostgreSQL | SQL Server (2019+, Azure SQL) |
|---|---|---|
| Batch claim | `SELECT … FOR UPDATE SKIP LOCKED` + `UPDATE … RETURNING` | `UPDATE TOP(@b) … WITH (UPDLOCK, READPAST, ROWLOCK) … OUTPUT inserted.*` |
| Upsert sayaç | `INSERT … ON CONFLICT DO UPDATE … RETURNING` | `UPDATE … OUTPUT inserted.last; IF @@ROWCOUNT = 0 INSERT …` (aynı transaction, `SERIALIZABLE` ipucu) |
| JSON | `jsonb` | `nvarchar(max)` (+ `ISJSON` check; 2025'te `json`) |
| Blob | `bytea` | `varbinary(max)` |
| Zaman | `timestamptz` | `datetimeoffset(3)` |
| Kimlik | `uuid` | `uniqueidentifier` |
| Artan anahtar | `bigserial` | `bigint identity` |
| Bool | `boolean` | `bit` |
| Filtreli index | partial index | filtered index (`HasFilter`) |
| Tenant anahtarı | `tenant_key` **computed** `= coalesce(tenant_id,'')` (persisted) iki tarafta; unique index bunun üstünde | aynı |
| Yüzdelik | `percentile_cont(...) WITHIN GROUP` | `PERCENTILE_CONT(...) WITHIN GROUP (...) OVER ()` |
| Adlandırma | snake_case (`EFCore.NamingConventions`) | snake_case (aynı paket; SQL Server için de geçerli) |
Kod tarafında her şey `JsonDocument`/`string`, `byte[]`/`Stream`, `DateTimeOffset`, `Guid`, `bool`, `long`; sütun tipi `ConfigureTypes` ile dialect'ten gelir. İki sağlayıcının migration'ından üretilen şema aynı sözleşme testine girer; farklılık yalnız bu tablodaki satırlardadır.

## MVP durumu
PostgreSQL + SQL Server + InMemory. MySQL/Oracle/SQLite v3 (yalnız `ISqlDialect` + migration). Partitioning/retention v3.

## İlişkili
[Workflow Runtime](workflow-runtime.md) · [Timer](timer.md) · [Action](action.md) · [Observability](observability.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md). Sıra: P-00 (arayüzler) → P-10 (InMemory) → P-11 (EF ortak katman + PostgreSQL) → P-12 (SQL Server; P-11'in ortak katmanı bitince, Dalga 5). Arayüzler Core modelleri (K-01…K-08) hazır olunca yazılır; InMemory hemen peşinden; P-11 paralel ilerler.

### [ ] P-00 · Persistence.Abstractions — arayüzler ve kayıt tipleri
- **Girdi:** K-04, K-06, R-02'deki `ProcessInstanceRecord` tanımı (bu görev onu Abstractions'a taşır), `TimerRecord` (R-04), `OutboxItem` (R-12), `ActivityStay` (O-01).
- **Çıktı:** `src/WorkflowEngine.Persistence.Abstractions/*.cs`
- **Adımlar — her arayüz, metot imzalarıyla:**
  - `IUnitOfWork : IAsyncDisposable { Task BeginAsync(ct); Task CommitAsync(ct); Task RollbackAsync(ct); }` + `IUnitOfWorkFactory.Create()`; **ambient** — `AsyncLocal` ile aktif uow; store'lar onu kullanır, yoksa auto-commit. EF sağlayıcılarında uow = `DbContext` + transaction (P-11 ortak katman); InMemory'de pending-değişiklik listesi (P-10).
  - `ISchemeStore { SaveAsync(SchemeDefinition) : SchemeDefinition (schemeId atanmış, IsActive=false; aynı (ref, version) süpersede edilmemiş kayıt varsa SchemeVersionExistsException); GetByIdAsync(schemeId); GetByRefAsync(SchemeRef, SchemeVersion, tenantId?); ListVersionsAsync(SchemeRef, tenantId?, onlyActive) : IReadOnlyList<SchemeHeader>; FindReferrersAsync(SchemeRef target, tenantId?) : IReadOnlyList<SchemeHeader>; ListHeadersAsync(namespacePrefix?, tenantId?) : IReadOnlyList<SchemeHeader>; SetActiveAsync(schemeId, bool); SupersedeAsync(oldSchemeId, newSchemeId); DropUnusedAsync(); }` — anahtar `SchemeRef(Namespace, Code)` + `SchemeVersion` (N-01/V-01/N-02); "en yüksek aktif" seçimi `SchemeResolver`'da (V-02). **Yetki kontrolü yapmaz**; host'a açılan yüzey `SchemeCatalog`'dur ([namespace.md](namespace.md)).
  - `INamespaceGrantStore { AddAsync(NamespaceGrant); RemoveAsync(id); ListForSubjectsAsync(subjects, tenantId?); ListByPatternAsync(pattern, tenantId?); }` (N-02).
  - `IChangePackageStore`, `IReleaseStore`, `IPackageBlobStore` — imzaları [change-package.md E-01](change-package.md#görevler); `IProcessStore.ListByContextAsync(ChangeContext, status?, page)` (E-01).
  - `IProcessStore { CreateAsync(record); GetAsync(id); GetHeaderAsync(id) (status/activity/state yalnız); UpdateAsync(record, expectedVersion) : bool; AcquireLeaseAsync(id, expectedVersion, nodeId, until) : bool; ReleaseLeaseAsync(id, newStatus); UpdateParametersAsync(id, snapshot, expectedVersion) : bool; FindExpiredLeasesAsync(now, limit); QueryOverdueAsync(schemeCode?, activity?, enteredBefore, tenantId?, page); }`
  - `IHistoryStore { AppendTransitionAsync(TransitionHistoryRecord); OpenStayAsync(ActivityStay); CloseStayAsync(stayId, exitedAt, durationMs, workingDurationMs, exitedVia, exitTrigger, identityId); MarkSlaBreachedAsync(stayId); GetStaysAsync(processId); GetOpenStayAsync(processId); QueryStaysAsync(StayQuery) : PagedResult; ArchiveStaysOlderThanAsync(before, onlyFinalized); }` + stage karşılıkları (O-06): `OpenStageStayAsync(StageStay); CloseStageStayAsync(id, exitedAt, durationMs, workingDurationMs, exitedVia, exitedFromActivity, exitedToActivity); MarkStageSlaBreachedAsync(id); GetStageStaysAsync(processId); GetOpenStageStayAsync(processId); QueryStageStaysAsync(StageStayQuery)`. `ArchiveStaysOlderThanAsync` iki tabloyu da arşivler.
  - `IProcessStore`'a ek (SP-03, v1.1): `ListByRootAsync(rootProcessId)`, `ListChildrenAsync(parentProcessId, onlyActive)`. P-00'da imza olarak şimdiden tanımlanır; InMemory/Postgres'te basit LINQ.
  - `ITimerStore { RegisterAsync(TimerRecord, notOverrideIfExists); ClaimDueAsync(now, batch, nodeId, leaseUntil) : IReadOnlyList<TimerRecord>; CompleteAsync(id); RescheduleAsync(id, next); DeleteByProcessAsync(processId, kinds); HasActiveAsync(processId) : bool; }`
  - `IOutboxStore { EnqueueAsync(OutboxItem); NextSequenceAsync(processId) : long; ClaimDueAsync(now, batch, nodeId, leaseUntil); HasEarlierPendingAsync(processId, sequence) : bool; MarkDoneAsync(id); MarkFailedAsync(id, error); RetryLaterAsync(id, nextAttemptAt, attempts); CountAsync(status) : long; }`
  - `ICalendarStore { GetAsync(name, tenantId?); SaveAsync(WorkCalendarDefinition); ListAsync(tenantId?); }`
  - `IRuntimeNodeStore { HeartbeatAsync(nodeId, roles, now); ListActiveAsync(since); RemoveAsync(nodeId); }`
  - `IIndexedParameterStore { UpsertAsync(processId, IReadOnlyDictionary<string, object?> values, tenantId?); DeleteByProcessAsync(processId); }`
  - Kayıt tipleri: `ProcessInstanceRecord`, `TransitionHistoryRecord(ProcessId, TransitionName, From, To, Trigger, IdentityId, ExecutedAt, TenantId)`, `ActivityStay`, `StageStay` (O-06), `SchemeHeader`, `NamespaceGrant`, `WorkflowPrincipal` (N-02), `TimerRecord`, `OutboxItem`, `RuntimeNodeRecord`, `PagedResult<T>(Items, Total, Page, Size)`, `StayQuery(SchemeCode?, Activity?, From?, To?, TenantId?, OnlyOpen?, Page, Size)`, `StageStayQuery(SchemeCode?, Stage?, From?, To?, TenantId?, OnlyOpen?, Page, Size)`.
- **Kabul testi:** derleme; her arayüz için `tests/Persistence.Contract/` içinde **sözleşme testleri** (abstract test sınıfı; InMemory, PostgreSQL ve SQL Server aynı testleri çalıştırır).

### [ ] P-10 · InMemory sağlayıcı
- **Girdi:** P-00.
- **Çıktı:** `src/WorkflowEngine.Persistence.InMemory/*`
- **Adımlar:** `ConcurrentDictionary` tabanlı; `UpdateAsync/AcquireLease` için `lock` ile versiyon karşılaştırma; `ClaimDueAsync` tek `lock` içinde seç-ve-işaretle (SKIP LOCKED simülasyonu); `IUnitOfWork` → değişiklikleri biriktirip Commit'te uygula (rollback testi için gerçek transaction davranışı şart; basit yol: her store'un `Pending` listesi). `services.AddInMemoryPersistence()`.
- **Kabul testi:** sözleşme testleri yeşil; rollback sonrası görünmez.

### [ ] P-11 · EF Core ortak katmanı ve PostgreSQL sağlayıcı
- **Girdi:** P-00.
- **Çıktı:** `src/WorkflowEngine.Persistence.EntityFramework/*` — `WorkflowDbContext.cs`, `Configurations/*.cs` (`IEntityTypeConfiguration<T>`), `Entities/*.cs`, `Stores/*.cs` (tüm store'lar, LINQ), `ISqlDialect.cs`, `EfUnitOfWork.cs`; `src/WorkflowEngine.Persistence.PostgreSql/*` — `PostgreSqlDialect.cs`, `Migrations/*`, `PostgreSqlOptions.cs`, `ServiceCollectionExtensions.cs` (`AddPostgreSqlPersistence`)
- **Adımlar:**
  1. **EF Core 10; ortak katman sağlayıcı paketi referans vermez.** `WorkflowDbContext : DbContext`; `DbSet`'ler aşağıdaki tablolara karşılık gelir. Entity'ler Abstractions'taki record'lar **değil**, ayrı EF entity sınıflarıdır (mutable, EF izleme için); store'lar record ↔ entity eşlemesini yapar. `AddDbContextPool<WorkflowDbContext>` (pooling, `DbContext` ucuz oluşturulur). Sağlayıcı paketi `ISqlDialect` implementasyonunu ve `UseNpgsql`/`UseSqlServer` çağrısını verir; `MigrationsAssembly` sağlayıcı assembly'sidir.
     - `IUnitOfWork` = `DbContext` + `IDbContextTransaction`; ambient `AsyncLocal<WorkflowDbContext>`; store'lar aktif context'i oradan alır, yoksa factory'den yeni context ile auto-commit (`SaveChangesAsync`).
     - `UseSnakeCaseNamingConvention()` (`EFCore.NamingConventions`) ile snake_case; tablo adları `workflow_*`; iki sağlayıcıda da aynı.
     - JSON sütunları: `parameters`, `definition`, `payload` → `JsonDocument`/`string`; sütun tipi `ISqlDialect.ConfigureTypes` ile (`jsonb` / `nvarchar(max)`); parametre snapshot `JsonDocument` olarak okunur/yazılır (EF'in owned-JSON eşlemesi kullanılmaz; şema esnek). Blob/zaman/kimlik tipleri de oradan ("Sağlayıcı bağımsızlığı" tablosu).
     - Optimistic concurrency: `version` sütunu `IsConcurrencyToken()`; store `DbUpdateConcurrencyException` → `false`/`ConcurrencyException`'a çevirir.
     - Enum'lar `HasConversion<short>()` (smallint).
     - `tenant_key` computed sütun (`coalesce(tenant_id,'')`, persisted) her tenant'lı tabloda; unique index'ler `coalesce(...)` ifadesi yerine bu sütunu kullanır. Aşağıdaki DDL'de `coalesce(tenant_id,'')` geçen her yer `tenant_key` okunur.
  2. DDL — EF Core migration ile üretilir; `Configurations/*` bu şemayı birebir vermeli (snake_case, tüm tablolarda `tenant_id text null`). Filtreli index'ler `HasFilter("…")` (filtrede yalnız sabit ve `IS NULL`, `now()` yok). **Aşağıdaki tipler Postgres sözdizimiyle yazılmıştır; SQL Server karşılıkları "Sağlayıcı bağımsızlığı" tablosundadır ve P-12 oradan üretir:**
     - `workflow_scheme(scheme_id uuid pk, namespace text not null default '', code text, visibility smallint, version text, version_major int, version_minor int, version_patch int, is_active bool default false, superseded_by uuid null, definition_hash text, definition jsonb, tenant_id text null, created_at timestamptz)`; unique `(namespace, code, version, coalesce(tenant_id,'')) where superseded_by is null`; index `(namespace, code, version_major, version_minor, version_patch) where is_active and superseded_by is null`; index `(namespace)`. `FindReferrers` için ya `definition` üzerinde GIN (`jsonb_path_ops`) ya da `workflow_scheme_ref(scheme_id uuid, target_namespace text, target_code text, pk(scheme_id, target_namespace, target_code))` yardımcı tablosu (Save'de doldurulur) — P-11 karar verir, sözleşme testi davranışı ölçer. (N-02/V-01)
     - `workflow_namespace_grant(id uuid pk, pattern text, subject_type smallint, subject text, permissions int, tenant_id text null, granted_by text, granted_at timestamptz)`; unique `(pattern, subject_type, subject, coalesce(tenant_id,''))`; index `(subject_type, subject)`. (N-02)
     - `workflow_process_instance(process_id uuid pk, scheme_id uuid, scheme_code text, scheme_version text, root_process_id uuid, parent_process_id uuid null, nesting_level int default 0, context_kind smallint null, context_number text null, status smallint, current_activity text, current_state text null, current_activity_entered_at timestamptz, current_stage text null, current_stage_entered_at timestamptz null, previous_activity text null, previous_state text null, previous_activity_for_direct text null, previous_state_for_direct text null, previous_activity_for_reverse text null, previous_state_for_reverse text null, parameters jsonb, version int, locked_by text null, locked_until timestamptz null, created_at, updated_at)`; index `(status, current_activity, current_activity_entered_at)`; index `(status, current_stage, current_stage_entered_at)`; index `(locked_until) where status = Running`; index `(parent_process_id) where parent_process_id is not null`; index `(root_process_id)`; index `(context_number) where context_number is not null`.
     - Değişiklik paketi / geçiş / taşıma tabloları (`workflow_change_package`, `workflow_change_item`, `workflow_release`, `workflow_release_package`, `workflow_transfer_export`, `workflow_transfer_import`, `workflow_package_blob`) — DDL [change-package.md E-01](change-package.md#görevler) adım 6'da. Stay tablolarına `context_kind smallint null, context_number text null`.
     - `workflow_indexed_parameter(process_id uuid, name text, value_text text null, value_num numeric null, value_time timestamptz null, pk(process_id, name))`; index `(name, value_text)`, `(name, value_num)`, `(name, value_time)`.
     - `workflow_transition_history(id bigserial pk, process_id, transition_name, from_activity, to_activity, trigger smallint, identity_id text null, executed_at)`; index `(process_id, executed_at)`.
     - `workflow_activity_stay(id bigserial pk, process_id, scheme_id uuid, scheme_code, scheme_version text, activity_name, state text null, entered_at, exited_at null, duration_ms bigint null, working_duration_ms bigint null, entered_via text, exited_via text null, exit_trigger smallint null, identity_id text null, visit_no int, sla_deadline_at null, sla_breached bool default false)`; index `(process_id) where exited_at is null` (unique), `(scheme_code, activity_name, entered_at)`.
     - `workflow_stage_stay(id bigserial pk, process_id, scheme_id uuid, scheme_code, scheme_version text, stage_name, entered_at, exited_at null, duration_ms bigint null, working_duration_ms bigint null, entered_from_activity text null, entered_to_activity text, exited_from_activity text null, exited_to_activity text null, entered_via text, exited_via text null, visit_no int, sla_deadline_at null, sla_breached bool default false)`; index `(process_id) where exited_at is null` (unique), `(scheme_code, stage_name, entered_at)`. (O-06)
     - `workflow_process_timer(id uuid pk, process_id, name, kind smallint, next_execution_at, claimed_by text null, claimed_until null, payload jsonb null)`; index `(next_execution_at) where claimed_until is null`; index `(process_id)`.
     - `workflow_outbox(id uuid pk, process_id, sequence bigint, kind smallint /* Action | Event | SubprocessSignal(v1.1) */, payload jsonb, attempts int, next_attempt_at, claimed_by null, claimed_until null, status smallint, error text null, created_at)`; index `(status, next_attempt_at) where status = Pending`; index `(process_id, sequence)`.
     - `workflow_outbox_sequence(process_id uuid pk, last bigint)`.
     - `workflow_calendar(name text, tenant_id text null, definition jsonb, pk(name, coalesce(tenant_id,'')))`.
     - `workflow_runtime_node(node_id text pk, roles int, last_heartbeat timestamptz)`.
  3. Kritik sorgular — **yalnız `ISqlDialect` üzerinden ham SQL**; store'lar `context.Database.SqlQuery<T>(dialect.ClaimTimers(…))` / `ExecuteSqlAsync(…)` çağırır, `FormattableString` parametreleme ile; aktif transaction otomatik kullanılır. Başka hiçbir store'da ham SQL yok (analyzer/kod incelemesi kuralı):
     - Lease: LINQ `ExecuteUpdateAsync` (`UPDATE … WHERE process_id={id} AND version={v}`; etkilenen 0 → `false`). Sağlayıcı bağımsız, dialect'e girmez.
     - `ClaimTimers` Postgres: `WITH c AS (SELECT id FROM workflow_process_timer WHERE next_execution_at<={now} AND (claimed_until IS NULL OR claimed_until<{now}) ORDER BY next_execution_at LIMIT {b} FOR UPDATE SKIP LOCKED) UPDATE workflow_process_timer t SET claimed_by={n}, claimed_until={u} FROM c WHERE t.id=c.id RETURNING t.*` → `SqlQuery<TimerEntity>`.
     - `ClaimOutbox` aynı desen; `HasEarlierPending` LINQ `AnyAsync`.
     - `NextOutboxSequence` Postgres: `INSERT INTO workflow_outbox_sequence … ON CONFLICT (process_id) DO UPDATE SET last=workflow_outbox_sequence.last+1 RETURNING last` → `SqlQuery<long>`.
     - `StayPercentiles` Postgres: `percentile_cont` (O-05 istatistik) → `SqlQuery<StayStats>`.
     - Diğer tüm CRUD ve sorgular LINQ; `AsNoTracking()` okuma yolunda varsayılan.
  4. Migration: EF Core migrations (`dotnet ef migrations add -p …PostgreSql`), sağlayıcı assembly'sinde gömülü; `MigrateAsync()` startup'ta (`PostgreSqlOptions.AutoMigrate=true`) → `context.Database.MigrateAsync()`. İlk migration elle gözden geçirilir: filtreli index, `jsonb`, `tenant_key` computed doğru çıktı mı.
  5. `services.AddPostgreSqlPersistence(connString, o => …)` → `AddDbContextPool` + `UseNpgsql(MigrationsAssembly)`, `PostgreSqlDialect`, ortak katmanın store'ları, `IUnitOfWorkFactory`.
  6. Performans notları: `DbContext` pool boyutu `Workers.MaxConcurrency × 2`; `UseQuerySplittingBehavior` gereksiz (join yok); compiled query'ler `EF.CompileAsyncQuery` ile sıcak yollar için (`GetAsync`, `GetHeaderAsync`, `GetOpenStayAsync`).
- **Kabul testi:** Testcontainers ile sözleşme testleri; migration'dan üretilen DDL §2'deki şema ile birebir (snapshot testi: `context.Database.GenerateCreateScript()` beklenen dosyayla karşılaştırılır); eşzamanlılık: 4 paralel task × 100 claim → toplam claim sayısı = timer sayısı (çift yok); lease versiyon çakışması `false` döner; `P11_NoRawSqlOutsideDialect` (reflection/kaynak taraması: `SqlQuery`/`ExecuteSql` çağrısı yalnız dialect argümanı alan iki yardımcıda).

### [ ] P-12 · SQL Server sağlayıcı
- **Girdi:** P-11 (ortak katman ve `ISqlDialect`).
- **Çıktı:** `src/WorkflowEngine.Persistence.SqlServer/*` — `SqlServerDialect.cs`, `Migrations/*`, `SqlServerOptions.cs`, `ServiceCollectionExtensions.cs` (`AddSqlServerPersistence`); `tests/Persistence.SqlServer.Tests` (Testcontainers `MsSql`).
- **Adımlar:**
  1. `Microsoft.EntityFrameworkCore.SqlServer` + `Testcontainers.MsSql` (Teknoloji yığını). Hedef SQL Server 2019+ ve Azure SQL; 2025 `json` tipi kullanılmaz.
  2. `SqlServerDialect`: "Sağlayıcı bağımsızlığı" tablosu birebir. `ClaimTimers`: `UPDATE TOP({b}) t SET claimed_by={n}, claimed_until={u} OUTPUT inserted.* FROM workflow_process_timer t WITH (UPDLOCK, READPAST, ROWLOCK) WHERE next_execution_at<={now} AND (claimed_until IS NULL OR claimed_until<{now})` — sıra garantisi için `TOP` yerine `WHERE id IN (SELECT TOP({b}) id … ORDER BY next_execution_at)` alt sorgusu aynı ipuçlarıyla. `NextOutboxSequence`: `UPDATE … SET last=last+1 OUTPUT inserted.last WHERE process_id={p}; IF @@ROWCOUNT=0 INSERT … OUTPUT inserted.last VALUES ({p},1)` tek batch, `SERIALIZABLE` tablo ipucu. `StayPercentiles`: `PERCENTILE_CONT … OVER ()` + `DISTINCT`.
  3. `ConfigureTypes`: `nvarchar(max)` + `CHECK (ISJSON(col)=1)`, `varbinary(max)`, `datetimeoffset(3)`, `uniqueidentifier`, `bit`, `bigint identity`; `tenant_key` persisted computed; filtreli index'ler `HasFilter("[claimed_until] IS NULL")` sözdizimiyle (dialect `FilterSyntax` yardımcıları).
  4. Migration'lar `dotnet ef migrations add -p …SqlServer`; snapshot testi beklenen SQL Server DDL dosyasıyla.
  5. `services.AddSqlServerPersistence(connString, o => …)`.
  6. CI: Postgres ve SQL Server konteynerleri paralel iş olarak; sözleşme + senaryo (S-03) iki tarafta da koşar.
- **Kabul testi:** P-11 ile **aynı** sözleşme testleri yeşil (abstract sınıf, yalnız fixture farklı); claim eşzamanlılık testi (4 × 100, çift yok, `READPAST` ile bekleme yok); `NextOutboxSequence` 100 paralel çağrı → 1..100 boşluksuz; snapshot DDL; `P12_SameSchemaAsPostgres` (iki `GenerateCreateScript` çıktısı tip eşleme tablosu normalize edildikten sonra eşit).

### [ ] P-01 … P-09 kısayolları
P-00 içindeki arayüzlere diğer dosyalardan verilen referanslar: P-01 `ISchemeStore`, P-02 `IProcessStore`, P-03 `IHistoryStore`, P-04 `IIndexedParameterStore`, P-05 `ITimerStore`, P-06 `IOutboxStore`, P-07 `ICalendarStore`, P-08 `IRuntimeNodeStore`, P-09 `IUnitOfWork`. Hepsi P-00'da tanımlanır; P-10'da ve P-11'in ortak EF katmanında implement edilir (P-12 yalnız dialect ekler).
