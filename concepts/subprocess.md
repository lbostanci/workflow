# Subprocess (Alt Süreç)

## Tanım
Bir parent instance'ın başka bir instance'ı başlatıp sonucunu beklemesi. İki biçimi var:
- **Call Activity (bileşen)** — bir activity, **ayrı bir şemayı** bileşen olarak çağırır: girişte o şemadan child instance açılır, child bitince parent'ta `Subprocess` trigger'lı transition ateşler. Yeniden kullanılabilir alt süreçler ("kredi kontrolü", "belge doğrulama") bu yolla her stage'in arkasına takılır. Bkz. [Stage](stage.md).
- **Fork (paralel child)** — referansın modeli: aynı şema içinde `nestingLevel` ile paralel child'lar, merge ile toplanır. v2.

## Referans ne yapıyor
- Ayrı şema değil; aynı şema içinde `nestingLevel`. Fork transition (`isFork`) alt seviyeden üst seviyeye geçişte child oluşturur (`Start`), geri geçişte merge eder (`Finalize`).
- `SubprocessStartupType`: SameThread / AnotherThread / TimerQueue.
- Parametre: `StartupParameterCopyStrategy` (All / None / List), `FinalizeParameterMergeStrategy` (Overwrite / OnlyNull / List).
- Parent state kontrolü: parent subprocess'in var olamayacağı activity'ye geçerse child silinir (`DisableParentStateControl` ile kapatılır).
- `MergeViaSetState`: finalize'da parent'ı zorla hedef activity'ye taşı.
- Ayrı şemayı gömmek için Inline Activity (build adımında kopyalanır).

