# Process Instance (Süreç Örneği)

## Tanım
Bir şemanın çalışan tek kopyası. Kendi mevcut activity'si, parametreleri, geçmişi ve status'u vardır. Idle iken hiçbir kaynak tutmaz; yalnız DB satırıdır.

## Referans ne yapıyor
- Kimlik: `ProcessId`, `SchemeId`, `SchemeCode`, `RootProcessId`, `ParentProcessId`, `TenantId`.
- Konum: `CurrentActivityName`, `CurrentState`, `PreviousState/Activity` (+ `ForDirect` / `ForReverse` varyantları).
- Yürütme bağlamı: `ExecutedActivity`, `ExecutedTransition`, `CurrentCommand`, `ExecutedTimer`, `IsPreExecution`.
- Kimlik: `IdentityId`, `ImpersonatedIdentityId`.
- Status: `Initialized → Running ⇄ Idled`; `Running → Finalized | Terminated | Error`.

## Biz ne yapıyoruz
- Aynı alanlar ve aynı status makinesi.
- Eklenen: `Version` (optimistic concurrency), `LockedBy` / `LockedUntil` (lease), `SchemeVersion` (SemVer, `SchemeVersion` tipi; bkz. [Versioning](versioning.md)), `CurrentActivityEnteredAt`, `CurrentStage` / `CurrentStageEnteredAt` ([Stage](stage.md)), `NestingLevel` ([Subprocess](subprocess.md); `RootProcessId`/`ParentProcessId` referansta da var), `ContextKind` / `ContextNumber` (süreç hangi değişiklik paketi / geçiş bağlamında açıldı; child'lara miras; [Change Package](change-package.md)).

## Status makinesi
| Status | Anlamı | Komut/timer kabul eder? |
|---|---|---|
| Initialized | Oluşturuldu, initial activity'de | Evet |
| Running | Yürütülüyor (geçerli lease ile) | Hayır (ConcurrencyException) |
| Idled | Bekliyor | Evet |
| Finalized | Final activity'de durdu | Hayır |
| Terminated | Hata; devam yolu yok | Hayır |
| Error | Hata; komut veya timer ile devam edebilir | Evet |

- Hata sonrası: mevcut activity'den komut/timer çıkışı varsa `Error`, yoksa `Terminated`.
- `Finalized`, `Terminated`, `Error` → `SetState` / `SetActivity` / `Resume` ile `Running`'e dönebilir.
- `Running` + süresi dolmuş lease = yetim; recovery politikası uygulanır (MVP: `Error`/`Terminated` kuralı; v2: `IProcessRestorer`).

## Tablo (`WorkflowProcessInstance`)
```
ProcessId, SchemeId, SchemeCode, SchemeVersion, RootProcessId, ParentProcessId, NestingLevel, TenantId,
ContextKind, ContextNumber,
Status, CurrentActivityName, CurrentState, CurrentActivityEnteredAt, CurrentStage, CurrentStageEnteredAt,
PreviousActivityName, PreviousState, PreviousActivityForDirect, PreviousStateForDirect,
PreviousActivityForReverse, PreviousStateForReverse,
Parameters (jsonb), Version, LockedBy, LockedUntil, CreatedAt, UpdatedAt
```

## MVP durumu
Tam kapsamda.

## İlişkili
[Scheme](scheme.md) · [Activity](activity.md) · [Workflow Runtime](workflow-runtime.md) · [Observability](observability.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md).

### [ ] R-02 · ProcessInstance ve ProcessStatus
- **Girdi:** K-04 (`SchemeDefinition`), K-06 (`ParameterBag`), P-02 (`IProcessStore`).
- **Çıktı:** `Runtime/Model/ProcessInstance.cs`, `ProcessStatus.cs`, `ProcessInstanceRecord.cs` (DB satırı), `ProcessInstanceLoader.cs`
- **Adımlar:**
  1. `ProcessInstanceRecord` — tablo sütunlarıyla bire bir (dosyadaki tablo). `sealed record`, `with` ile güncellenir.
  2. `ProcessInstance` (çalışma nesnesi): `Record`, `Scheme: SchemeDefinition`, `Parameters: ParameterBag`, `CurrentActivity: ActivityDefinition`, türetilmiş `CurrentState`, yürütme bağlamı (`ExecutedActivity`, `ExecutedTransition`, `CurrentCommand`, `ExecutedTimer`, `IdentityId`, `ImpersonatedIdentityId`), `IsSchemeInactive` (instance'ın `schemeId`'si pasif veya süpersede edilmiş).
  3. `ProcessStatus { Initialized, Running, Idled, Finalized, Terminated, Error }` + yardımcılar: `AcceptsCommands()` (Initialized, Idled, Error), `CanResume()` (Finalized, Terminated, Error, Idled).
  4. `ProcessInstanceLoader.LoadAsync(processId, ct)`: `IProcessStore.Get` → `ISchemeStore.GetById(record.SchemeId)` (cache) → `ParameterBag` jsonb'den → `ProcessInstance`. Yoksa `ProcessNotFoundException`.
  5. `ApplyTransition(TransitionDefinition t, DateTimeOffset now)`: `Previous*` alanlarını classifier'a göre doldur (`Direct` → `*ForDirect`, `Reverse` → `*ForReverse`, her durumda `PreviousActivity/State`), `CurrentActivityName = t.To`, `CurrentActivityEnteredAt = now`; `Scheme.StageOf(t.To)?.Name != CurrentStage` ise `CurrentStage` güncellenir ve `CurrentStageEnteredAt = now` (aynı stage'de kalınırsa dokunulmaz). Türetilmiş `StageChanged` bayrağı O-06'ya döner.
  6. `NestingLevel` record'da (`0` kök); `IsChild => ParentProcessId != null`.
