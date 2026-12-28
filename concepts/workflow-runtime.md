# Workflow Runtime (Motor)

## Tanım
Şemayı yükleyen, instance oluşturan, komut/timer işleyen, geçişleri yürüten ve kaydeden merkezi nesne. Uygulamaya DI ile gömülür; ayrı servis yok.

## Referans ne yapıyor
- `WorkflowRuntime` tek nesne; tek-sunucu varsayılan, çoklu-sunucu ücretli.
- API: `CreateInstanceAsync`, `GetAvailableCommandsAsync`, `ExecuteCommandAsync`, `SetStateAsync`, `SetActivityWith/WithoutExecutionAsync`, `ResumeAsync`, `GetProcessStatusAsync`, `GetCurrentActivityNameAsync`, `GetCurrentStateNameAsync`, `SetSchemeIsObsoleteAsync`, `UpdateSchemeIfObsoleteAsync`, `PreExecuteAsync`.

## Biz ne yapıyoruz
- **Stateless**: bellekte yalnız şema cache'i (`schemeId` immutable → invalidation yok; `SchemeRef → aktif versiyon listesi` kısa TTL, `SchemeResolver` içinde; bkz. [Versioning](versioning.md)).
- Her node aynı kodu çalıştırır; ölçekleme = node sayısı.
- Çoklu node koordinasyonu çekirdekte: `Version`, lease, SKIP LOCKED, heartbeat tablosu.
- Aynı API yüzeyi + gözlemlenebilirlik sorguları (bkz. [Observability](observability.md)).

## API
```csharp
Task<ProcessInstance> CreateInstanceAsync(CreateInstanceParams p, CancellationToken ct);
Task<IReadOnlyList<WorkflowCommand>> GetAvailableCommandsAsync(Guid processId, string identityId, CancellationToken ct);
Task<ExecuteResult> ExecuteCommandAsync(WorkflowCommand cmd, string identityId, CancellationToken ct);
Task SetStateAsync(SetStateParams p, CancellationToken ct);              // yalnız isForSetState; rule kontrolü YOK
Task SetActivityWithExecutionAsync(...);  Task SetActivityWithoutExecutionAsync(...);
Task<ExecuteResult> ResumeAsync(ResumeParams p, CancellationToken ct);
Task<ProcessStatus> GetProcessStatusAsync(Guid processId, CancellationToken ct);
Task<string> GetCurrentActivityNameAsync(Guid processId, CancellationToken ct);
Task<string> GetCurrentStateNameAsync(Guid processId, CancellationToken ct);
Task<bool> UpdateSchemeIfInactiveAsync(Guid processId, bool ignoreAutoSchemeUpdate, bool ignoreMajor, CancellationToken ct);
Task<bool> SetPersistentParameterAsync(Guid processId, string name, object? value, CancellationToken ct);  // geçiş dışı yazım (outbox action, webhook); optimistic, instance kilitlenmez
Task<bool> SetPersistentParametersAsync(Guid processId, IReadOnlyDictionary<string, object?> values, CancellationToken ct);
```
`SetPersistentParameter*`: süreç `Running` değilse (`Idled`, `Initialized`, `Error`) parametreyi tek `UpdateParametersAsync(id, snapshot, expectedVersion)` ile yazar, `Version++`, indexed parametre varsa onu da günceller, `ParametersChanged` event'i yayınlar; `Running` ise (lease'li geçiş sürüyor) `false` döner, çağıran kısa süre sonra tekrar dener; `Finalized`/`Terminated` → `ProcessNotMutableException`. Geçiş tetiklemez; süreci ilerletmek ayrı bir `ExecuteCommandAsync` çağrısıdır ("Dış API çağrısı ve state güncelleme" deseni: [Action](action.md)).
`schemeCode` parametreleri tam ad alır: `"finance.invoicing/InvoiceApproval"` (`SchemeRef.Parse`); namespace'siz değer kök namespace demektir. `CreateInstanceParams.SchemeVersion` bir versiyon desenidir (`"1.*"`, yoksa `"*"`), en yüksek aktif versiyona çözülür ([Versioning](versioning.md)). `CreateInstanceParams.Context` (`Change("CHG-1041")` | `Release("R-2026-12")`) verilirse çözümleme önce o paketin/geçişin öğelerine bakar; yalnız `EnvironmentRole = Development` ortamda ([Change Package](change-package.md)). Şema kataloğu işlemleri (kaydet, üzerine yaz, aktif/pasif yap, listele, grant) **`SchemeCatalog`** üzerinden ve yetki kontrolüyle yapılır; runtime'da `SetSchemeIsObsolete` karşılığı **yok**; bkz. [Namespace](namespace.md).

