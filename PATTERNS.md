# PATTERNS.md — Desen kataloğu

> Kavram dosyaları **ne** yazılacağını, bu dosya **nasıl** yazılacağını söyler. Aynı türden her parça (store, worker, exception, validator kuralı, test, log) buradaki örneğin **kopyasıdır**; "benzer bir şey" yazılmaz. Bir desen yetersizse önce buraya yeni/düzeltilmiş örnek, sonra kod (aynı PR). Kim ya da hangi model yazarsa yazsın kod aynı dokuda çıkar; neden: karar #33.
>
> **Durum:** taslak. K-00 (altın görev) tamamlandığında her örnek gerçek koddan güncellenir ve bu satır silinir.

## 0. Her dosyada
- Dosya başında `using` yok: `ImplicitUsings` + `Directory.Build.props`'taki `GlobalUsings.cs` (System, System.Collections.Immutable, System.Threading, System.Threading.Tasks, Microsoft.Extensions.Logging). Proje-özel using'ler dosyada, `System.*` önce, alfabetik, grup arası boş satır yok.
- `namespace WorkflowEngine.<Proje>.<Klasör>;` file-scoped; klasör = namespace.
- Dosya adı = içindeki tek public tip. Enum, exception ve küçük record'lar bile ayrı dosyada; istisna: bir tipin yalnız kendi dosyasında kullanılan `private`/`internal` yardımcıları.
- Public tipler `sealed` (soyutlama için `abstract` ya da `interface`). `internal` varsayılan; `public` yalnız kavram dosyası "public" diyorsa.
- Üye sırası: sabitler → alanlar → ctor → public özellikler → public metotlar → internal/private metotlar. Alanlar `_camelCase`, `readonly` mümkün olan her yerde.
- Dil: kod, tanımlayıcı, XML doc, log mesajı, exception mesajı **İngilizce**; `//` yorumlar **Türkçe** ve yalnız "neden" anlatır. Ne yaptığını anlatan yorum (`// loop over items`) yasak. `TODO(<görev>)` formatı dışında TODO yok.
- XML doc (`///`) yalnız **public** tiplerde ve public üyelerde; tek cümle `<summary>`, parametre açıklaması yalnız adı yetmiyorsa.
- Null: `Nullable enable`; `!` yasak (test hariç); giriş doğrulaması `ArgumentNullException.ThrowIfNull(x)` / `ArgumentException.ThrowIfNullOrWhiteSpace(s)`.
- Zaman: `TimeProvider` ctor'dan gelir, `timeProvider.GetUtcNow()`. `DateTimeOffset.UtcNow`, `DateTime.Now`, `Stopwatch.StartNew()` (yerine `timeProvider.GetTimestamp()`) yasak.
- Koleksiyon dönüşleri `IReadOnlyList<T>` / `ImmutableArray<T>`; parametrelerde `IReadOnlyList<T>` ya da `IEnumerable<T>`; `List<T>` public imzada yok. Boş koleksiyon `[]`.
- Async: `Task`/`ValueTask`, son parametre `CancellationToken ct` (zorunlu, default yok), `Async` son eki, `ConfigureAwait` yok, `async void` yok, `.Result`/`.Wait()` yok.

