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
- `DisablePersist*` ve `preExecutionImplementation` modelde var, MVP'de davranışsız.

## Alanlar
```json
{
  "name": "Review",
  "state": "Under Review",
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
  "nestingLevel": 0
}
```

## Davranış notları
- `isFinal` activity'ye gelinip auto transition ateşlenmezse status `Finalized`.
- `isForSetState` olmadan `SetState` ile hedeflenemez; `SetActivity` bu bayrağı gerektirmez.
- Exception handler bulunmazsa hata genel akışa düşer (bkz. [Process Instance](process-instance.md) status).

## MVP durumu
Tam kapsamda (preExecution ve DisablePersist* hariç).

## İlişkili
[Transition](transition.md) · [Action](action.md) · [SLA](sla.md) · [Timer](timer.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md). Bağımlılık yok; **ilk yapılacak görevlerden**.

### [ ] K-01 · ActivityDefinition modeli
- **Girdi:** yok. `WorkDuration` (K-00) paralel yapılabilir; yoksa geçici `string` kullan, sonra değiştir.
- **Çıktı:** `Core/Model/ActivityDefinition.cs`, `ActionReference.cs`, `ExceptionHandlerDefinition.cs`, `ActivityTimeoutDefinition.cs`, `SlaDefinition.cs`
- **Adımlar:**
  1. `sealed record ActivityDefinition(Name, State?, IsInitial, IsFinal, IsForSetState, IsAutoSchemeUpdate, Implementation: ImmutableArray<ActionReference>, PreExecutionImplementation, ExceptionsHandlers: ImmutableArray<ExceptionHandlerDefinition>, ExecutionTimeout?, IdleTimeout?, Sla?, Annotations: JsonElement?, NestingLevel: int = 0, DisablePersistState, DisablePersistParameters, DisablePersistTransitionHistory)`.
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