## Geçiş yürütme algoritması
1. Instance yükle. Status `Finalized`/`Terminated` → reddet. `Running` + geçerli lease → `ConcurrencyException`.
2. `Running`'e al, lease yaz (`UPDATE ... WHERE Version = @v`; çakışma → `ConcurrencyException`).
3. Trigger'a uyan outgoing transition'ları bul (command adı / timer adı / auto).
4. Command ise restriction'ları `IRuleProvider` ile değerlendir; geçmeyenleri ele. Hiç kalmazsa `CommandRejected`.
5. Condition seçimi: `Always` → sıralı `Action`/`Expression` → `Otherwise`.
6. Kaynak activity için `ActivityStay.ExitedAt` + süreler yaz; bekleyen timer/SLA kayıtlarını sil; `ActivityExited` event.
7. `Previous*` alanlarını güncelle, `CurrentActivity = To`, `CurrentActivityEnteredAt = now`; yeni `ActivityStay` aç; `ActivityEntered` event.
7a. Stage değişiyorsa (`StageOf(from) != StageOf(to)`): açık `StageStay` kapat + `StageExited`, stage SLA timer'larını sil; yeni `StageStay` aç + `StageEntered`, hedef stage'in SLA eşiklerini kaydet; `CurrentStage*` güncelle. Aynı stage içinde hiçbir şey yapılmaz. (O-06)
7b. Kaynak activity Call Activity ve trigger `Subprocess` değilse: `onParentExit` uygulanır (child'lar `Terminated` veya serbest). (SP-03, v1.1)
8. Hedef `implementation[]` action'larını `order`'a göre çalıştır: `inline` → hemen; `outbox` → kuyruğa yaz. Exception → `exceptionsHandlers`.
8a. Hedef Call Activity ise child record'u aynı transaction'da yarat (`inputs` kopyası); child'ın yürütmesi commit sonrası worker pool'da. (SP-03, v1.1)
9. Hedef activity'nin timer'larını ve SLA eşiklerini kaydet.
10. Persistent parametreler, transition history, outbox kayıtları, event'ler — **tek transaction**, `Version++`.
11. Hedeften çıkan `Auto` transition var mı? Varsa 3–10'u zincirle (worker pool'da).
12. Zincir bitti: final activity ise `Finalized`, değilse `Idled`; lease bırak. `Finalized` ise açık `StageStay` kapanır (O-06); child süreçse parent'a `SubprocessSignal` outbox kaydı (SP-03).
13. Herhangi bir adımda yakalanmamış hata: komut/timer çıkışı varsa `Error`, yoksa `Terminated`; `ProcessErrored`/`ProcessTerminated` event. `Terminated` ise 12'deki stage kapanışı ve child sinyali (`Failed`) uygulanır.