## Biz ne yapıyoruz
- **Bileşen modeli = ayrı şemaya referans** (karar #20). Inlining (kopyalama) yok: alt şema kendi versiyonuyla yaşar, kendi `ActivityStay`/SLA kayıtlarını üretir, birden çok parent şemada kullanılır.
- Call Activity **modeli ve validator'ı MVP'de** (SP-02); **davranışı MVP'nin hemen ardından v1.1** (SP-03, karar #21). MVP'de call activity içeren şema kaydı `SCH096 "call activity not supported in this version"` ile reddedilir; bayrak `AllowCallActivity` SP-03 ile kaldırılır.
- Fork alanları MVP'de yalnız model (SP-01); davranış v2 (SP-04).
- Child, parent'ın transaction'ında **kayıt** olarak yaratılır; **yürütmesi** (initial activity action'ları + auto zincir) commit sonrası worker pool'da başlar. Parent `Idled` kalır.
- Child'ın bitişi parent'a **outbox** üzerinden iletilir (`kind: SubprocessSignal`, child'ın final transaction'ında yazılır): at-least-once; parent artık o activity'de değilse sinyal loglanıp düşer (SLA'nın bayat timer kuralıyla aynı).

## Alanlar — Call Activity
Activity üzerinde `subprocess` bloğu:
```json
{
  "name": "CreditCheck", "state": "Checking", "stage": "Approval",
  "subprocess": {
    "scheme": "CreditCheck",
    "version": "1.1.*",
    "inputs":  { "Amount": "Amount", "CustomerId": "OwnerId" },
    "outputs": { "CreditResult": "CreditOk" },
    "onParentExit": "Terminate"
  }
}
```
| Alan | Anlam |
|---|---|
| `scheme` | Çağrılan şemanın tam adı `namespace/code`; namespace yoksa çağıranın namespace'i varsayılır (`SchemeRef.WithDefaultNamespace`). Aynı tenant'ta (veya tenant'sız) kayıtlı ve çağırana **görünür** olmalı (`visibility`, `SCH097`; bkz. [Namespace](namespace.md)). |
| `version` | Versiyon deseni: `"1.1.3"` sabit, `"1.1.*"` / `"1.*"` / `"*"` desene uyan **en yüksek aktif** versiyon; yoksa `"*"`. Child yaratılırken çözülür ve `schemeId` sabitlenir; sonradan aktif küme değişse çalışan child etkilenmez. Pasif versiyon sabit desende bile seçilmez. Bkz. [Versioning](versioning.md). |
| `inputs` | `childParam: parentParam` ad eşlemesi. Child'ın Persistence parametrelerine kopyalanır. `"*": "*"` tüm Persistence parametrelerini aynı adla kopyalar. |
| `outputs` | `parentParam: childParam`. Child tamamlandığında parent'a kopyalanır; parent'ın `Subprocess` transition condition'ları bu değerleri okur. |
| `onParentExit` | Parent child bitmeden bu activity'den çıkarsa: `Terminate` (varsayılan) child `Terminated` olur; `Detach` child yaşar, sinyali yok sayılır. |

Transition trigger'ı:
```json
{ "name": "CreditCheck_Done", "from": "CreditCheck", "to": "Review",
  "trigger": { "type": "Subprocess", "event": "Completed" },
  "conditions": [ { "type": "Expression", "engine": "ncalc", "expression": "CreditOk = true" } ] },
{ "name": "CreditCheck_Failed", "from": "CreditCheck", "to": "Rejected",
  "trigger": { "type": "Subprocess", "event": "Failed" },
  "conditions": [ { "type": "Always" } ] }
```
`event`: `Completed` = child `Finalized`; `Failed` = child `Terminated`. Child `Error`'a düşerse parent'ta transition **yok**, yalnız `SubprocessErrored` event'i (child komut/timer ile kurtulabilir).

## Davranış — Call Activity yaşam döngüsü (SP-03)
1. Parent call activity'ye girer; `implementation[]` action'ları normal çalışır.
2. Aynı transaction'da child `ProcessInstanceRecord` yaratılır: `ParentProcessId = parent`, `RootProcessId = parent.RootProcessId`, `NestingLevel = parent.NestingLevel + 1`, `ContextKind/ContextNumber` = parent'ınki (miras; call activity kendi bağlamını seçemez), `SchemeId` = `SchemeResolver.ResolveAsync(scheme, version, context: parent'ın bağlamı)` (bağlamda paket öğesi varsa o, yoksa en yüksek aktif eşleşme; yoksa `SchemeResolutionException` → parent `Error`, `SubprocessResolutionFailed` event), `inputs` kopyalanır, `Status = Initialized`. `NestingLevel > MaxNestingLevel (5)` → `SubprocessDepthException`.
3. Commit sonrası child'ın initial zinciri worker pool'da `TriggerMatch.Auto()` ile koşar (R-18 `CreateInstance` yolu).
4. Child `Finalized`/`Terminated` olunca (`StatusResolver`), child'ın final transaction'ında `IOutboxStore.Enqueue(kind: SubprocessSignal, payload: { parentId, childId, event })`.
5. `OutboxWorker` sinyali `TransitionExecutor.ExecuteAsync(parentId, TriggerMatch.Subprocess(childId, event))` ile işler: parent hâlâ call activity'de ve `CurrentActivityEnteredAt` child'ın `CreatedAt`'inden eski değilse `outputs` parent'a yazılır, transition seçimi normal algoritmayla yapılır. Değilse sinyal `Done` + log.
6. Parent call activity'den başka yolla çıkarsa (komut, timer, SetState, Terminate) `onParentExit` uygulanır; `Terminate` child için `ProcessTerminated` event (`reason: ParentExited`), child'ın açık stay'leri kapanır, timer'ları silinir.
7. `UpdateSchemeIfInactive` parent'ı taşırken child'lara dokunmaz.

## MVP durumu
SP-01 ve SP-02 MVP'de; SP-03 v1.1; SP-04 v2.

## İlişkili
[Stage](stage.md) · [Namespace](namespace.md) · [Versioning](versioning.md) · [Change Package](change-package.md) · [Activity](activity.md) · [Transition](transition.md) · [Process Instance](process-instance.md) · [Scheme](scheme.md) · [Action](action.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md).

### [ ] SP-01 · Fork model alanları (MVP)
- **Girdi:** K-01, K-02, R-02.
- **Çıktı:** alanlar ilgili record'larda (ayrı dosya yok).
- **Adımlar:** `ActivityDefinition.NestingLevel`, `TransitionDefinition.IsFork / SubprocessInOut / MergeViaSetState / DisableParentStateControl`, `ProcessInstanceRecord.RootProcessId / ParentProcessId`. `CreateInstance` → `RootProcessId = ProcessId`, `ParentProcessId = null`. Validator: `IsFork=true` olan transition varsa `SCH090 "subprocess fork not supported in this version"` **hata** (sessiz yok sayma yok).
- **Kabul testi:** fork içeren şema kaydı reddedilir; normal şemada `RootProcessId == ProcessId`.

### [ ] SP-02 · Call Activity modeli ve validator (MVP)
- **Girdi:** K-01, K-02, K-04, K-09, K-10.
- **Çıktı:** `Core/Model/SubprocessDefinition.cs`; `ActivityDefinition.Subprocess`, `TriggerDefinition.SubprocessEvent`, K-10'a yeni kurallar.
- **Adımlar:**
  1. `sealed record SubprocessDefinition(Scheme: SchemeRef, Version: VersionPattern, Inputs: ImmutableDictionary<string,string>, Outputs: ImmutableDictionary<string,string>, OnParentExit: ParentExitPolicy = Terminate)`; `Scheme` JSON'da string, parse sırasında `SchemeRef.Parse(...).WithDefaultNamespace(scheme.Namespace)` (N-01); `Version` V-01'in `VersionPattern`'ı (JSON'da `"1.1.*"` gibi string, yoksa `"*"`; converter V-01'den).
  2. `ActivityDefinition.Subprocess: SubprocessDefinition?`; yardımcı `IsCallActivity`.
  3. `TriggerType`'a `Subprocess`; `TriggerDefinition.SubprocessEvent: SubprocessEvent?`; `SubprocessEvent { Completed, Failed }`; `ParentExitPolicy { Terminate, Detach }`.
  4. Validator kuralları (K-10'a eklenir; `Func<string, SchemeDefinition?> schemeLookup` kancası, `SCH015`'teki `calendarExists` ile aynı desen):
     - `SCH091` çağrı grafı döngüsüz (A→B→A yasak; `schemeLookup` ile desene çözülen aktif versiyonlar üzerinden).
     - `SCH092` `subprocess.scheme` + `version` desenine uyan en az bir **aktif** şema versiyonu var (`SchemeRef` ile, aynı tenant); `SCH097` (N-01) hedef çağırana görünür; `SCH098` (V-01) desen `*` ise uyarı. `schemeLookup` kancası `Func<SchemeRef, VersionPattern, SchemeDefinition?>` imzasına genişler.
     - `SCH093` `inputs` değerleri parent `parameters`'ta, anahtarları child şemasının `parameters`'ında; `outputs` tersi. `"*"` yalnız `inputs`'ta. Kontrol `MappingValidator.Check(SubprocessDefinition, SchemeDefinition child) : IReadOnlyList<string>` olarak ayrı statik fonksiyonda; V-02 `ImpactChecker` aynı fonksiyonu başka bir child versiyonuna karşı çağırır.
     - `SCH094` `Subprocess` trigger'lı transition'ın `from`'u call activity.
     - `SCH095` her call activity'den en az bir `Subprocess/Completed` transition çıkar.
     - `SCH096` `AllowCallActivity=false` iken call activity içeren şema reddedilir (**MVP'de varsayılan false**; SP-03 kaldırır).
  5. `samples/InvoiceApproval/scheme.json` değişmez; test şemaları `tests/Core.Tests/Validation/CallActivity/*.json`.
- **Kabul testi:** her kural için pozitif/negatif şema; `version: "1.1.*"` ve `version: "1.1.3"` round-trip, `version` yok → `"*"`; `SCH092` pasif tek eşleşme → hata; `SCH091` için A→B→A ikilisi.

### [ ] SP-03 · Call Activity yaşam döngüsü <span>(v1.1)</span>
- **Girdi:** SP-02, V-02 (`SchemeResolver`), R-03, R-11, R-12 (`OutboxWorker`), R-15 (`StatusResolver`), R-16, R-18, O-02, O-06.
- **Çıktı:** `Runtime/Subprocess/CallActivityStarter.cs`, `SubprocessSignalHandler.cs`, `TriggerMatch.Subprocess(childId, SubprocessEvent)`, `OutboxItemKind.SubprocessSignal`, event'ler `SubprocessStarted` / `SubprocessCompleted` / `SubprocessFailed` / `SubprocessErrored` / `SubprocessResolutionFailed` (parent'ta), `ProcessTerminated.reason = ParentExited` (child'ta), `WorkflowQueries.GetProcessTreeAsync(rootProcessId)`, `samples/CreditCheck/scheme.json` + `samples/InvoiceApproval` içine call activity'li varyant `scheme.v2.json`.
- **Adımlar:** yukarıdaki "Davranış" bölümünün 1–7 maddeleri birebir. Ek olarak:
  1. `WorkflowEngineOptions.Subprocess { MaxNestingLevel = 5, AllowCallActivity = true }`.
  2. `TransitionExecutor` adım 10 sonrası: `target.IsCallActivity` → `CallActivityStarter.StartAsync` (aynı uow). Adım 8 öncesi: kaynak activity call activity ve trigger `Subprocess` değilse → `onParentExit` uygulanır.
  3. `TransitionExecutor` `TriggerMatch.Subprocess` yolunda `inputs`/`outputs` kopyası `ParameterBag.Set(persist: true)`; sonra `TransitionSelector` (`Subprocess` trigger için restriction yok).
  4. `StatusResolver.AfterChain` / `OnUnhandledError`: `ParentProcessId != null` ve yeni status `Finalized`/`Terminated` → `SubprocessSignal` enqueue; `Error` → `SubprocessErrored` event parent'a (sink), sinyal yok.
  5. Event zarfına `rootProcessId`, `parentProcessId`, `nestingLevel` eklenir (O-02'de null kalır; burada doldurulur).
  6. `GetProcessTreeAsync(rootProcessId)` → `IProcessStore.ListByRootAsync`; `ProcessTreeNode(ProcessId, ParentProcessId, SchemeCode, Status, CurrentActivity, Children)`.
- **Kabul testi (Scenarios):** parent `CreditCheck`'e girer → child `Initialized`, `inputs` kopyalandı, parent `Idled`; child final → parent `CreditOk=true` ile `Review`'a geçer, `SubprocessCompleted` event; child `Terminated` → parent `Rejected`; parent child bitmeden `Cancel` komutuyla çıkar → child `Terminated(ParentExited)`; `Detach` ile aynı senaryo → child yaşar, sinyal düşer; parent `Change("CHG-1")` bağlamıyla açıldı (Development rolü) → child aynı bağlamı taşır ve paketteki pasif child versiyonu seçilir; `A→B→A` kaydı `SCH091`; `NestingLevel` 6 → `SubprocessDepthException`; iki node aynı sinyali bir kez işler (outbox at-least-once + bayat kontrol).

### [ ] SP-04 · Fork/merge davranışı <span>(v2)</span>
- Kapsam notu: `ForkStart` → child record (`ParentProcessId`, `RootProcessId` kopya, `NestingLevel+1`), parametre copy stratejisi; `ForkFinalize` → merge stratejisi, child silme, `MergeViaSetState`; parent state control. Aynı şema içinde paralel child'lar için; bileşen ihtiyacı SP-02/SP-03 ile karşılanır.
