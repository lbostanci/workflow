# Persistence (Kalıcılık)

## Tanım
Şema, instance, parametre, geçmiş, timer, outbox ve takvim kayıtlarının saklanması. Tüm durum DB'de; motor stateless.

## Referans ne yapıyor
- `IPersistenceProvider` tek büyük arayüz; SQL Server, PostgreSQL, MySQL, Oracle, SQLite, MongoDB.
- Tablolar: `WorkflowScheme`, `WorkflowProcessScheme`, `WorkflowProcessInstance`, `WorkflowProcessInstancePersistence` (parametre/satır), `WorkflowProcessTransitionHistory`, `WorkflowProcessTimer`, `WorkflowInbox`, `WorkflowOutbox`, `WorkflowGlobalParameter`, `WorkflowRuntime`, `WorkflowSync`.
- Database versioning (otomatik şema güncelleme).

## Biz ne yapıyoruz
- Sorumluluğa göre bölünmüş arayüzler; sağlayıcı hepsini implement eder.
- İlk sağlayıcı PostgreSQL; `InMemory` testler için. Diğerleri sonra.
- Bir geçiş = tek transaction; `IUnitOfWork` ile store'lar aynı transaction'ı paylaşır.
- Parametreler tek `jsonb`; `isIndexed` olanlar ayrı tablo.
- Migration: gömülü SQL script'leri, `MigrateAsync()` startup'ta.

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
| `WorkflowProcessTimer` | bkz. [Timer](timer.md) | SKIP LOCKED claim |
| `WorkflowOutbox` | processId, sequence, kind (Action/Event), payload, attempts, nextAttemptAt, claimedBy/Until, status | SKIP LOCKED claim |
| `WorkflowCalendar` | name, definition (jsonb), tenantId | |
| `WorkflowRuntimeNode` | nodeId, lastHeartbeat, roles | Yetim/lease tespiti |

## İndeksler (kritik)
- `ProcessInstance (Status, CurrentActivityName, CurrentActivityEnteredAt)` — overdue sorgusu
- `ProcessTimer (NextExecutionAt) WHERE ClaimedUntil IS NULL OR ClaimedUntil < now()` — partial
- `Outbox (NextAttemptAt, Status)` — partial
- `ActivityStay (SchemeCode, ActivityName, EnteredAt)` — rapor

## MVP durumu
PostgreSQL + InMemory. Partitioning/retention v3.

## İlişkili
[Workflow Runtime](workflow-runtime.md) · [Timer](timer.md) · [Action](action.md) · [Observability](observability.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md). Sıra: P-00 (arayüzler) → P-10 (InMemory) → P-11 (Postgres). Arayüzler Core modelleri (K-01…K-08) hazır olunca yazılır; InMemory hemen peşinden; Postgres paralel ilerleyebilir.

### [ ] P-00 · Persistence.Abstractions — arayüzler ve kayıt tipleri
- **Girdi:** K-04, K-06, R-02'deki `ProcessInstanceRecord` tanımı (bu görev onu Abstractions'a taşır), `TimerRecord` (R-04), `OutboxItem` (R-12), `ActivityStay` (O-01).
- **Çıktı:** `src/WorkflowEngine.Persistence.Abstractions/*.cs`
- **Adımlar — her arayüz, metot imzalarıyla:**
  - `IUnitOfWork : IAsyncDisposable { Task BeginAsync(ct); Task CommitAsync(ct); Task RollbackAsync(ct); }` + `IUnitOfWorkFactory.Create()`; **ambient** — `AsyncLocal` ile aktif uow; store'lar onu kullanır, yoksa auto-commit. Postgres'te uow = `DbContext` + transaction (P-11); InMemory'de pending-değişiklik listesi (P-10).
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
- **Kabul testi:** derleme; her arayüz için `tests/Persistence.Contract/` içinde **sözleşme testleri** (abstract test sınıfı; InMemory ve Postgres aynı testleri çalıştırır).

### [ ] P-10 · InMemory sağlayıcı
- **Girdi:** P-00.
- **Çıktı:** `src/WorkflowEngine.Persistence.InMemory/*`
- **Adımlar:** `ConcurrentDictionary` tabanlı; `UpdateAsync/AcquireLease` için `lock` ile versiyon karşılaştırma; `ClaimDueAsync` tek `lock` içinde seç-ve-işaretle (SKIP LOCKED simülasyonu); `IUnitOfWork` → değişiklikleri biriktirip Commit'te uygula (rollback testi için gerçek transaction davranışı şart; basit yol: her store'un `Pending` listesi). `services.AddInMemoryPersistence()`.
- **Kabul testi:** sözleşme testleri yeşil; rollback sonrası görünmez.