Trigger kaynakları: `Command` (çağıran), `Timer` (TimerWorker), `Auto` (zincir), `Subprocess` (OutboxWorker, `SubprocessSignal` item'ından; v1.1).

## Thread modeli
- Komutlar çağıranın thread'inde; action'lar `async` + `CancellationToken`.
- Timer, SLA, auto-zincir ve outbox işleri `Channel<T>` bounded worker pool'da (`MaxConcurrency` yapılandırılır = backpressure).
- Node rolleri (v2): `AcceptsCommands`, `AcceptsTimers`, `AcceptsOutbox`.

## Konfigürasyon
```csharp
services.AddWorkflowEngine(o =>
{
    o.UsePostgreSql(connStr);
    o.EnvironmentName = "test";  o.EnvironmentRole = EnvironmentRole.Development;   // int: Staging, prod: Production
    o.DefaultExpressionEngine = "ncalc";
    o.AllowedExpressionEngines = ["ncalc", "dynamicexpresso"];
    o.Timers.BatchSize = 50;  o.Timers.PollInterval = TimeSpan.FromSeconds(1);
    o.Workers.MaxConcurrency = 8;
    o.Lease.Duration = TimeSpan.FromMinutes(2);
    o.Events.UseOutboxSink().UseOpenTelemetry();
    o.UseBuiltinActions();                        // SetParameter, HttpCall, PublishEvent, Log (A-01…A-03)
})
.AddAction<NotifyReviewer>()
.AddRuleProvider<RoleRuleProvider>()
.AddSubjectResolver<DirectorySubjectResolver>()   // login kullanıcı → servis/departman (namespace yetkisi)
.AddExpressionEngine<NCalcEvaluator>()
.AddExpressionEngine<DynamicExpressoEvaluator>();
```

## MVP durumu
Tam kapsamda; `PreExecuteAsync`, node rolleri, `IProcessRestorer` v2.

## İlişkili
[Process Instance](process-instance.md) · [Transition](transition.md) · [Timer](timer.md) · [Action](action.md) · [Persistence](persistence.md) · [Observability](observability.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md). Bu dosya Runtime katmanının omurgasıdır; R-03 en kritik görev.

### [ ] R-01 · Runtime iskeleti, options, worker pool, node heartbeat
- **Girdi:** K-12, P-08 (`IRuntimeNodeStore`).
- **Çıktı:** `Runtime/WorkflowRuntime.cs` (boş gövde), `WorkflowEngineOptions.cs`, `Workers/BoundedWorkerPool.cs`, `Node/HeartbeatService.cs`, `DependencyInjection/ServiceCollectionExtensions.cs`
- **Adımlar:**
  1. `WorkflowEngineOptions`: `NodeId` (varsayılan `Environment.MachineName + ":" + Guid`), `Roles: NodeRoles` (flags: `Commands | Timers | Outbox | Sla`, varsayılan `All`), `DefaultExpressionEngine`, `AllowedExpressionEngines`, `Timers { BatchSize=50, PollInterval=1s, MaxPollInterval=30s, MissedThreshold=60s }`, `Outbox { BatchSize=50, PollInterval, DefaultRetry }`, `Workers { MaxConcurrency=8 }`, `Lease { Duration=2m, Heartbeat=30s }`, `AutoUpdateSchemeBeforeGetCommands=false`, `Subprocess { MaxNestingLevel=5, AllowCallActivity=false }` (SP-02 validator okur; SP-03 varsayılanı `true` yapar), `EnvironmentName` (zorunlu; `"test"`, `"int"`, `"prod"`), `EnvironmentRole: EnvironmentRole` (zorunlu; `Development | Staging | Production`; yazma işlemleri ve değişiklik bağlamı yalnız `Development`), `AllowedSourceEnvironments: string[]?` (null = hepsi), `Transfer { MaxPackageBytes = 16 MB }` (E-03 okur). İkisi de yoksa başlangıçta `OptionsValidationException`.
  2. `BoundedWorkerPool`: `Channel<Func<CancellationToken,Task>>` bounded `MaxConcurrency`; `EnqueueAsync` (backpressure), N consumer task; hata loglanır, pool düşmez; `StopAsync` drenaj.
  3. `HeartbeatService : BackgroundService`: `IRuntimeNodeStore.Heartbeat(nodeId, roles, now)` her `Lease.Heartbeat`; `FindExpiredLeases` → R-05.
  4. `services.AddWorkflowEngine(Action<WorkflowEngineOptions>)` → runtime singleton, pool, hosted service'ler (role'e göre: `Timers` yoksa TimerWorker kaydedilmez vb.), `TimeProvider.System`. Zincir uzantıları: `.AddAction<T>()`, `.AddCondition<T>()`, `.AddRuleProvider<T>()`, `.AddExpressionEngine<T>()`, `.AddEventSink<T>()`.
  5. **Node rol ayrımı MVP'ye alındı** (README karar #13).
- **Kabul testi:** pool `MaxConcurrency=2` ile 10 iş, aynı anda ≤2 çalışır; `Roles=Commands` ile host'ta TimerWorker yok.

