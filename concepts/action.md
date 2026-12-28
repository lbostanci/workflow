# Action (Eylem)

## Tanım
Activity'ye girişte çalışan uygulama kodu: e-posta gönder, API çağır, iş verisini güncelle. Motor yan etkilerin **exactly-once** çalışmasını garanti edemez; bunun için outbox modu vardır.

## Referans ne yapıyor
- `IWorkflowActionProvider`: `ExecuteAction(name, processInstance, runtime, parameter)` — string ad, string parametre.
- Activity `Implementation` içinde `Order`'a göre senkron zincir.
- At-least-once; idempotency uygulamanın işi.

## Biz ne yapıyoruz
İki mod, action referansı üzerinde `mode` ile seçilir:

| Mod | Ne zaman çalışır | Garanti | Kullanım |
|---|---|---|---|
| `inline` (varsayılan) | Geçiş transaction'ı içinde, senkron | At-least-once; hata exception handler'a düşer | Hızlı, iç işlemler; idempotent olmalı |
| `outbox` | Geçiş ile **aynı transaction'da** `WorkflowOutbox` tablosuna yazılır; ayrı worker çalıştırır | Geçiş kaydedildiyse action mutlaka denenir; retry + backoff; tükenince `OutboxItemFailed` event | Dış sistem çağrıları, bildirimler |

- Action'lar `IWorkflowAction` implementasyonu, DI'dan çözülür; registry string ad → tip eşlemesi.
- `async` + `CancellationToken` zorunlu (`ExecutionTimeout` bununla çalışır).
- Parametre JSON nesnesi, `ActionContext.Parameter` olarak gelir.

## Alanlar
```json
{ "order": 0, "action": { "name": "NotifyReviewer", "parameter": { "channel": "email" } }, "mode": "outbox",
  "retry": { "maxAttempts": 5, "backoff": "exponential", "initialDelay": "10 s" } }
```

## Arayüz
```csharp
public interface IWorkflowAction
{
    Task ExecuteAsync(ActionContext ctx, CancellationToken ct);
}
```

## Outbox worker
- Her node'da çalışır; kilitli batch claim (`ISqlDialect.ClaimOutbox`; timer worker ile aynı desen).
- Process başına `sequence` sırası korunur.
- Action çalışırken instance **kilitlenmez**; action instance parametresi yazmak isterse `WorkflowRuntime.SetPersistentParameterAsync` ile optimistic update yapar (`false` dönerse geçiş sürüyordur, kısa bekleyip tekrar dener; `ActionContext.Parameters.Set` outbox modunda **kullanılamaz**, `InvalidOperationException`).
- `Auto` transition yalnız geçiş zincirinde değerlendirilir; outbox action sonucu süreci **kendiliğinden ilerletmez**.

## Dış API çağrısı ve state güncelleme deseni
| Adım | inline | outbox |
|---|---|---|
| Çağrı | geçiş transaction'ı içinde, `ExecutionTimeout` ile | ayrı worker'da, retry/backoff ile; süreç bu sırada `Idled` |
| Sonucu yazma | `ctx.Parameters.Set("CreditOk", true, Persistent)` → aynı transaction'da kaydedilir | `runtime.SetPersistentParameterAsync(processId, "CreditOk", true, ct)` → optimistic, `Version++` |
| Süreci ilerletme | aynı activity'den çıkan `Auto` transition'lar (`CreditOk == true` / `Otherwise`) zincirde çalışır | `Command` tetikleyicili transition (örn. `CreditCheckCompleted`, restriction `system` aktörü) + `runtime.ExecuteCommandAsync(cmd, "system", ct)`; webhook'la dönen API'de aynı iki çağrıyı callback endpoint'i yapar |
| Hata | `exceptionsHandlers` (`Retry`, `SetActivity`, `SetState`, `Ignore`) | `retry` tükenince `OutboxItemFailed` event, süreç activity'de kalır; operatör `SetState` |
| Idempotency | uygulamanın; anahtar `processId` + `transition` | uygulamanın; anahtar `processId` + outbox kayıt kimliği (`ActionContext.OutboxItemId`) |
Kural: dış sisteme giden her çağrı `outbox`; yalnız motor içi, hızlı ve idempotent işler `inline`.