### [ ] P-11 · PostgreSQL sağlayıcı
- **Girdi:** P-00.
- **Çıktı:** `src/WorkflowEngine.Persistence.PostgreSql/*` — `WorkflowDbContext.cs`, `Configurations/*.cs` (`IEntityTypeConfiguration<T>`), `Migrations/*` (EF Core migration'ları), store implementasyonları
- **Adımlar:**
  1. **EF Core 10 + `Npgsql.EntityFrameworkCore.PostgreSQL`.** `WorkflowDbContext : DbContext`; `DbSet`'ler aşağıdaki tablolara karşılık gelir. Entity'ler Abstractions'taki record'lar **değil**, ayrı EF entity sınıflarıdır (mutable, EF izleme için); store'lar record ↔ entity eşlemesini yapar. `AddDbContextPool<WorkflowDbContext>` (pooling, `DbContext` ucuz oluşturulur).
     - `IUnitOfWork` = `DbContext` + `IDbContextTransaction`; ambient `AsyncLocal<WorkflowDbContext>`; store'lar aktif context'i oradan alır, yoksa factory'den yeni context ile auto-commit (`SaveChangesAsync`).
     - `UseSnakeCaseNamingConvention()` (`EFCore.NamingConventions`) ile snake_case; tablo adları `workflow_*`.
     - `jsonb` sütunları: `parameters`, `definition`, `payload` → `JsonDocument`/`string` ile `HasColumnType("jsonb")`; parametre snapshot `JsonDocument` olarak okunur/yazılır (EF'in owned-JSON eşlemesi kullanılmaz; şema esnek).
     - Optimistic concurrency: `version` sütunu `IsConcurrencyToken()`; store `DbUpdateConcurrencyException` → `false`/`ConcurrencyException`'a çevirir.
     - Enum'lar `HasConversion<short>()` (smallint).
  2. DDL — EF Core migration ile üretilir; `Configurations/*` bu şemayı birebir vermeli (snake_case, tüm tablolarda `tenant_id text null`). Partial index'ler `HasFilter("…")`, kolon tipleri `HasColumnType` ile açıkça yazılır:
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
  3. Kritik sorgular — **LINQ ile değil, ham SQL ile** (`SKIP LOCKED`, `RETURNING`, `ON CONFLICT` LINQ'te yok). `context.Database.SqlQuery<T>($"…")` / `ExecuteSqlAsync($"…")` interpolated-string parametreleme ile; aktif transaction otomatik kullanılır:
     - Lease: `UPDATE workflow_process_instance SET status=2, locked_by={n}, locked_until={u}, version=version+1 WHERE process_id={id} AND version={v}` → `ExecuteSqlAsync` dönüş 0 → `false`. (`ExecuteUpdateAsync` ile de yazılabilir; `version` concurrency token'ı yeterli.)
     - Timer claim: `WITH c AS (SELECT id FROM workflow_process_timer WHERE next_execution_at<={now} AND (claimed_until IS NULL OR claimed_until<{now}) ORDER BY next_execution_at LIMIT {b} FOR UPDATE SKIP LOCKED) UPDATE workflow_process_timer t SET claimed_by={n}, claimed_until={u} FROM c WHERE t.id=c.id RETURNING t.*` → `SqlQuery<TimerEntity>`.
     - Outbox claim aynı desen; `HasEarlierPending` LINQ `AnyAsync`.
     - `NextSequence`: `INSERT INTO workflow_outbox_sequence … ON CONFLICT (process_id) DO UPDATE SET last=workflow_outbox_sequence.last+1 RETURNING last` → `SqlQuery<long>`.
     - `percentile_cont` (O-05 istatistik) → `SqlQuery<StayStats>`.
     - Diğer tüm CRUD ve sorgular LINQ; `AsNoTracking()` okuma yolunda varsayılan.
  4. Migration: EF Core migrations (`dotnet ef migrations add`), assembly'de gömülü; `MigrateAsync()` startup'ta (`PostgreSqlOptions.AutoMigrate=true`) → `context.Database.MigrateAsync()`. İlk migration elle gözden geçirilir: partial index ve `jsonb` tipleri doğru çıktı mı.
  5. `services.AddPostgreSqlPersistence(connString, o => …)` → `AddDbContextPool`, `AddNpgsql`, store'lar, `IUnitOfWorkFactory`.
  6. Performans notları: `DbContext` pool boyutu `Workers.MaxConcurrency × 2`; `UseQuerySplittingBehavior` gereksiz (join yok); compiled query'ler `EF.CompileAsyncQuery` ile sıcak yollar için (`GetAsync`, `GetHeaderAsync`, `GetOpenStayAsync`).
- **Kabul testi:** Testcontainers ile sözleşme testleri; migration'dan üretilen DDL §2'deki şema ile birebir (snapshot testi: `context.Database.GenerateCreateScript()` beklenen dosyayla karşılaştırılır); eşzamanlılık: 4 paralel task × 100 claim → toplam claim sayısı = timer sayısı (çift yok); lease versiyon çakışması `false` döner.

### [ ] P-01 … P-09 kısayolları
P-00 içindeki arayüzlere diğer dosyalardan verilen referanslar: P-01 `ISchemeStore`, P-02 `IProcessStore`, P-03 `IHistoryStore`, P-04 `IIndexedParameterStore`, P-05 `ITimerStore`, P-06 `IOutboxStore`, P-07 `ICalendarStore`, P-08 `IRuntimeNodeStore`, P-09 `IUnitOfWork`. Hepsi P-00'da tanımlanır; P-10 ve P-11'de implement edilir.
