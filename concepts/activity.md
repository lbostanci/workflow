# Activity (Adım)

## Tanım
Process instance'ın beklediği kararlı durum. Instance her an tam olarak bir activity'dedir. Activity'ye girişte action'lar çalışır; çıkış bir [Transition](transition.md) ile olur.

## Referans ne yapıyor
- `Name` (benzersiz, büyük/küçük harf duyarlı), `State` (iş durumu; birden çok activity paylaşabilir).
- `IsInitial` (tam bir), `IsFinal` (işaret; çıkış yasak değil), `IsForSetState`, `IsAutoSchemeUpdate`.
- `Implementation` (giriş action'ları, `Order`'a göre), `PreExecutionImplementation` (simülasyon).
- `ExceptionsHandlers`: `Order`'a göre ilk eşleşen; aksiyonlar `SetActivity` / `SetState` / `Retry(n)` / `Ignore`; `*` joker.
- `ExecutionTimeout` (CancellationToken ile iptal), `IdleTimeout` (sürece başka adıma taşır).
- `DisablePersistState / Parameters / TransitionHistory`.

## Biz ne yapıyoruz
- Çekirdek aynen. `State` / `Activity` ayrımı korunur (iş durumu vs fiziksel durum).
- `sla` bloğu eklenir — bkz. [SLA](sla.md). `idleTimeout`'tan farkı: SLA durumu değiştirmez, yalnız event üretir.
- `stage` alanı eklenir — activity'nin ait olduğu [Stage](stage.md); isteğe bağlı, davranışı değiştirmez, raporlama ve stage SLA'sı için.
- `subprocess` bloğu eklenir — activity'yi **Call Activity** yapar: girişte ayrı bir şemadan child instance açılır; bkz. [Subprocess](subprocess.md). Model MVP'de, davranış v1.1.
- `DisablePersist*` ve `preExecutionImplementation` modelde var, MVP'de davranışsız.

## Alanlar
```json
{
  "name": "Review",
  "state": "Under Review",
  "stage": "Approval",
  "isInitial": false,
  "isFinal": false,
  "isForSetState": true,
  "isAutoSchemeUpdate": true,
  "implementation": [
    { "order": 0, "action": { "name": "NotifyReviewer", "parameter": { "channel": "email" } }, "mode": "outbox" }
  ],
  "exceptionsHandlers": [
    { "order": 1, "exceptions": ["System.InvalidOperationException"], "type": "SetActivity", "target": "Failed" },
    { "order": 2, "exceptions": ["*"], "type": "Retry", "retryCount": 3 }
  ],
  "executionTimeout": { "interval": "30 s", "type": "SetState", "target": "Failed" },
  "idleTimeout":      { "interval": "5 wdays", "type": "SetState", "target": "Escalated" },
  "sla": { "expected": "2 wdays", "warnAt": ["50%", "80%"], "breachAt": "100%", "calendar": "default" },
  "annotations": { "owner": "finance" },
  "nestingLevel": 0,
  "subprocess": null
}
```
Call Activity örneği (`subprocess` dolu; alanların açıklaması [Subprocess](subprocess.md)):
```json
{ "name": "CreditCheck", "state": "Checking", "stage": "Approval",
  "subprocess": { "scheme": "CreditCheck", "version": "latest",
                  "inputs": { "Amount": "Amount" }, "outputs": { "CreditResult": "CreditOk" },
                  "onParentExit": "Terminate" } }
```

## Davranış notları
- `isFinal` activity'ye gelinip auto transition ateşlenmezse status `Finalized`.
- `isForSetState` olmadan `SetState` ile hedeflenemez; `SetActivity` bu bayrağı gerektirmez.
- Exception handler bulunmazsa hata genel akışa düşer (bkz. [Process Instance](process-instance.md) status).
- `stage` değişen geçişte `StageExited`/`StageEntered` event'i ve `StageStay` satırı üretilir (O-06); aynı stage içindeki geçişte üretilmez.
- `subprocess` dolu activity'de instance child bitene kadar bekler; çıkış `Subprocess` trigger'lı transition ile (veya komut/timer ile erken çıkış → `onParentExit`).

## MVP durumu
Tam kapsamda (preExecution, DisablePersist* ve `subprocess` davranışı hariç).