- **Kabul testi:** `ApplyTransition` Direct/Reverse/NotSpecified için previous alanları tablo testi; `AcceptsCommands` her status için; stage değişen/değişmeyen geçişte `CurrentStageEnteredAt` davranışı.

### [ ] R-15 · Status geçişleri ve hata kuralı
- **Girdi:** R-02, R-03.
- **Çıktı:** `Runtime/Execution/StatusResolver.cs`
- **Adımlar:**
  1. `AfterChain(instance)`: `CurrentActivity.IsFinal` → `Finalized`, değil → `Idled`.
  2. `OnUnhandledError(instance)`: `GetOutgoing(current)` içinde Command trigger varsa **veya** `ITimerStore.HasActive(processId)` → `Error`; yoksa `Terminated`. `ProcessErrored`/`ProcessTerminated` event, hata detayı event payload'ında.
  3. `OnLeaseExpired(record)` (R-05'ten): aynı kural; `LeaseExpired` event.
  4. `Finalized`/`Terminated` sonucunda `StageStayWriter.OnFinalAsync` (O-06) çağrılır; `ParentProcessId != null` ise `SubprocessSignal` kancası (SP-03, v1.1'e kadar no-op).
- **Kabul testi:** final → Finalized; komut çıkışı olan activity'de hata → Error; çıkışsız → Terminated.

### [ ] R-16 · SetState / SetActivity / Resume
- **Girdi:** R-02, R-03, R-11.
- **Çıktı:** `WorkflowRuntime.SetStateAsync`, `SetActivityWithExecutionAsync`, `SetActivityWithoutExecutionAsync`, `ResumeAsync`
- **Adımlar:**
  1. `SetStateAsync(SetStateParams{ProcessId, State, IdentityId?, PreventExecution=false, Persistent/Temporary params})`: `scheme.Activities.Single(a => a.State == State && a.IsForSetState)` yoksa `ActivityNotFoundException`; lease al; stay kapat/aç (`EnteredVia = SetState`); `PreventExecution=false` → implementation çalıştır + auto zincir; `true` → yalnız konum yaz, status `Idled`/`Finalized`. **Rule kontrolü yok** (dokümante).
  2. `SetActivityWith/WithoutExecutionAsync(activityName, …)`: `IsForSetState` gerekmez; gerisi aynı.
  3. `ResumeAsync(ResumeParams{ProcessId, FromActivity?})`: implementation çalıştırılmaz; yalnız auto transition'lar değerlendirilir; `CanResume()` değilse `InvalidOperationException`.
  4. Üçü de `Finalized/Terminated/Error` → `Running` → sonuç status.
- **Kabul testi (Scenarios):** Error'daki süreç SetState("Under Review") → Review, Idled; PreventExecution → action çalışmaz; Resume auto transition'ı izler.