### [ ] R-03 · TransitionExecutor (geçiş algoritması)
- **Girdi:** R-02, K-11, K-14, K-13, R-11, R-04 (`TimerRegistrar`), O-01 (`StayWriter`), O-02 (event sink), O-04 (`SlaScheduler`), P-09 (`IUnitOfWork`). O-06 (`StageStayWriter`) aynı dalgada yazılır; R-03 onu `IStageStayWriter` arayüzü üzerinden çağırır, O-06 bitmemişse no-op implementasyon.
- **Çıktı:** `Runtime/Execution/TransitionExecutor.cs`, `TriggerMatch.cs`, `ExecuteResult.cs`, `IStageStayWriter.cs` (Abstractions)
- **Adımlar (dosyadaki 13 adımın kod karşılığı):**
  1. `TriggerMatch` — `Command(name)`, `Timer(name)`, `Auto()`, `Subprocess(childId, SubprocessEvent)` (tip burada; üretimi SP-03).
  2. `ExecuteAsync(Guid processId, TriggerMatch trigger, string? identityId, IReadOnlyDictionary<string,(object value, bool persist)>? inputs, ct) : ExecuteResult`.
  3. Yükle (R-02). Status kontrolü: `!AcceptsCommands()` → `ProcessNotAcceptingException`. `Running` ve `LockedUntil > now` → `ConcurrencyException`.
  4. `IProcessStore.AcquireLeaseAsync(processId, expectedVersion, nodeId, until)` — `UPDATE … SET status=Running, locked_by, locked_until, version=version+1 WHERE process_id=@id AND version=@v` → 0 satır → `ConcurrencyException`.
  5. `inputs` → `ParameterBag.Set` (persist→Persistence, değil→Temporary).
  6. `TransitionSelector.SelectAsync` → `null` → `CommandRejected` event (sink), lease bırak (status eski haline), `ExecuteResult{WasExecuted=false}`.
  7. **Transaction başlat** (`IUnitOfWork.BeginAsync`).
  8. `StayWriter.CloseAsync(processId, now, exitedVia: t.Name, exitTrigger, identityId, calendar)` (süreleri hesaplar); `TimerRegistrar.DeleteForProcessAsync` (Transition|Sla|IdleTimeout); `ActivityExited` event (outbox sink aynı transaction).
  9. `instance.ApplyTransition(t, now)`; `StayWriter.OpenAsync(…, enteredVia: t.Name)`; `ActivityEntered` + `TransitionExecuted` event.
  9a. `instance.StageChanged` ise `IStageStayWriter.OnTransitionAsync(instance, from, to, now, enteredVia, exitTrigger, identityId)` (O-06; algoritma 7a).
  9b. Kaynak `IsCallActivity && trigger is not Subprocess` → `ICallActivityHooks.OnParentExitAsync` (SP-03'e kadar no-op; algoritma 7b).
  10. `ActionRunner.RunImplementationAsync(target)` (R-11; exception → R-06; R-07 timeout guard sarmalar).
  10a. `target.IsCallActivity` → `ICallActivityHooks.StartChildAsync` (SP-03'e kadar no-op; MVP'de validator `SCH096` bu yola izin vermez).
  11. `TimerRegistrar.RegisterForActivityAsync(target)`; `SlaScheduler.ScheduleAsync(target)`; `IdleTimeout` varsa kaydı.
  12. `IProcessStore.UpdateAsync(record with {…}, parametersSnapshot, expectedVersion)`; `IHistoryStore.AppendTransitionAsync`; `IndexedParameterWriter` (P-04). **Commit.**
  13. Auto zincir: `GetOutgoing(target).Any(Auto)` → `TriggerMatch.Auto()` ile 6–12 tekrar (aynı çağrı içinde döngü; derinlik limiti `MaxAutoChainDepth=100` → aşılırsa hata).
  14. `StatusResolver.AfterChain` → `Finalized`/`Idled`; `ProcessFinalized` event gerekiyorsa; `Finalized` ise `IStageStayWriter.OnFinalAsync` (O-06); `ReleaseLeaseAsync(status)`.
  15. Herhangi bir adımda yakalanmamış exception → rollback (commit edilmemiş transaction), `StatusResolver.OnUnhandledError`, lease bırak, exception yukarı.
  16. Her geçiş `workflow.transition.duration_ms`.
- **Kabul testi (Scenarios, InMemory):** tam `InvoiceApproval` akışı; auto zincir 3 adım tek çağrıda; condition exception → Error + rollback (parametre değişmemiş); eşzamanlı iki ExecuteCommand → biri `ConcurrencyException`; final → Finalized; stage değişen geçişte `IStageStayWriter.OnTransitionAsync` bir kez, aynı stage içinde hiç çağrılmaz (NSubstitute).

### [ ] R-05 · Lease expiry ve yetim kurtarma
- **Girdi:** R-01, R-15, P-02.
- **Çıktı:** `Runtime/Node/OrphanRecoveryService.cs`
- **Adımlar:** Heartbeat döngüsünde `IProcessStore.FindExpiredLeasesAsync(now, limit)`; her biri için `StatusResolver.OnLeaseExpired` → `Error`/`Terminated`, lease temizle, `LeaseExpired` event. (v2: `IProcessRestorer` ile politika.)
- **Kabul testi:** `LockedUntil` geçmiş `Running` kayıt → bir turda Error; event yayınlandı.

### [ ] R-17 · Pasif şemadan instance göçü
- **Girdi:** P-01, R-02, K-10, V-02 (`SchemeResolver`).
- **Çıktı:** `WorkflowRuntime.UpdateSchemeIfInactiveAsync`, `SchemeMigrator.cs`
- **Adımlar:**
  1. Pasifleştirme runtime'da **yok**; `SchemeCatalog.SetActiveAsync` (V-02) yapar, `SchemeResolver.Invalidate(ref)` çağırır.
  2. `UpdateSchemeIfInactiveAsync(processId, ignoreAutoSchemeUpdate=false, ignoreMajor=false)`: instance yükle; `IsSchemeInactive` değilse (schemeId aktif ve süpersede edilmemiş) `false`; `!ignore && !CurrentActivity.IsAutoSchemeUpdate` → `false`; hedef `SchemeResolver.ResolveAsync(ref, ignoreMajor ? "*" : $"{SchemeVersion.Major}.*", context: instance'ın ContextKind/ContextNumber'ı)` (yoksa `SchemeResolutionException`); hedef `schemeId` aynıysa `false`; **uyumluluk kontrolü**: mevcut activity adı hedefte var mı (yoksa `SchemeMigrationException`); `record with { SchemeId, SchemeVersion }` versiyonlu update; aktif timer'ları yeni şemaya göre yeniden kaydet (adı olmayanları sil). `true`.
  3. `GetAvailableCommandsAsync` başında `AutoUpdateSchemeBeforeGetCommands` ise çağır.
- **Kabul testi:** `1.0.0`'da Review'de bekleyen instance; `1.1.0` aktif, `1.0.0` pasif → `UpdateSchemeIfInactive` → `SchemeVersion = 1.1.0`; `2.0.0` tek aktifken `ignoreMajor=false` → `SchemeResolutionException`, `ignoreMajor=true` → `2.0.0`; Review silinmiş hedef → `SchemeMigrationException`; `1.0.0` üzerine yazılmış (süpersede) → aynı versiyon adlı yeni kayda göç.

### [ ] R-18 · WorkflowRuntime fasadı ve sorgu metotları
- **Girdi:** R-03, R-08, R-09, R-16, R-17, O-05, V-02 (`SchemeResolver`).
- **Çıktı:** `Runtime/WorkflowRuntime.cs` tamamı
- **Adımlar:** `CreateInstanceAsync(CreateInstanceParams{SchemeCode, SchemeVersion = "*", Context: ChangeContext? = null, ProcessId, TenantId?, IdentityId?, Persistent/Temporary params})` → `SchemeRef.Parse(SchemeCode)`, `VersionPattern.Parse(SchemeVersion)` → `Context != null && EnvironmentRole != Development` → `EnvironmentRoleException` → `SchemeResolver.ResolveAsync(ref, pattern, tenant, Context)` (bağlamda paket öğesi varsa o, yoksa en yüksek aktif eşleşme; yoksa `SchemeResolutionException`; namespace yetkisi kontrol edilmez; Execute kapsam dışı, karar #23), record `ContextKind/ContextNumber` doldurulur, record `Initialized`, stay aç (`EnteredVia=Create`), initial activity implementation + auto zincir (R-03 ile `TriggerMatch.Auto()` yolundan), `ProcessCreated` event. `GetProcessStatusAsync`, `GetCurrentActivityNameAsync`, `GetCurrentStateNameAsync` (`IProcessStore.GetHeader` — hafif sorgu). Observability sorguları O-05'e delegasyon. `SetPersistentParameterAsync` / `SetPersistentParametersAsync` "API" bölümündeki semantikle: `GetHeader` → status kontrolü → `IProcessStore.UpdateParametersAsync(id, snapshot, expectedVersion)` (`false` → `false` döner) → `IIndexedParameterStore.UpsertAsync` (şemada `isIndexed` olanlar) → `ParametersChanged` event (O-02; payload: değişen adlar).
- **Kabul testi:** `samples/InvoiceApproval` uçtan uca; `Initialized` → ilk komut → `Idled`; `EnvironmentRole=Staging` + `Context` → `EnvironmentRoleException`; `Context` verilen instance'ın record'unda `ContextNumber` dolu; `R18_SetPersistentParameterOutsideTransition` (Idled süreçte yaz → `true`, `Version` +1, `ParametersChanged`, sonraki komutun condition'ı yeni değeri görür); `R18_SetPersistentParameterWhileRunningReturnsFalse`; `R18_SetPersistentParameterOnFinalizedThrows`.
