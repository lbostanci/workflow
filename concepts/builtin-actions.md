# Builtin Actions (Yerleşik Action Paketi)

## Tanım
Motorla birlikte gelen, şemadaki `parameter` nesnesiyle sürülen hazır action'lar: `SetParameter`, `HttpCall`, `PublishEvent`, `Log`. Amaç: sık işler (dış servis çağırma, parametre hesaplama, olay yayınlama) için **hiç C# yazmadan** akış kurulabilmesi. Her biri sıradan bir `IWorkflowAction`'dır; host aynı adla kendi implementasyonunu kaydederse yerleşik olan ezilir.

## Referans ne yapıyor
Hazır action yok; action'lar `IWorkflowActionProvider` ile uygulama kodunda ya da şema içine gömülü C# (Roslyn ile derlenen "code action") olarak yazılır.

## Biz ne yapıyoruz (karar #34)
- Ayrı paket `WorkflowEngine.Actions.Builtin`; kayıt `o.UseBuiltinActions()` (keyed `IWorkflowAction`, adlar bağlayıcı). Şema içinde kod **yok** (Roslyn scripting yığında değil).
- Ortak altyapı: **şablon** (`{Param}`) ve **ifade** (`=…`, mevcut `IExpressionEvaluator`), **parametre şeması doğrulaması** (`IActionParameterSchema`, kaydetme anında `SCH031/SCH032`).
- `HttpCall` yalnız host'ta tanımlı adlı `HttpClient` ile çalışır; şemada adres ve secret olamaz.
- MVP'de dört action. `SignalProcess` (başka sürece komut) v1.1.

## Ortak altyapı

### Şablon (`ParameterTemplate`, Core/Templating)
`"{VendorId}"` → süreç parametresi (persistent → temporary sırasıyla), metne çevrilir (`CultureInfo.InvariantCulture`, tarih ISO-8601). Sistem değerleri: `{process.id}`, `{process.schemeCode}`, `{process.schemeVersion}`, `{process.activity}`, `{process.tenantId}`, `{process.identityId}`, `{now}` (`TimeProvider`, ISO-8601 UTC), `{outbox.itemId}` (yalnız outbox). Kaçış `{{` / `}}`. Bilinmeyen ad → `TemplateParameterMissingException(name)`. URL bağlamında değerler URL-encode edilir.

### İfade (`=` öneki)
Değer `=` ile başlıyorsa ifadedir; `IExpressionEvaluator` ile değerlendirilir (R-14 resolver; `engine` alanı verilmezse `DefaultExpressionEngine`). Tip korunur (sayı, bool, string, JSON dizi/nesne). İfade içinde süreç parametreleri adıyla (`Amount * 1.18`), `HttpCall.response.map`'te ayrıca cevap `$`'la (`$.score >= 600`). Literal `=` ile başlayan metin için `"=='=text'"`.

