# Command (Komut)

## Tanım
Dışarıdan (kullanıcı veya sistem) çağrılan adlandırılmış eylem. Bir transition'ın `Command` trigger'ı bu ada referans verir. `GetAvailableCommands` o anki activity'den çıkan, rule'lardan geçen komutları döner.

## Referans ne yapıyor
- Şemada `<Commands>` altında; `InputParameters` ile şema parametrelerine bağlanır.
- `WorkflowCommand.SetParameter(name, value, persist)` — varsayılan `persist: false`.
- `ExecuteCommand` → runtime transition arar, rule ve condition kontrolü yapar.

## Biz ne yapıyoruz
- Aynı. `inputParameters` içinde `isRequired` ve `defaultValue`.
- Gelen parametre `isPersistent: true` ise `Persistence` amacıyla kaydedilir, değilse geçiş süresince `Temporary`.
- Reddedilen komut (rule / condition / status) `CommandRejected` event'i üretir — bkz. [Observability](observability.md).

## Alanlar
```json
{
  "name": "Approve",
  "inputParameters": [
    { "name": "Comment", "isRequired": false, "isPersistent": true },
    { "name": "ApprovedAmount", "isRequired": true, "isPersistent": true }
  ],
  "localizedName": { "tr": "Onayla", "en": "Approve" }
}
```

## Runtime çağrısı
```csharp
var cmd = await runtime.GetAvailableCommandsAsync(processId, identityId);
var approve = cmd.First(c => c.Name == "Approve");
approve.SetParameter("ApprovedAmount", 950m, persist: true);
await runtime.ExecuteCommandAsync(approve, identityId);
```

## MVP durumu
Tam kapsamda.

## İlişkili
[Transition](transition.md) · [Parameter](parameter.md) · [Actor / Rule](actor-rule.md) · [Workflow Runtime](workflow-runtime.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md).

### [ ] K-05 · CommandDefinition modeli
- **Girdi:** yok.
- **Çıktı:** `Core/Model/CommandDefinition.cs`, `CommandInputParameter.cs`
- **Adımlar:** `CommandDefinition(Name, InputParameters: ImmutableArray<CommandInputParameter>, LocalizedName: IReadOnlyDictionary<string,string>?)`; `CommandInputParameter(Name, IsRequired = false, IsPersistent = false, DefaultValue: JsonElement?)`.
- **Kabul testi:** JSON round-trip.

### [ ] R-08 · WorkflowCommand ve GetAvailableCommands
- **Girdi:** R-02 (`ProcessInstance` yükleme), K-13.
- **Çıktı:** `Runtime/Commands/WorkflowCommand.cs`, `WorkflowRuntime.GetAvailableCommandsAsync`
- **Adımlar:**
  1. `WorkflowCommand` — `ProcessId`, `Name`, `Definition`, `Parameters` (dict), `SetParameter(name, value, persist=false)`, `Validate()` (required kontrolü).
  2. `GetAvailableCommandsAsync(processId, identityId, ct)`: instance yükle; status `Finalized/Terminated` → boş; `IsSchemeObsolete && AutoUpdateBeforeGetCommands` → `UpdateSchemeIfObsolete`; outgoing Command-trigger transition'ları al; `RestrictionEvaluator` ile filtrele; benzersiz command adlarına indir; `WorkflowCommand` listesi döndür.
  3. Condition **değerlendirilmez** (referansla uyumlu: komut listesi yetkiye göredir, koşula göre değil).
- **Kabul testi:** Manager → `Approve` görür; başkası görmez; `Finalized` → boş.

### [ ] R-09 · ExecuteCommand
- **Girdi:** R-03 (TransitionExecutor), R-08.
- **Çıktı:** `WorkflowRuntime.ExecuteCommandAsync`
- **Adımlar:**
  1. `cmd.Validate()`; instance yükle; `TriggerMatch.Command(cmd.Name)`.
  2. Komut parametrelerini instance'a yaz: `IsPersistent` → `Persistence`, değil → `Temporary`.
  3. `TransitionExecutor.ExecuteAsync(instance, trigger, identityId)`; `null` transition → `CommandRejected` event + `CommandNotAvailableException`.
  4. `ExecuteResult(ProcessId, WasExecuted, NewActivity, NewState, Status)`.
- **Kabul testi (Scenarios):** `samples/InvoiceApproval` — Submit → Review; Approve(Amount=500) → Approved; Approve(Amount=50000) → DirectorReview; yetkisiz Approve → exception + event.
