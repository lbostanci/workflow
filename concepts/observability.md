# Observability (Gözlemlenebilirlik)

## Tanım
Bir sürecin hangi adımda ne kadar beklediğini raporlayabilmek ve ayrı bir alert mekanizmasının üzerine kurulabileceği veri + sinyal katmanı. Alert sisteminin kendisi motora girmez; motor onu besler.

## Referans ne yapıyor
Transition history + process logs. Bekleme süresi iki satırı birleştirip hesaplanır. SLA / event sink kavramı yok.

## Biz ne yapıyoruz — üç katman

### 1. Veri: `ActivityStay`
Her activity ziyareti bir satır.
```
Id, ProcessId, SchemeId, SchemeCode, SchemeVersion, ContextKind, ContextNumber, ActivityName, State, TenantId,
EnteredAt, ExitedAt (null = hâlâ orada), DurationMs, WorkingDurationMs,
EnteredVia (transition | SetState | SetActivity | Create), ExitedVia, ExitTrigger (Command | Timer | Auto | SetState),
IdentityId (çıkışı tetikleyen), VisitNo, SlaDeadlineAt, SlaBreached (bool)
```
- `DurationMs` duvar saati; `WorkingDurationMs` takvim-duyarlı (karar #10). İkisi de tutulur.
- `ProcessInstance.CurrentActivityEnteredAt` ile anlık "şu an N saattir bekleyenler" sorgusu history'siz çıkar.

Stage düzeyinde aynı desen: **`StageStay`** — her [Stage](stage.md) ziyareti bir satır; stage içindeki activity geçişleri satırı kapatmaz. Sütunlar `ActivityStay` ile aynı + `EnteredFromActivity`, `EnteredToActivity`, `ExitedFromActivity`, `ExitedToActivity`. `ProcessInstance.CurrentStage` / `CurrentStageEnteredAt` anlık sorgu için. Tanım ve görev: [stage.md O-06](stage.md#görevler).

### 2. Sinyal: `IWorkflowEventSink`
```csharp
public interface IWorkflowEventSink
{
    Task PublishAsync(WorkflowEvent e, CancellationToken ct);
}
```
Event'ler: `ProcessCreated`, `ParametersChanged` (geçiş dışı `SetPersistentParameter*`; payload: değişen adlar), `Custom.<ad>` (şemadan `PublishEvent` action'ı, A-03; zarf aynı, payload serbest), `ActivityEntered`, `ActivityExited` (süreler dahil), `StageEntered`, `StageExited` (süreler dahil; O-06), `TransitionExecuted`, `CommandRejected`, `ProcessFinalized`, `ProcessErrored`, `ProcessTerminated`, `TimerScheduled`, `TimerFired`, `TimerMissed`, `SlaWarning`, `SlaBreached`, `SlaRecovered` (payload'da `stage` dolu ise stage SLA'sı), `OutboxItemFailed`, `LeaseExpired`, `SchemeAccessDenied` (katalog yetki reddi, N-03; `processId = Guid.Empty`), `SchemeActivated`, `SchemeDeactivated`, `SchemeImpactForced` (katalog versiyon işlemleri, V-02; `processId = Guid.Empty`, payload: ref, version, by, findingCount), `ChangePackageCreated`, `ChangePackageFrozen`, `ChangePackageCancelled`, `ChangePackageExported`, `ChangePackageImported`, `MergePackageCreated`, `ReleaseCreated`, `ReleaseUpdated`, `ReleaseSealed`, `ReleaseConflictResolved`, `ReleaseExported`, `ReleaseImported`, `ReleaseActivated`, `ReleaseReleased`, `ReleaseCancelled` (E-03; `processId = Guid.Empty`); v1.1 (SP-03): `SubprocessStarted`, `SubprocessCompleted`, `SubprocessFailed`, `SubprocessErrored`, `SubprocessResolutionFailed`.

Ortak zarf: `eventId, type, occurredAt, processId, rootProcessId, parentProcessId, schemeCode, schemeVersion, contextKind, contextNumber, tenantId, activityName, stageName, sequence, payload`. `schemeCode` **tam ad** (`namespace/code`), `schemeVersion` SemVer string (`"1.1.3"`; aynı versiyon adının üzerine yazılmış kayıtlarını ayırmak için payload'da `schemeId` de taşınır); `rootProcessId == processId` ve `parentProcessId == null` kök süreçte; `stageName` stage'siz activity'de null.

Sink'ler:
| Sink | Garanti | Kullanım |
|---|---|---|
| Outbox | Geçiş ile aynı transaction; process başına `sequence` sıralı; at-least-once teslim | Alert sistemi, message bus, audit |
| In-process | Senkron, kayıpsız değil | Test, basit hook |
| OpenTelemetry | Metrik + trace | Prometheus/Grafana alert kuralları |

### 3. Tüketim: metrik ve sorgu
Metrikler (`System.Diagnostics.Metrics`):
| Metrik | Tip | Etiketler |
|---|---|---|
| `workflow.activity.dwell_seconds` | histogram | scheme, activity, tenant, exit_trigger |
| `workflow.activity.active_count` | gauge | scheme, activity, tenant |
| `workflow.stage.dwell_seconds` / `working_dwell_seconds` | histogram | scheme, stage, tenant (O-06) |
| `workflow.stage.active_count` | gauge | scheme, stage, tenant (O-06) |
| `workflow.sla.warning_total` / `breach_total` | counter | scheme, activity, stage, tenant, threshold |
| `workflow.transition.duration_ms` | histogram | scheme, transition |
| `workflow.timer.lag_seconds` | histogram | node |
| `workflow.outbox.pending` / `failed` | gauge | node |
| `workflow.catalog.denied_total` | counter | permission, namespace (N-03) |
| `workflow.catalog.impact_blocked_total` | counter | change (Activate/Deactivate/Overwrite) (V-02) |
| `workflow.catalog.impact_forced_total` | counter | change (V-02) |
| `workflow.transfer.export_total` / `import_total` | counter | kind (Package/Release), result (E-03) |
| `workflow.transfer.stale_total` | counter | kind (E-03) |
| `workflow.context.resolutions_total` | counter | kind (Change/Release/Default) (E-03) |
| `workflow.release.activations_total` | counter | role, forced (E-03) |

Metrik etiketi `scheme` her yerde tam addır (`namespace/code`).

Sorgu API (runtime üzerinde, ileride HTTP'de aynen):
```csharp
Task<IReadOnlyList<ActivityStay>> GetActivityStaysAsync(Guid processId, ct);
Task<PagedResult<ActivityStay>> QueryStaysAsync(StayQuery q, ct);          // scheme/activity/tarih/tenant/context filtresi
Task<PagedResult<ProcessHeader>> ListByContextAsync(ChangeContext c, ProcessStatus? status, PageRequest page, ct); // "CHG-1041'in test koşuları" (E-03)
Task<IReadOnlyList<OverdueProcess>> GetOverdueProcessesAsync(string? schemeCode, string? activity, TimeSpan olderThan, ct);
Task<SlaStatus> GetSlaStatusAsync(Guid processId, ct);
// O-06
Task<IReadOnlyList<StageStay>> GetStageStaysAsync(Guid processId, ct);
Task<PagedResult<StageStay>> QueryStageStaysAsync(StageStayQuery q, ct);
Task<StayStatistics> GetStageStatisticsAsync(string schemeCode, string stage, DateTimeOffset from, DateTimeOffset to, ct);
// SP-03 (v1.1)
Task<ProcessTreeNode> GetProcessTreeAsync(Guid rootProcessId, ct);
```

## Alert senaryosu (örnek)
1. Activity `Review`, SLA `2 wdays`, `warnAt 80%`.
2. Instance girer → `ActivityStay` açılır, `SlaDeadlineAt` hesaplanır, 2 SLA timer kaydedilir.
3. 1.6 iş günü sonra timer worker `SlaWarning` event'ini outbox'a yazar; alert servisi tüketir, Slack'e düşer.
4. 2 iş günü → `SlaBreached`; metrik `breach_total++`; Grafana kuralı ateşler.
5. Kullanıcı onaylar → `ActivityExited` (`WorkingDurationMs`), `SlaRecovered`.

## Retention
`IHistoryStore.ArchiveStaysOlderThanAsync(DateTimeOffset, only finalized)`; partitioning v3.

## MVP durumu
Tam kapsamda.

## İlişkili
[SLA](sla.md) · [Stage](stage.md) · [Timer](timer.md) · [Action](action.md) · [Persistence](persistence.md) · [Process Instance](process-instance.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md). O-01/O-02/O-03 birbirinden bağımsız, paralel yapılır; O-05 hepsinden sonra. **O-06 (stage gözlemlenebilirliği)** [stage.md](stage.md#görevler)'de tanımlıdır; O-01, O-02, O-04 ve R-03'e bağlıdır.

### [ ] O-01 · ActivityStay yazımı (StayWriter)
- **Girdi:** P-03 (`IHistoryStore`), K-16 (`IWorkCalendar`), R-13.
- **Çıktı:** `Observability/Stays/StayWriter.cs`, `ActivityStay.cs` (Abstractions'ta)
- **Adımlar:**
  1. `OpenAsync(instance, activity, enteredAt, enteredVia, ct)`: `VisitNo = (önceki aynı activity stay sayısı) + 1` (tek sorgu `COUNT`); `SlaDeadlineAt` SlaScheduler sonra doldurur (`UpdateSlaDeadlineAsync`).
  2. `CloseAsync(instance, exitedAt, exitedVia, exitTrigger, identityId, ct)`: açık stay'i bul (`GetOpenStayAsync`); `durationMs = exitedAt - enteredAt`; `workingDurationMs = calendar.WorkingTimeBetween(enteredAt, exitedAt)`; `CloseStayAsync`.
  3. Metrik: kapanışta `workflow.activity.dwell_seconds` histogram (etiketler scheme, activity, tenant, exit_trigger) — hem wall hem `workflow.activity.working_dwell_seconds`.
  4. `workflow.activity.active_count` gauge: `ObservableGauge` periyodik `IProcessStore` sayımı (activity başına), 30 s cache.
- **Kabul testi:** aç/kapat → süreler doğru (FakeTimeProvider); ikinci ziyaret `VisitNo=2`; takvim dışı bekleme `working=0`.

### [ ] O-02 · Event modeli ve sink'ler
- **Girdi:** K-12 (`IWorkflowEventSink`), P-06.
- **Çıktı:** `Observability/Events/WorkflowEvent.cs` (+ alt tipler), `InProcessEventSink.cs`, `OutboxEventSink.cs`, `CompositeEventSink.cs`, `EventDispatcher.cs`
- **Adımlar:**
  1. `abstract record WorkflowEvent(EventId, Type: WorkflowEventType, OccurredAt, ProcessId, RootProcessId, ParentProcessId?, SchemeCode, SchemeVersion, ContextKind?, ContextNumber?, TenantId?, ActivityName?, StageName?, Sequence)`; alt tipler dosyadaki liste (`ActivityExitedEvent` süreler taşır, `SlaWarningEvent` threshold/deadline/stage?, `CommandRejectedEvent` reason, `ProcessErroredEvent` exception type/message). `StageEntered`/`StageExited` alt tipleri ve `Subprocess*` tipleri `WorkflowEventType` enum'unda baştan yer alır; üretimleri O-06 / SP-03.
  2. `IWorkflowEventSink` birden fazla kayıtlı olabilir; `CompositeEventSink` hepsini çağırır; bir sink hatası diğerlerini engellemez (log + devam).
  3. `OutboxEventSink`: `IOutboxStore.Enqueue(kind: Event, payload: event JSON)` — ambient uow varsa onun içinde. Teslim: `OutboxWorker` `kind=Event` item'ı `IEventDeliveryHandler` (uygulamanın implement ettiği; message bus, webhook…) ile dağıtır; yoksa item `Done` işaretlenir ve uyarı log (sink kayıtlı ama tüketici yok).
  4. `InProcessEventSink`: `event Action<WorkflowEvent>`; senkron, test ve basit hook'lar için.
  5. `EventDispatcher.PublishAsync(e)` → `Sequence = IOutboxStore.NextSequence(processId)` yalnız outbox sink varsa; composite'e ver.
- **Kabul testi:** composite'te ilk sink fırlatır, ikinci yine çağrılır; outbox sink rollback'te satır yok; event JSON round-trip (polimorfik `[JsonDerivedType]`).

### [ ] O-03 · OpenTelemetry metrikleri ve trace
- **Girdi:** yok (meter tanımı bağımsız); tüketicileri O-01, R-03, R-04, R-12, O-04.
- **Çıktı:** `Observability/Metrics/WorkflowMeter.cs`, `WorkflowActivitySource.cs`
- **Adımlar:**
  1. `Meter("WorkflowEngine")`; instrument'lar dosyadaki tablo + `workflow.action.duration_ms`, `workflow.activity.working_dwell_seconds`, `workflow.outbox.attempt_total`, `workflow.command.rejected_total`.
  2. `ActivitySource("WorkflowEngine")`: `ExecuteCommand`, `TimerFire`, `OutboxItem` span'leri; tag'ler `workflow.process_id`, `workflow.scheme`, `workflow.transition`.
  3. `services.AddWorkflowEngine(...).UseOpenTelemetry()` yalnız kaynakları kaydeder; exporter uygulamanın işi (dokümante).
- **Kabul testi:** `MeterListener` ile dwell histogramına kayıt düştüğü doğrulanır.

### [ ] O-05 · Sorgu API'si
- **Girdi:** O-01, O-04, P-02, P-03.
- **Çıktı:** `Observability/Queries/WorkflowQueries.cs` (+ `WorkflowRuntime` üzerinde delegasyon metotları)
- **Adımlar:**
  1. `GetActivityStaysAsync(processId)` → `IHistoryStore.GetStays` (giriş sırası).
  2. `QueryStaysAsync(StayQuery)` → `PagedResult<ActivityStay>`; `StayQuery` doğrulama (`Size ≤ 500`); `StayQuery.Context: ChangeContext?` süzgeci. `ListByContextAsync` → `IProcessStore.ListByContextAsync` (E-01 imzası; gövde E-03'te doldurulur, burada delegasyon).
  3. `GetOverdueProcessesAsync(schemeCode?, activity?, olderThan, tenantId?)` → `IProcessStore.QueryOverdue(enteredBefore = now - olderThan)` → `OverdueProcess(ProcessId, SchemeCode, Activity, State, Stage?, EnteredAt, StageEnteredAt?, WaitingWall, WaitingWorking)` — `WaitingWorking` takvimle hesaplanır. `stage?` filtresi O-06 ile gelir.
  4. `GetSlaStatusAsync(processId)` → O-04.
  5. `GetStayStatisticsAsync(schemeCode, activity, from, to)` → p50/p95/avg wall ve working (SQL `percentile_cont`; InMemory'de bellek içi) — raporlama için hazır istatistik.
- **Kabul testi:** 20 stay ile p95 hesabı; overdue listesi `olderThan` sınırını doğru uygular.