## 1. Model record'u (Core/Model)
```csharp
namespace WorkflowEngine.Core.Model;

/// <summary>A named step of the process where the instance can rest.</summary>
public sealed record ActivityDefinition(
    string Name,
    string? State,
    string? Stage,
    bool IsInitial,
    bool IsFinal,
    ImmutableArray<ActionReference> Implementation,
    WorkDuration? ExecutionTimeout,
    Sla? Sla,
    ImmutableArray<Annotation> Annotations)
{
    public bool HasImplementation => !Implementation.IsDefaultOrEmpty;
}
```
Kurallar: positional record, alan sırası kavram dosyasındaki tablo sırası; koleksiyon `ImmutableArray<T>` (`IsDefaultOrEmpty` ile kontrol); hesaplanan özellikler gövdede; davranış yok (davranış Runtime'da). `with` ile türetme serbest. Eşitlik record'un kendi eşitliği; `ImmutableArray` referans eşitliği verdiği için test karşılaştırmaları `BeEquivalentTo`.

## 2. Değer tipi (Core/Model veya Core/Time)
```csharp
namespace WorkflowEngine.Core.Model;

public readonly record struct SchemeVersion(int Major, int Minor, int Patch) : IComparable<SchemeVersion>
{
    public static SchemeVersion Parse(string text) =>
        TryParse(text, out var v) ? v : throw new InvalidSchemeVersionException(text);

    public static bool TryParse(string? text, out SchemeVersion version) { /* … */ }

    public int CompareTo(SchemeVersion other) { /* Major, Minor, Patch */ }

    public override string ToString() => $"{Major}.{Minor}.{Patch}";
}
```
Kurallar: `readonly record struct`; `Parse` + `TryParse` çifti, `Parse` kendi exception tipini fırlatır; `ToString` round-trip verir; `IComparable<T>` varsa `<`, `>` operatörleri de tanımlanır; `JsonConverter` ayrı dosyada `SchemeVersionJsonConverter`.

## 3. Exception
```csharp
namespace WorkflowEngine.Core;

/// <summary>Raised when a scheme version string is not <c>major.minor.patch</c>.</summary>
public sealed class InvalidSchemeVersionException(string text)
    : WorkflowException($"'{text}' is not a valid scheme version (expected major.minor.patch).")
{
    public string Text { get; } = text;
}
```
Kurallar: `WorkflowException`'dan türer (o da `Exception`); primary constructor; mesaj İngilizce, tek cümle, bağlamı (hangi değer) içerir; bağlam ayrıca özellik olarak; `Exception innerException` yalnız sarmalama yapan yerlerde ikinci ctor. Serileştirme, hata kodu enum'u yok; host HTTP koduna kendi eşler. Exception adı `<Ne><Neden>Exception`, kavram dosyasındaki ad bağlayıcı.

## 4. Validator kuralı (Core/Validation)
```csharp
namespace WorkflowEngine.Core.Validation.Rules;

internal sealed class TransitionMustHaveConditionRule : ISchemeRule
{
    public void Check(SchemeDefinition scheme, ValidationContext ctx)
    {
        foreach (var t in scheme.Transitions)
        {
            if (t.Conditions.IsDefaultOrEmpty)
                ctx.Error("SCH012", $"Transition '{t.Name}' has no condition.", $"transitions[{t.Name}]");
        }
    }
}
```
Kurallar: kural = bir sınıf, bir kod; `ISchemeRule.Check(scheme, ctx)`; `ctx.Error/Warning(code, message, path)`; kod sabiti kavram dosyasından; kural sınıfı `internal`; `SchemeValidator` kuralları listeyle çalıştırır, sırası kod sırası. Test: her kod için en az bir "düşer" ve bir "geçer" testi, `samples/InvoiceApproval/scheme.json` kopyası üzerinde `with` ile bozarak.

## 5. Store arayüzü ve implementasyonu
Arayüz (`Persistence.Abstractions`):
```csharp
public interface ITimerStore
{
    Task RegisterAsync(TimerRecord timer, bool notOverrideIfExists, CancellationToken ct);
    Task<IReadOnlyList<TimerRecord>> ClaimDueAsync(DateTimeOffset now, int batch, string nodeId, DateTimeOffset leaseUntil, CancellationToken ct);
    Task CompleteAsync(Guid timerId, CancellationToken ct);
}
```
EF store (`Persistence.EntityFramework/Stores`):
```csharp
internal sealed class EfTimerStore(IDbContextAccessor accessor, ISqlDialect dialect) : ITimerStore
{
    public async Task<IReadOnlyList<TimerRecord>> ClaimDueAsync(DateTimeOffset now, int batch, string nodeId, DateTimeOffset leaseUntil, CancellationToken ct)
    {
        var db = accessor.Current;
        var rows = await db.Database.SqlQuery<TimerEntity>(dialect.ClaimTimers(now, batch, nodeId, leaseUntil)).ToListAsync(ct);
        return rows.Select(TimerMapper.ToRecord).ToList();
    }
    // … diğer metotlar LINQ; AsNoTracking okuma yolunda
}
```
Kurallar: arayüz metotları kavram dosyasındaki imza ile birebir; `now` daima parametre, store saat üretmez; ham SQL yalnız `dialect.*` döndürdüğü `FormattableString` ile ve yalnız `SqlQuery`/`ExecuteSqlAsync` içinde; entity ↔ record eşlemesi `XxxMapper` static sınıfında; `UpdateAsync(record, expectedVersion) : bool` deseni: etkilenen satır 0 → `false`, exception yok. InMemory karşılığı `InMemoryTimerStore`, `lock` ile aynı sözleşme.

## 6. Sözleşme testi (tests/Persistence.Contract)
```csharp
public abstract class TimerStoreContract
{
    protected abstract ITimerStore Store { get; }
    protected abstract FakeTimeProvider Time { get; }

    [Fact]
    public async Task ClaimDue_DoesNotReturnAlreadyClaimed()
    {
        await Store.RegisterAsync(Timer("t1", due: Time.GetUtcNow()), notOverrideIfExists: false, TestContext.Current.CancellationToken);
        var first = await Store.ClaimDueAsync(Time.GetUtcNow(), 10, "n1", Time.GetUtcNow().AddMinutes(1), TestContext.Current.CancellationToken);
        var second = await Store.ClaimDueAsync(Time.GetUtcNow(), 10, "n2", Time.GetUtcNow().AddMinutes(1), TestContext.Current.CancellationToken);
        first.Should().ContainSingle();
        second.Should().BeEmpty();
    }
}
public sealed class InMemoryTimerStoreTests : TimerStoreContract { /* fixture */ }
public sealed class PostgreSqlTimerStoreTests : TimerStoreContract { /* Testcontainers fixture */ }
public sealed class SqlServerTimerStoreTests : TimerStoreContract { /* Testcontainers fixture */ }
```
Kurallar: abstract sınıf testleri taşır, türevler yalnız fixture; test adı `<Metot>_<Durum>` (sözleşme) ya da `<Görev>_<Ne>` (kabul testi); AAA sırası boş satırla ayrılmaz, kısa; `FakeTimeProvider` ile saat; `Should()` zinciri tek satır; `Theory` + `InlineData` tablo testleri için; test verisi yardımcıları `Timer(...)` gibi kısa static fabrikalar aynı dosyada.

## 7. Arka plan worker (Runtime)
```csharp
internal sealed partial class TimerWorker(
    ITimerStore timers, TransitionExecutor executor, IOptions<WorkflowEngineOptions> options,
    TimeProvider timeProvider, ILogger<TimerWorker> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken ct)
    {
        var o = options.Value.Timers;
        using var tick = new PeriodicTimer(o.PollInterval, timeProvider);
        while (await tick.WaitForNextTickAsync(ct))
        {
            try
            {
                var due = await timers.ClaimDueAsync(timeProvider.GetUtcNow(), o.BatchSize, options.Value.NodeId, timeProvider.GetUtcNow() + o.LeaseDuration, ct);
                foreach (var t in due) await executor.FireTimerAsync(t, ct);
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
            catch (Exception ex) { LogTickFailed(logger, ex); }
        }
    }

    [LoggerMessage(Level = LogLevel.Error, Message = "Timer tick failed")]
    private static partial void LogTickFailed(ILogger logger, Exception ex);
}
```
Kurallar: `BackgroundService`; `PeriodicTimer(…, timeProvider)`; döngü gövdesi tek `try`, iptal yeniden fırlatılır, diğer hatalar loglanır ve döngü sürer (worker düşmez); `catch {}` ve `catch (Exception) { }` yasak; node rolü kontrolü DI kaydında (`Roles` yoksa worker kaydedilmez), worker içinde değil.

## 8. Loglama
```csharp
[LoggerMessage(EventId = 1201, Level = LogLevel.Information, Message = "Process {ProcessId} transitioned {From} -> {To} via {Transition} ({SchemeCode})")]
private static partial void LogTransition(ILogger logger, Guid processId, string from, string to, string transition, string schemeCode);
```
Kurallar: yalnız `LoggerMessage` source generator; string interpolation ile `logger.LogInformation($"…")` yasak; `EventId` aralığı proje başına (Core 1000, Runtime 1200, Persistence 1400, Observability 1600); mesajda daima `ProcessId` ve `SchemeCode` varsa; seviye: `Debug` iç akış, `Information` durum değişimi, `Warning` kurtarılan hata, `Error` kaybedilen iş.

## 9. Options ve DI kaydı
```csharp
public sealed class WorkflowEngineOptions
{
    public required string EnvironmentName { get; set; }
    public required EnvironmentRole EnvironmentRole { get; set; }
    public TimerOptions Timers { get; } = new();
}

public static class ServiceCollectionExtensions
{
    public static IServiceCollection AddWorkflowEngine(this IServiceCollection services, Action<WorkflowEngineOptions> configure)
    {
        services.AddOptions<WorkflowEngineOptions>().Configure(configure).ValidateDataAnnotations().ValidateOnStart();
        services.TryAddSingleton(TimeProvider.System);
        services.AddKeyedSingleton<IWorkflowCondition, AlwaysCondition>("Always");
        return services;
    }
}
```
Kurallar: options sınıfı mutable `class` (tek istisna), `required` ile zorunlu alanlar, `ValidateOnStart`; ad → implementasyon eşlemesi keyed service; `TryAdd*` dış sağlanabilir servisler için (TimeProvider, logger); `IServiceProvider` enjekte edilmez, yalnız resolver sınıfları `GetRequiredKeyedService` çağırır.

## 10. Servis sınıfı (Runtime/Catalog, Runtime/Transfer)
```csharp
public sealed class SchemeCatalog(ISchemeStore store, NamespaceAuthorizer authorizer, SchemeValidator validator, IWorkflowEventSink events, TimeProvider timeProvider)
{
    public async Task<SchemeDefinition> SaveAsync(SchemeDefinition def, WorkflowPrincipal principal, SaveOptions options, CancellationToken ct)
    {
        ArgumentNullException.ThrowIfNull(def);
        await authorizer.RequireAsync(principal, def.Ref, NamespacePermission.Create, ct);
        // adımlar kavram dosyasındaki "Kayıt akışı" sırasıyla; her adım bir private metot
        …
    }
}
```
Kurallar: primary constructor, bağımlılıklar alfabetik değil **kullanım sırasına** göre; public metot = kavram dosyasındaki akışın adımlarını sırayla çağıran kısa gövde, her adım özel metot; yetki kontrolü ilk satır; event yayını son satır; iş kuralı ihlali exception, beklenen sonuç dönüş değeri (`bool`, `ImpactReport`).

## 11. PR ve commit
- Bir görev = bir PR = bir squash commit. Başlık: `<Görev>: <ne>` (örn. `K-00: WorkDuration ve DurationParser`). Gövde: kabul testleri listesi, sapmalar, §5'e eklenen soru.
- PR şablonu `.github/pull_request_template.md` doldurulmadan inceleme başlamaz.
- `dotnet format --verify-no-changes` ve `tests/WorkflowEngine.Architecture.Tests` yeşil olmadan inceleme başlamaz.