## İlişkili
[Transition](transition.md) · [Action](action.md) · [SLA](sla.md) · [Timer](timer.md) · [Stage](stage.md) · [Subprocess](subprocess.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md). Bağımlılık yok; **ilk yapılacak görevlerden**.

### [ ] K-01 · ActivityDefinition modeli
- **Girdi:** yok. `WorkDuration` (K-00) paralel yapılabilir; yoksa geçici `string` kullan, sonra değiştir.
- **Çıktı:** `Core/Model/ActivityDefinition.cs`, `ActionReference.cs`, `ExceptionHandlerDefinition.cs`, `ActivityTimeoutDefinition.cs`, `SlaDefinition.cs`
- **Adımlar:**
  1. `sealed record ActivityDefinition(Name, State?, Stage: string? = null, IsInitial, IsFinal, IsForSetState, IsAutoSchemeUpdate, Implementation: ImmutableArray<ActionReference>, PreExecutionImplementation, ExceptionsHandlers: ImmutableArray<ExceptionHandlerDefinition>, ExecutionTimeout?, IdleTimeout?, Sla?, Annotations: JsonElement?, NestingLevel: int = 0, Subprocess: SubprocessDefinition? = null, DisablePersistState, DisablePersistParameters, DisablePersistTransitionHistory)`. `Stage` K-18'in, `Subprocess` SP-02'nin alanıdır; burada yalnız yer açılır (`SubprocessDefinition` SP-02'ye kadar yoksa alanı ekleme, `// TODO(SP-02)` bırak).
  2. `ActionReference(Order, Action: NamedReference, Mode: ActionMode = Inline, Retry: RetryPolicy?)`; `NamedReference(Name, Parameter: JsonElement?)`.
  3. `ExceptionHandlerDefinition(Order, Exceptions: ImmutableArray<string>, Type: ExceptionHandlerType, Target?, RetryCount?)`; `Matches(Exception ex)` — tam tip adı veya `*`.
  4. `ActivityTimeoutDefinition(Interval: WorkDuration, Type: SetActivity|SetState|Retry, Target?)`.
  5. `SlaDefinition(Expected: WorkDuration, WarnAt: ImmutableArray<SlaThreshold>, BreachAt: SlaThreshold, Calendar?)`; `SlaThreshold` yüzde veya mutlak süre (`"80%"` | `"4 whours"`).
  6. Enum'lar: `ActionMode { Inline, Outbox }`, `ExceptionHandlerType { SetActivity, SetState, Retry, Ignore }`.
- **Kabul testi:** `ExceptionHandlerDefinition.Matches` — tam ad eşleşir, `*` her şeyi, alt sınıf eşleşmez (referansla uyumlu: tam ad).

### [ ] R-06 · Exception handler yürütme
- **Girdi:** R-03 (TransitionExecutor).
- **Çıktı:** `Runtime/Execution/ExceptionHandlerRunner.cs`
- **Adımlar:**
  1. Action zinciri `catch` → handler'ları `Order`'a göre tara, ilk `Matches` kazanır.
  2. `Retry`: aynı activity implementasyonunu `RetryCount` kez tekrar; sayaç `ProcessInstance` üzerinde geçici (Temporary parametre `__retry:<activity>`).
  3. `SetActivity` → `SetActivityWithExecution`; `SetState` → `SetState`; `Ignore` → zincire devam.
  4. Handler yok → exception yukarı, status kuralı (Error/Terminated) uygulanır.
- **Kabul testi (Scenarios):** `InvalidOperationException` → `Failed`'a gider; başka exception 3 retry sonra `Error`.

### [ ] R-07 · Execution & Idle timeout
- **Girdi:** R-03, R-04 (TimerWorker).
- **Çıktı:** `Runtime/Execution/ExecutionTimeoutGuard.cs`; IdleTimeout için `TimerKind.IdleTimeout` kaydı.
- **Adımlar:**
  1. ExecutionTimeout: `CancellationTokenSource.CancelAfter(interval)` action zincirine linked token; `OperationCanceledException` → timeout `Type` uygulanır.
  2. IdleTimeout: activity'ye girişte `ITimerStore.Register(kind: IdleTimeout, next = calendar.Add(now, interval))`; worker ateşleyince `SetActivity/SetState`.
- **Kabul testi:** 100 ms timeout'lu action 1 s uyur → `Failed`; IdleTimeout `TimeProvider` ileri alınarak test.