### Parametre şeması doğrulaması
```csharp
public interface IActionParameterSchema          // Core/Abstractions (A-01)
{
    IReadOnlyList<ValidationFinding> Validate(JsonElement? parameter);   // bilinmeyen alan, eksik zorunlu, yanlış tip
}
```
Yerleşik action'lar `IWorkflowAction` + `IActionParameterSchema` uygular. `SchemeCatalog.SaveAsync` (N-03/V-02) kayıtlı action'ları `IActionResolver` üzerinden bulur: şema varsa `Validate` → bulgular `SCH031` (**hata**) olarak validasyon raporuna eklenir; action adı hiç kayıtlı değilse `SCH032` (**uyarı**; host action'ı sonradan kaydedebilir). Core `SchemeValidator` (K-10) bu kuralları içermez (DI gerekir); `SchemeCatalog` ekler. Çalışma anında bozuk parametre → `ActionParameterException(actionName, path, message)`.

## Action'lar

### `SetParameter` (inline)
```json
{ "action": { "name": "SetParameter", "parameter": {
    "values":      { "Status": "approved", "ReviewedBy": "{process.identityId}" },
    "expressions": { "Total": "Amount * 1.18", "CreditOk": "CreditScore >= 600 && VendorActive" },
    "remove":      ["TempToken"],
    "purpose":     "persistent",
    "engine":      "ncalc" } } }
```
Sıra: `values` → `expressions` (sırayla; önceki ifadenin sonucu sonrakine görünür) → `remove`. `purpose`: `persistent` (varsayılan) | `temporary`. Outbox modunda reddedilir (`SCH031`: inline-only).

### `HttpCall` (outbox önerilir; inline'a izin var)
```json
{ "order": 0, "mode": "outbox",
  "retry": { "maxAttempts": 5, "backoff": "exponential", "initialDelay": "10 s" },
  "action": { "name": "HttpCall", "parameter": {
    "client": "credit",
    "method": "POST",
    "url": "scores/{VendorId}?currency={Currency}",
    "headers": { "X-Request-Id": "{process.id}", "X-Tenant": "{process.tenantId}" },
    "query": { "includeHistory": "true" },
    "body": { "invoiceId": "{InvoiceId}", "amount": "=Amount * 1.18", "lines": "=Lines", "requestedAt": "{now}" },
    "bodyFormat": "json",
    "timeout": "30 s",
    "expectStatus": [200, 201],
    "idempotencyKey": true,
    "response": {
      "into": "CreditRaw",
      "map": { "CreditScore": "$.score", "CreditLimit": "$.limits[0].amount", "VendorName": "$.vendor.name",
               "CreditOk": "=$.score >= 600 && $.status == 'ACTIVE'" },
      "headersMap": { "CreditEtag": "ETag" },
      "statusInto": "CreditHttpStatus",
      "purpose": "persistent",
      "missing": "null" },
    "onError": {
      "statusInto": "CreditHttpStatus",
      "bodyInto": "CreditError",
      "treatAsSuccess": [404],
      "retryOn": [429, 502, 503, 504],
      "retryAfterHeader": true } } } }
```
| Alan | Zorunlu | Anlam |
|---|---|---|
| `client` | evet | Host'ta `AddHttpClient("<ad>", …)` ile tanımlı adlı istemci: base URL, kimlik (header, sertifika, `DelegatingHandler` ile token), policy. Şemada mutlak URL (`http://`, `https://`) → `SCH031`. |
| `method` | hayır (`GET`) | `GET | POST | PUT | PATCH | DELETE` |
| `url` | evet | Göreli yol; şablon; segment ve query değerleri URL-encode |
| `headers`, `query` | hayır | Şablon destekler; `query` url'e eklenir |
| `body` | hayır | `bodyFormat=json`: JSON ağacı, her yaprak şablon ya da `=`ifade (tip korunur); `form`: düz anahtar-değer `application/x-www-form-urlencoded`; `raw`: string şablon + `contentType` |
| `timeout` | hayır (`30 s`) | `WorkDuration`; `ExecutionTimeout`'tan küçük olmalı (`SCH031`) |
| `expectStatus` | hayır (2xx) | Başarı sayılan kodlar |
| `idempotencyKey` | hayır (`true`) | `Idempotency-Key: {process.id}:{outbox.itemId}` başlığı (inline'da `{process.id}:{process.activity}:{process.version}`) |
| `response.into` | hayır | Ham gövde (string) parametreye; `Transfer.MaxResponseBytes` (1 MB) üstü → hata |
| `response.map` | hayır | JSON yol (`$.a.b[0]`, yalnız nokta ve indeks; `[*]` yok) ya da `=`ifade (`$` cevap, parametreler adıyla) → parametre |
| `response.headersMap`, `statusInto` | hayır | Cevap başlığı / durum kodu → parametre |
| `response.purpose`, `missing` | hayır | `persistent`; `missing`: `null` (parametreye null) | `skip` (dokunma) | `error` (`ActionParameterException`) |
| `onError.statusInto`, `bodyInto` | hayır | Başarısızlıkta durum kodu ve gövde özeti (ilk 4 KB) parametreye |
| `onError.treatAsSuccess` | hayır | Bu kodlar başarı; `map` çalışır |
| `onError.retryOn` | hayır (`408, 429, 5xx`, ağ hatası, timeout) | Yalnız bunlarda retry; diğerleri hemen `HttpCallFailedException` |
| `onError.retryAfterHeader` | hayır (`true`) | `Retry-After` varsa backoff yerine o |

Çalışma kuralları:
1. Şablonlar ve ifadeler çözülür (hata → `TemplateParameterMissingException` / ifade hatası; retry yok, action başarısız).
2. İstek gönderilir; `timeout` `CancellationTokenSource` ile `ct`'ye bağlanır.
3. Durum `expectStatus` ∪ `treatAsSuccess` içindeyse `response.*` eşlemesi **tek yazımda** uygulanır: inline → `ctx.Parameters.Set`; outbox → `WorkflowRuntime.SetPersistentParametersAsync` (`false` dönerse 250 ms × 5 tekrar, sonra `HttpCallFailedException("process busy")` → retry).
4. Değilse `onError.*Into` yazılır; kod `retryOn`'da ise `HttpCallFailedException(status, excerpt, retryable: true)` → outbox retry; değilse `retryable: false` → `OutboxItemFailed`, inline'da `exceptionsHandlers`.
5. Log: `LogHttpCall(processId, client, method, path, status, elapsedMs)`; metrik `workflow.action.http_total` (client, status_class), `workflow.action.http_duration_ms`.

Sıfır kodla yapılabilenler:
| Senaryo | Nasıl |
|---|---|
| REST çağır, sonucu parametrelere yaz | `HttpCall` + `response.map` |
| Sonuca göre dallan | Aynı activity'den `Auto` transition'lar (`CreditOk == true` / `Otherwise`); outbox'ta `Command` tetikli transition + host komut çağrısı |
| Geçici hatada bekle-tekrar dene | `mode: outbox` + `retry` + `onError.retryOn`, `Retry-After` |
| Kalıcı hatada hata adımına al | `onError.bodyInto` + `Auto` `CreditHttpStatus >= 400` → `ManualReview` |
| 404'ü "kayıt yok" say | `treatAsSuccess: [404]` + `missing: "null"` + koşul `VendorName == null` |
| Sonuç gelene kadar yokla | `Poll` activity: `HttpCall` + 5 dk `timer` + `Auto` `Status == 'DONE'`; timer aynı activity'ye döner |
| Servisleri sırayla çağır, veriyi taşı | Aynı activity'de `order` 0,1,2 ya da ardışık `Auto` activity'ler; `map` çıktısı sonraki `url/body`'de |
| Hesaplanmış gövde | `body` içinde `=` ifadeler |
| Sonucu olay olarak yayınla | ardından `PublishEvent` |
| Tenant'a göre farklı uç | host `HttpClient`'ı tenant başlığına göre yönlendirir ya da `url`'de `{process.tenantId}` |
| Uzun işlemi webhook ile bitir | `HttpCall` `callbackUrl` gönderir; host'un **tek** genel webhook ucu `SetPersistentParametersAsync` + `ExecuteCommandAsync` yapar |
Kod gerektirenler: OAuth token yenileme (host'ta bir kez `DelegatingHandler`), XML/SOAP, sayfalama/döngü, JSON yolla ifade edilemeyen dönüşümler, çok adımlı dış transaction'lar → `IWorkflowAction`.

### `PublishEvent` (inline | outbox)
```json
{ "action": { "name": "PublishEvent", "parameter": {
    "type": "Custom.CreditChecked",
    "payload": { "invoiceId": "{InvoiceId}", "score": "=CreditScore", "ok": "=CreditOk" } } } }
```
`type` `Custom.` ile başlamak zorunda (`SCH031`); zarf alanları motor doldurur (O-02), `payload` şablon/ifade JSON'u. Sink'lere `IWorkflowEventSink.PublishAsync` ile; inline'da geçiş event'leriyle aynı sırada (transaction sonrası), outbox'ta worker'da.

### `Log` (inline)
```json
{ "action": { "name": "Log", "parameter": { "level": "Information", "message": "Invoice {InvoiceId} scored {CreditScore}" } } }
```
`level`: `Trace|Debug|Information|Warning|Error`; `LoggerMessage` ile `EventId 1300`, mesaj şablonu yapılandırılmış alan olarak (`ProcessId`, `SchemeCode`, `Activity` otomatik eklenir). Outbox modunda reddedilir.

## Yetki ve güvenlik
- `client` adı host konfigürasyonunun dışına çıkamaz; şemayı yazan kişi hangi servise çıkılacağını seçer, nasıl kimlik doğrulanacağını host belirler.
- Şablon yalnız süreç parametrelerini ve `process.*`/`now` değerlerini görür; ortam değişkeni, dosya, DI erişimi yok.
- İfade motoru izin listesi (R-14) aynen geçerli.
- Cevap boyutu ve timeout sınırlı; ham gövde `into` ile yazılırsa parametre boyutu sınırına (`Parameters.MaxSnapshotBytes`, K-06) tabi.

## Örnek: `InvoiceApproval` kredi kontrolü (sıfır kod)
```json
{ "name": "CreditCheck", "stage": "Review",
  "implementation": [
    { "order": 0, "mode": "outbox", "retry": { "maxAttempts": 5, "backoff": "exponential", "initialDelay": "10 s" },
      "action": { "name": "HttpCall", "parameter": { "client": "credit", "method": "GET", "url": "scores/{VendorId}",
        "response": { "map": { "CreditScore": "$.score", "CreditOk": "=$.score >= 600" }, "statusInto": "CreditHttpStatus" },
        "onError": { "bodyInto": "CreditError", "treatAsSuccess": [404] } } } }
  ],
  "timers": [ { "name": "CreditTimeout", "type": "Interval", "value": "1 d" } ] }
```
Çıkış transition'ları: `CreditChecked` (Command, aktör `system`; host webhook/outbox tamamlanınca çağırır) → `Auto` `CreditOk == true` → `Review`, `Otherwise` → `Rejected`; `CreditTimeout` (Timer) → `ManualReview`.

## MVP durumu
Dört action MVP (A-01…A-03). v1.1: `SignalProcess` (A-04; başka sürece komut, alt süreç sinyaliyle birlikte). v2: `HttpCall` sayfalama, XML cevap, `[*]` yol.

## İlişkili
[Action](action.md) · [Parameter](parameter.md) · [Condition](condition.md) · [Expression](expression.md) · [Observability](observability.md) · [Workflow Runtime](workflow-runtime.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md). Hepsi Dalga 7 (R-11, R-12, R-14, O-02 sonrası). Kritik yolda değil.

### [ ] A-01 · `ParameterTemplate`, `IActionParameterSchema`, `SetParameter`, `Log`, `SCH031/SCH032`
- **Girdi:** K-06 (`ParameterBag`), K-10, K-12 (`IWorkflowAction`, `ActionContext`, `IActionResolver`), R-11, R-14, N-03 (`SchemeCatalog`).
- **Çıktı:** `Core/Templating/ParameterTemplate.cs`, `Core/Abstractions/IActionParameterSchema.cs`, `ValidationFinding` (K-10'daki tip yeniden kullanılır), `TemplateParameterMissingException`, `ActionParameterException`; `src/WorkflowEngine.Actions.Builtin/` — `SetParameterAction.cs`, `LogAction.cs`, `BuiltinActionNames.cs`, `ServiceCollectionExtensions.cs` (`UseBuiltinActions`), `Schema/JsonParameterSchema.cs` (alan listesi + tip ile basit şema doğrulayıcı); `SchemeCatalog.SaveAsync`'e `SCH031/SCH032` adımı.
- **Adımlar:**
  1. `ParameterTemplate.Render(string template, TemplateContext ctx) : string` ve `RenderJson(JsonElement node, TemplateContext ctx) : JsonNode` ("Ortak altyapı → Şablon" birebir; `=` öneki `IExpressionEvaluator`'a gider, tip korunur). `TemplateContext(ParameterBag, ProcessInstanceInfo, DateTimeOffset now, Guid? outboxItemId, IExpressionEvaluator)`.
  2. `JsonParameterSchema`: `Field(name, kind: String|Number|Bool|Object|Array|Duration|StringMap|Enum(values), required)`; `Validate(JsonElement?)` bilinmeyen alan / eksik zorunlu / tip uyumsuz → `ValidationFinding(code: "SCH031", path, message)`.
  3. `SetParameterAction`, `LogAction` "Action'lar" bölümü birebir; ikisi de `IActionParameterSchema`; outbox modunda `ActionParameterException("inline only")` ve `SCH031`.
  4. `SchemeCatalog.SaveAsync` adım 1 (validasyon) sonrası: her `implementation[].action.name` için `IActionResolver.TryResolve` → `IActionParameterSchema` ise `Validate` → bulgular `SCH031` hata; çözülemiyorsa `SCH032` uyarı. Rapor `SchemeValidationException`'a aynı biçimde girer.
  5. `UseBuiltinActions()`: `AddKeyedTransient<IWorkflowAction, …>(BuiltinActionNames.SetParameter)` vb.; `TryAdd` değil (host önce kaydettiyse host kazanır: `services.Any(keyed ad)` kontrolü).
- **Kabul testi:** `A01_TemplateRendersParametersAndSystemValues` (`{VendorId}`, `{process.id}`, `{now}` FakeTimeProvider, `{{` kaçışı); `A01_TemplateMissingParameterThrows`; `A01_ExpressionKeepsType` (`=Amount * 1.18` → sayı, `=Lines` → dizi); `A01_SetParameterValuesExpressionsRemoveInOrder`; `A01_SetParameterInOutboxRejectedAtSave` (SCH031); `A01_UnknownActionNameIsWarning` (SCH032); `A01_UnknownFieldIsError`; `A01_LogWritesStructuredEvent`; `A01_HostActionOverridesBuiltin`.

### [ ] A-02 · `HttpCall`
- **Girdi:** A-01, R-12 (outbox, retry), R-18 (`SetPersistentParametersAsync`), K-00 (`WorkDuration`).
- **Çıktı:** `src/WorkflowEngine.Actions.Builtin/Http/HttpCallAction.cs`, `HttpCallParameters.cs` (STJ model + `JsonParameterSchema`), `JsonPath.cs` (yalnız `$.a.b[0]`), `HttpCallFailedException`; `WorkflowEngineOptions.Transfer.MaxResponseBytes` (1 MB); metrikler `workflow.action.http_total`, `workflow.action.http_duration_ms`; `samples/InvoiceApproval/scheme.json`'a `CreditCheck` örneği ("Örnek" bölümü) ve host'ta `AddHttpClient("credit")` sahte sunucuya.
- **Adımlar:**
  1. Bağımlılık `Microsoft.Extensions.Http` (`IHttpClientFactory`) yalnız bu pakette (Teknoloji yığını; §5 onayı).
  2. `HttpCallParameters` tablo birebir; `JsonParameterSchema` ile `SCH031`: mutlak URL, bilinmeyen alan, `timeout >= ExecutionTimeout`, `Custom` dışı… ; `client` host'ta kayıtlı mı kontrolü çalışma anında (`IHttpClientFactory` adı bilmez; ilk çağrıda `InvalidOperationException` → `ActionParameterException`).
  3. `ExecuteAsync` "Çalışma kuralları" 1–5 birebir; `JsonPath.Select(JsonElement, path) : JsonElement?`; `map` değeri `=` ile başlıyorsa `TemplateContext`'e `$` olarak cevap kökü eklenir.
  4. Yazım: inline → `ctx.Parameters.Set` (tek tek, aynı transaction); outbox → `WorkflowRuntime.SetPersistentParametersAsync` (tek çağrı; `false` → 250 ms × 5).
  5. Hata sınıflandırması: `HttpRequestException`/timeout → retryable; durum kodu `retryOn` → retryable; diğer → non-retryable. `HttpCallFailedException(StatusCode?, Excerpt, Retryable)`; outbox worker `Retryable=false` ise retry etmez (R-12'ye `IRetryableException` işareti: `WorkflowException.IsRetryable` sanal özelliği, varsayılan `true`).
  6. Testler `HttpMessageHandler` sahtesiyle (Testcontainers yok).
- **Kabul testi:** `A02_GetMapsResponseToParameters`; `A02_PostBodyTemplatesAndExpressions` (gövde JSON'unda tip korunur); `A02_UrlEncodesTemplateValues`; `A02_NonSuccessWritesErrorAndRetriesOnlyOnRetryOn` (503 → retry, 400 → `OutboxItemFailed`, parametrede `CreditHttpStatus=400`); `A02_TreatAsSuccess404MissingNull`; `A02_RetryAfterHeaderOverridesBackoff`; `A02_TimeoutIsRetryable`; `A02_IdempotencyKeyHeaderStableAcrossRetries`; `A02_AbsoluteUrlRejectedAtSave` (SCH031); `A02_ResponseTooLargeFails`; `A02_OutboxWritesViaSetPersistentParametersSingleUpdate` (Version +1 bir kez); `A02_InvoiceApprovalCreditCheckZeroCode` (örnek şema, sahte sunucu, `CreditOk` → `Review`).

### [ ] A-03 · `PublishEvent`
- **Girdi:** A-01, O-02.
- **Çıktı:** `src/WorkflowEngine.Actions.Builtin/PublishEventAction.cs`; O-02'ye `Custom.<ad>` event tipi (zarf aynı, `type` serbest metin `Custom.` önekli).
- **Adımlar:** parametre `type` (`^Custom\.[A-Za-z0-9_.-]+$`, `SCH031`), `payload` `ParameterTemplate.RenderJson`; inline'da event geçiş event kuyruğuna (transaction sonrası sırayla), outbox'ta doğrudan `IWorkflowEventSink.PublishAsync`.
- **Kabul testi:** `A03_PublishesCustomEventWithEnvelope`; `A03_InvalidTypeRejectedAtSave`; `A03_InlineEventOrderedAfterActivityEntered`.

### [ ] A-04 · `SignalProcess` <span>(v1.1)</span>
- **Girdi:** A-01, SP-03 (`SubprocessSignal` outbox item'ı ve işleyicisi).
- **Çıktı:** `src/WorkflowEngine.Actions.Builtin/SignalProcessAction.cs`.
- **Adımlar:** parametre `processId` (şablon; `{process.parentId}` sistem değeri eklenir), `command`, `identity` (varsayılan `system`), `parameters` (şablon/ifade JSON; hedefe persistent yazılır); yalnız outbox modunda (`SCH031`: inline yasak, hedef instance kilidi geçiş transaction'ına giremez); worker `WorkflowRuntime.SetPersistentParametersAsync` + `ExecuteCommandAsync` çağırır; hedef `Running` ise retryable hata; komut yoksa `CommandNotAvailableException` → non-retryable, `OutboxItemFailed`.
- **Kabul testi:** `A04_SignalsParentWithParameters`; `A04_InlineRejectedAtSave`; `A04_TargetBusyRetries`; `A04_UnknownCommandFailsWithoutRetry`.
