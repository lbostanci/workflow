# Condition (Koşul)

## Tanım
Transition'ın **şu an** ateşlenebilir olup olmadığını veriye göre belirleyen bekçi. ([Rule](actor-rule.md) ise **kimin** ateşleyebileceğini belirler.)

## Referans ne yapıyor
Dört tip: `Always`, `Action` (kayıtlı C# metodu, bool döner; `ResultOnPreExecution`), `Expression`, `Otherwise`. Birden fazla condition `And`/`Or` ile birleşir.

## Biz ne yapıyoruz
- Aynı dört tip.
- `Action` tipi `IWorkflowCondition` arayüzünü implement eden DI kayıtlı sınıf; referans nesne (`{ "name", "parameter" }`).
- `Expression` tipi pluggable motor — bkz. [Expression](expression.md).

## Alanlar
```json
{ "type": "Always" }
{ "type": "Action", "action": { "name": "IsHighRisk", "parameter": { "threshold": 0.8 } }, "resultOnPreExecution": true }
{ "type": "Expression", "engine": "dynamicexpresso", "expression": "Amount > 1000 && Owner.Role == \"Manager\"" }
{ "type": "Otherwise" }
```

## Arayüz
```csharp
public interface IWorkflowCondition
{
    Task<bool> CheckAsync(ConditionContext ctx, CancellationToken ct);
}
```

## Davranış
- Timer ateşlendiğinde condition yeniden değerlendirilir; geçmezse timer tüketilir, süreç ilerlemez.
- Seçim sırası: [Transition](transition.md) §Seçim algoritması.

## MVP durumu
Tam kapsamda.

## İlişkili
[Transition](transition.md) · [Expression](expression.md) · [Actor / Rule](actor-rule.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md).

### [ ] K-12 · Extensibility arayüzleri
- **Girdi:** K-06 (`ParameterBag`), `IWorkCalendar` (K-00).
- **Çıktı:** `Core/Abstractions/IWorkflowCondition.cs`, `IWorkflowAction.cs`, `IRuleProvider.cs`, `IExpressionEvaluator.cs`, `IWorkflowEventSink.cs`, `EvaluationContext.cs`, `ConditionContext.cs`, `ActionContext.cs`, `RuleContext.cs`
- **Adımlar:**
  1. `EvaluationContext(ParameterBag Parameters, SystemParameters System, IWorkCalendar Calendar)` — expression'lara verilen sözlük: `Parameters` + `System` birleşik, `Now` dahil.
  2. `ConditionContext : EvaluationContext` + `TransitionDefinition Transition`, `NamedReference Reference`.
  3. `ActionContext : EvaluationContext` + `ProcessInstanceInfo Process` (ProcessId, SchemeCode, CurrentActivity, IdentityId…), `NamedReference Reference`, `IParameterWriter Parameters` (Set yetkisi; outbox modunda `Set` → `InvalidOperationException`), `ActionMode Mode`, `Guid? OutboxItemId` (yalnız outbox; idempotency anahtarı).
  4. `RuleContext : EvaluationContext` + `ProcessInstanceInfo`, `NamedReference Reference`.
  5. Arayüzler dosyadaki imzalarla; hepsinde `CancellationToken ct` son parametre.
  6. `IConditionResolver`, `IActionResolver`, `IRuleProviderResolver`, `IExpressionEvaluatorResolver` — ad → implementasyon (`GetRequiredKeyedService`).
- **Kabul testi:** derleme + resolver'ların bilinmeyen ad için `WorkflowException("… not registered")` fırlatması.

### [ ] K-14 · ConditionEvaluatorPipeline
- **Girdi:** K-12.
- **Çıktı:** `Core/Execution/ConditionEvaluatorPipeline.cs`
- **Adımlar:**
  1. `EvaluateAsync(ConditionDefinition c, ConditionContext ctx, ct) : bool` — `Always` → true; `Otherwise` → burada değerlendirilmez (selector özel işler); `Action` → `IConditionResolver.Resolve(name).CheckAsync`; `Expression` → `IExpressionEvaluatorResolver.Resolve(engine ?? default).EvaluateAsync<bool>`.
  2. `EvaluateAllAsync(transition, ctx, ct)` — `ConditionsConcatenation` ile kısa devreli birleştirme.
  3. Expression hatası → `ExpressionException(transition, expression, inner)`; selector bunu yukarı taşır (geçiş yapılmaz, status hata akışı).
- **Kabul testi:** NSubstitute ile sahte evaluator; And/Or kısa devre çağrı sayısı doğrulanır.
