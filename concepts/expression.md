# Expression (İfade Değerlendirme)

## Tanım
Condition ve Timer `Expression` tiplerinde kullanılan, şemaya gömülü ifadelerin değerlendirilmesi.

## Referans ne yapıyor
Roslyn tabanlı C# scripting (ağır, tam C# yüzeyi).

## Biz ne yapıyoruz (karar #5)
- `IExpressionEvaluator` soyutlaması; çekirdek hiçbir kütüphaneye bağımlı değil.
- İki ayrı paket: `WorkflowEngine.Expressions.NCalc`, `WorkflowEngine.Expressions.DynamicExpresso`.
- Şemada `engine` alanı; boşsa runtime varsayılanı.
- Runtime konfigürasyonunda **izin listesi**: `AllowedEngines`. Şemada izin dışı engine → validator hatası. Tenant başına izin listesi v2.
- Aynı `EvaluationContext` her motora verilir → şema yazarı motor değiştirse de değişken seti aynı.

| Motor | Sözdizimi | Güvenlik yüzeyi | Hedef kitle |
|---|---|---|---|
| NCalc | Aritmetik/mantık, fonksiyonlar | Dar, sandbox kolay | İş analisti |
| DynamicExpresso | C# benzeri, nesne erişimi | Geniş; tip/metot whitelist şart | Geliştirici |

## Arayüz
```csharp
public interface IExpressionEvaluator
{
    string EngineName { get; }
    ValidationResult Validate(string expression, ExpressionKind kind);
    Task<T> EvaluateAsync<T>(string expression, EvaluationContext ctx, CancellationToken ct);
}

public sealed record EvaluationContext(
    IReadOnlyDictionary<string, object?> Parameters,  // persistent + temporary
    SystemParameters System,                          // ProcessId, CurrentActivity, IdentityId, Now...
    IWorkCalendar Calendar);
```

## Kullanım
```json
{ "type": "Expression", "engine": "ncalc", "expression": "Amount > 1000 and Currency = 'TRY'" }
{ "type": "Expression", "engine": "dynamicexpresso", "expression": "Amount > 1000 && Owner.Role == \"Manager\"" }
```

## MVP durumu
İki paket de MVP'de; global izin listesi MVP'de, tenant başına v2.

## İlişkili
[Condition](condition.md) · [Timer](timer.md) · [Parameter](parameter.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md). X-01 ve X-02 birbirinden bağımsız, paralel yapılır.

### [ ] X-01 · NCalc evaluator paketi
- **Girdi:** K-12 (`IExpressionEvaluator`, `EvaluationContext`).
- **Çıktı:** `src/WorkflowEngine.Expressions.NCalc/NCalcEvaluator.cs`, `ServiceCollectionExtensions.cs`
- **Adımlar:**
  1. NuGet `NCalcSync` (veya `NCalc.Core` güncel sürüm); `EngineName = "ncalc"`.
  2. `Validate`: `new Expression(text).HasErrors()`; hata mesajı `ValidationResult`'a.
  3. `EvaluateAsync<T>`: `EvaluateParameter` ile ctx sözlüğünden değer; `EvaluateFunction` ile yerleşik fonksiyonlar: `Now()`, `Hours(n)`, `Days(n)`, `WorkingDays(n)` (→ `ctx.Calendar.Add`), `Len`, `Lower`, `Upper`, `Contains`.
  4. Sonuç `Convert.ChangeType` ile `T`'ye; `bool` için 0/1 ve "true"/"false" toleransı.
  5. Thread-safe: `Expression` nesnesi çağrı başına; parse cache `ConcurrentDictionary<string, LogicalExpression>` (NCalc'ın kendi cache'i yeterliyse onu kullan).
  6. `services.AddNCalcExpressions()` → keyed `IExpressionEvaluator` `"ncalc"`.
- **Kabul testi:** `Amount > 1000 and Currency = 'TRY'`; `Now() + Hours(24)` → `DateTimeOffset`; bilinmeyen parametre → `ExpressionException`; sözdizimi hatası `Validate`'te yakalanır.

### [ ] X-02 · DynamicExpresso evaluator paketi
- **Girdi:** K-12.
- **Çıktı:** `src/WorkflowEngine.Expressions.DynamicExpresso/DynamicExpressoEvaluator.cs`, `DynamicExpressoOptions.cs`
- **Adımlar:**
  1. NuGet `DynamicExpresso.Core`; `EngineName = "dynamicexpresso"`.
  2. `Interpreter` oluşturma: `InterpreterOptions.Default` **minus** `LambdaExpressions` varsayılan; `Reference` listesi yalnız whitelist: `System.Math`, `System.String`, `System.DateTimeOffset`, `System.TimeSpan` + `DynamicExpressoOptions.AdditionalTypes`. Reflection/`Type`/`Activator` erişimi kapalı.
  3. Parametreler `Interpreter.SetVariable` ile; `object` parametreler `JsonElement` → dinamik erişim için `ExpandoObject`'e çevrilir (`Owner.Role`).
  4. `Validate`: `interpreter.Parse(text)` → `ParseException` yakala; tip kontrolü için bilinen parametre adları `DetectIdentifiers` ile şema parametreleriyle karşılaştırılır (bilinmeyen → uyarı).
  5. Parse cache: `Lambda` nesneleri `ConcurrentDictionary<string, Lambda>`.
  6. `services.AddDynamicExpressoExpressions(o => …)`.
- **Kabul testi:** `Amount > 1000 && Owner.Role == "Manager"`; `typeof(…)` / `System.IO` erişimi → hata; parse hatası `Validate`'te.

### [ ] R-14 · Evaluator resolver ve izin listesi
- **Girdi:** K-12, X-01/X-02 (en az biri).
- **Çıktı:** `Runtime/Expressions/ExpressionEvaluatorResolver.cs`, `WorkflowEngineOptions.DefaultExpressionEngine`, `AllowedExpressionEngines`
- **Adımlar:** `Resolve(engine?)`: `engine ?? Default`; `AllowedExpressionEngines` boş değilse ve içermiyorsa `ExpressionEngineNotAllowedException`; keyed service çöz, yoksa `WorkflowException`. Validator (K-10) `SCH013` için `IsAllowed(engine)` kullanır.
- **Kabul testi:** izin dışı engine → exception; default çözülür.
