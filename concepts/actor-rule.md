# Actor / Rule (Yetki)

## Tanım
**Rule**: "bu kimlik bu komutu yürütebilir mi?" sorusunu cevaplayan kod. **Actor**: şemada bir rule + parametreye verilen ad (`Manager` = `IsInRole("manager")`). Transition üzerindeki **Restriction** bir actor'a Allow/Restrict olarak referans verir.

## Referans ne yapıyor
- `IWorkflowRuleProvider`: `Check(processInstance, identityId, ruleName, parameter)` → bool; `GetIdentities(processInstance, ruleName, parameter)` → kimlik listesi (inbox için).
- `CheckRule` / `GetIdentities` çiftinin ikisi de zorunlu.
- Impersonation: `IdentityId` + `ImpersonatedIdentityId`.
- `SetState` rule kontrolü yapmaz; uygulama korur.

## Biz ne yapıyoruz
- Aynı çift. `IRuleProvider` DI'dan çözülür; birden fazla provider kayıtlı olabilir, rule adı ile eşleştirilir.
- Bu dosya **çalışma zamanı** yetkisidir (komutu kim yürütür). Şema kataloğu üzerindeki **tasarım zamanı** yetkisi (kim yeni akış ekler, kim günceller) ayrı: [Namespace](namespace.md), `ISubjectResolver` + grant tablosu.
- Actor parametresi JSON nesnesi.
- Impersonation alanları modelde, davranış MVP dışı.

## Alanlar
```json
// şema: actors[]
{ "name": "Manager", "rule": { "name": "IsInRole", "parameter": { "role": "manager" } } }
{ "name": "Owner",   "rule": { "name": "IsParameterEqualsIdentity", "parameter": { "parameter": "OwnerId" } } }

// transition: restrictions[]
{ "type": "Allow",    "actor": "Manager" }
{ "type": "Restrict", "actor": "Owner" }
```

## Arayüz
```csharp
public interface IRuleProvider
{
    IReadOnlyCollection<string> RuleNames { get; }
    Task<bool> CheckAsync(RuleContext ctx, string identityId, CancellationToken ct);
    Task<IReadOnlyList<string>> GetIdentitiesAsync(RuleContext ctx, CancellationToken ct);
}
```

## Yerleşik rule'lar (MVP)
`IsInRole`, `IsIdentity`, `IsParameterEqualsIdentity`, `Anyone`, `Nobody`.

## MVP durumu
Tam kapsamda; inbox hesaplama (GetIdentities tüketicisi) v2.

## İlişkili
[Transition](transition.md) · [Command](command.md) · [Condition](condition.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md).

### [ ] K-07 · ActorDefinition modeli
- **Girdi:** `NamedReference` (K-01).
- **Çıktı:** `Core/Model/ActorDefinition.cs`
- **Adımlar:** `ActorDefinition(Name, Rule: NamedReference)`.
- **Kabul testi:** JSON round-trip.

### [ ] R-10 · Yerleşik rule provider'lar
- **Girdi:** K-12 (`IRuleProvider`, `RuleContext`).
- **Çıktı:** `Runtime/Rules/BuiltInRuleProvider.cs`, `IIdentityRoleResolver.cs`
- **Adımlar:**
  1. `IIdentityRoleResolver { Task<IReadOnlySet<string>> GetRolesAsync(identityId, ct); Task<IReadOnlyList<string>> GetIdentitiesInRoleAsync(role, ct); }` — uygulama implement eder; kayıtlı değilse `IsInRole` kullanılamaz (validator uyarısı değil, runtime hatası).
  2. `BuiltInRuleProvider.RuleNames = { IsInRole, IsIdentity, IsParameterEqualsIdentity, Anyone, Nobody }`.
  3. `IsInRole` param `{ role }`; `IsIdentity` param `{ identity }`; `IsParameterEqualsIdentity` param `{ parameter }` → `ctx.Parameters.Get<string>(parameter) == identityId`.
  4. `GetIdentitiesAsync`: `IsInRole` → resolver; `IsIdentity` → tek eleman; `IsParameterEqualsIdentity` → parametre değeri; `Anyone` → boş liste + `IsEveryone = true` bayrağı; `Nobody` → boş.
  5. DI: `services.AddRuleProvider<T>()` keyed olarak `T.RuleNames` her biri için kayıt.
- **Kabul testi:** her rule için Check true/false; `IsInRole` resolver yokken `WorkflowException`.