Çoğu dış çağrı için kod yazmak gerekmez: yerleşik `HttpCall` action'ı (`client`, `url` şablonu, `body`, `response.map`, `onError`) bu deseni şema parametreleriyle uygular; `SetParameter`, `PublishEvent`, `Log` de yerleşiktir. Bkz. [Builtin Actions](builtin-actions.md).

## MVP durumu
İki mod da MVP'de (karar #9).

## İlişkili
[Activity](activity.md) · [Persistence](persistence.md) · [Observability](observability.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md).

### [ ] R-11 · Inline action çalıştırıcı
- **Girdi:** K-12 (`IWorkflowAction`, `ActionContext`, `IActionResolver`).
- **Çıktı:** `Runtime/Actions/ActionRunner.cs`
- **Adımlar:**
  1. `RunImplementationAsync(ActivityDefinition act, ProcessInstance pi, CancellationToken ct)`: `Implementation` `Order` sırasına göre; `Mode == Inline` → `IActionResolver.Resolve(name).ExecuteAsync(ctx, ct)`; `Mode == Outbox` → `IOutboxStore.Enqueue` (R-12).
  2. `ActionContext.Parameters` yazılabilir; yazılanlar `ParameterBag.Dirty`'e düşer ve geçiş transaction'ında kaydedilir.
  3. Her action süresi `workflow.action.duration_ms` histogramına (etiket: scheme, activity, action, mode).
  4. Exception → `ExceptionHandlerRunner` (R-06).
- **Kabul testi:** sıra korunur (3 action, çağrı listesi); inline action parametre yazar → DB'de görünür.

### [ ] R-12 · Outbox: enqueue + worker
- **Girdi:** P-06 (`IOutboxStore`), R-04 (worker altyapısı), K-12.
- **Çıktı:** `Runtime/Outbox/OutboxWorker.cs`, `OutboxItem.cs`, `OutboxOptions.cs`
- **Adımlar:**
  1. `OutboxItem(Id, ProcessId, Sequence, Kind: Action|Event, Payload: JsonElement, Attempts, NextAttemptAt, ClaimedBy?, ClaimedUntil?, Status: Pending|Done|Failed, TenantId?)`.
  2. Enqueue (R-11'den): payload `{ actionName, parameter, activity, snapshotOfSystemParams }`; `Sequence = IOutboxStore.NextSequence(processId)` — aynı transaction'da.
  3. Worker: `ClaimDueAsync(batch, nodeId, lease)` → her item için **process başına sıra**: aynı processId'nin daha küçük `Sequence`'lı Pending item'ı varsa bu item atlanır (claim bırakılır).
  4. Action çalıştır: `IActionResolver.Resolve(name).ExecuteAsync(ctx)`; ctx için instance **yüklenir ama kilitlenmez**; parametre yazımı `IProcessStore.UpdateParametersWithVersion` ile optimistic.
  5. Başarı → `MarkDone`. Hata → `Attempts++`, `NextAttemptAt = now + backoff(attempt)` (exponential, `RetryPolicy` action'da verilmişse o; yoksa `OutboxOptions.DefaultRetry`). `Attempts >= Max` → `MarkFailed` + `OutboxItemFailed` event.
  6. Metrikler: `workflow.outbox.pending`, `workflow.outbox.failed` gauge (periyodik sayım), `workflow.outbox.attempt_total` counter.
- **Kabul testi:** geçiş commit olmadan outbox satırı görünmez (transaction testi); worker 2 node simülasyonunda aynı item iki kez çalışmaz; 3 hata → Failed + event; sıra: aynı process için item2, item1 bitmeden çalışmaz.
