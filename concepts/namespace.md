# Namespace (Ad Alanı) ve Tasarım Zamanı Yetkisi

## Tanım
Her şemanın (akış veya bileşen) ait olduğu hiyerarşik ad alanı: `finance.invoicing`, `hr.onboarding`. Namespace, şemanın **kimliğinin parçasıdır** (`namespace/code`) ve **tasarım zamanı yetkisinin** birimidir: hangi servis/departman hangi namespace'te şema okuyabilir, yeni şema ekleyebilir, var olanı güncelleyebilir. Çalışma zamanı yetkisi ([Actor / Rule](actor-rule.md): "bu komutu kim yürütebilir") bundan ayrıdır ve değişmez.

## Referans ne yapıyor
Namespace yok. `SchemeCode` düz string; şema kataloğu üzerinde yetki kavramı yok, uygulama korur.

## Biz ne yapıyoruz (karar #22, #23)
- Şemaya `namespace` alanı; `code` kısa kalır. Tam ad `finance.invoicing/InvoiceApproval`. Benzersizlik `(tenantId, namespace, code, version)` (`version` SemVer, süpersede edilmiş kayıtlar hariç; bkz. [Versioning](versioning.md)).
- Namespace'ler **kayıt tablosu gerektirmez**: şemaların `namespace` değerlerinden türetilir. Meta tablo (`displayName`, açıklama) v2.
- Yetki **grant** tablosunda: `(desen, özne, izinler)`. Desenler wildcard destekler (aşağıda). Deny-by-default.
- Özne = servis / departman / rol / kimlik. Login olan kullanıcı → host `ISubjectResolver` ile `WorkflowPrincipal`'a çevirir; motor kimlik doğrulamaz.
- Tek kontrol noktası: `SchemeCatalog` (Runtime). `ISchemeStore` doğrudan çağrılırsa yetki kontrolü yoktur; host'un public yüzeyi `SchemeCatalog` olmalıdır (dokümante).
- Bileşen görünürlüğü: şemada `visibility` — `private` yalnız aynı namespace ve altındakilerden Call Activity ile çağrılabilir; `public` her yerden.
- `Execute` (instance açma, komut) namespace yetkisine **girmez** (v2'de isteğe bağlı izin olarak eklenebilir).

## Alanlar
Şemada:
```json
{ "namespace": "finance.invoicing", "code": "InvoiceApproval", "visibility": "private", ... }
```
Tam ad kullanılan yerler: `CreateInstanceParams.SchemeCode` (`"finance.invoicing/InvoiceApproval"`), `subprocess.scheme`, event zarfı `schemeCode`, metrik etiketi `scheme`, `ISchemeStore` anahtarları. `subprocess.scheme`'de namespace yoksa çağıranın namespace'i varsayılır (`"scheme": "CreditCheck"` ≡ `"finance.invoicing/CreditCheck"`).

Grant:
```json
{ "pattern": "procurement.*", "subjectType": "Service", "subject": "procurement",
  "permissions": ["Read", "Create", "Update"], "tenantId": null }
```

## Namespace sözdizimi ve wildcard
- Segment: `[a-z0-9_-]+`, küçük harf; segmentler `.` ile. Boş namespace (`""`) = kök, yalnız geriye uyumluluk için; validator uyarı verir.
- Desen eşleme (`NamespacePattern.Matches(ns)`), tamamı segment bazlı:
  | Desen | Eşleşir | Eşleşmez |
  |---|---|---|
  | `finance.invoicing` | `finance.invoicing` | `finance`, `finance.invoicing.eu` |
  | `finance.*` | `finance`, `finance.invoicing`, `finance.invoicing.eu` | `financex`, `hr` |
  | `*` | her şey | — |
- `*` yalnız **son segment** olabilir; `finance.*.eu`, `fin*` gibi desenler geçersiz (`InvalidNamespacePatternException`).
- Bir namespace'in "altı": kendisi ve `ns.` ile başlayanlar.

## Yetki modeli
```
WorkflowPrincipal(IdentityId, Services: [], Departments: [], Roles: [], TenantId?)
NamespaceGrant(Id, Pattern, SubjectType: Service|Department|Role|Identity, Subject, Permissions: flags, TenantId?, GrantedBy, GrantedAt)
NamespacePermission { Read = 1, Create = 2, Update = 4, Activate = 8, Manage = 16 }
```
| İzin | Ne yapar |
|---|---|
| `Read` | Katalogda listeleme, şema okuma |
| `Create` | Desende **yeni `code`** kaydetme (ilk versiyon) |
| `Update` | Var olan `code`'a yeni versiyon veya mevcut versiyonun üzerine yazma |
| `Activate` | Versiyonu aktif/pasif yapma (`SetActiveAsync`; etki kontrolü ve `force` dahil) |
| `Manage` | Desende grant verme/alma; verilen izin verenin iznini aşamaz |

Karar: `Allowed(principal, ns, perm)` = grant'lar içinde `pattern.Matches(ns)` **ve** özne principal'ın özne kümesinde (`Service ∈ Services`, `Department ∈ Departments`, `Role ∈ Roles`, `Identity == IdentityId`) **ve** `perm ∈ Permissions` **ve** `tenantId` eşleşir (grant'ta `null` = tüm tenant'lar). Hiçbiri yoksa **ret**. Deny grant'ı yok (basitlik); daraltma gerekiyorsa desen daraltılır.

## Arayüzler
```csharp
public interface ISubjectResolver                       // host implement eder
{
    Task<WorkflowPrincipal> ResolveAsync(string identityId, CancellationToken ct);
}
public interface INamespaceAuthorizer                   // motor implement eder, host ezebilir
{
    Task<bool> IsAllowedAsync(WorkflowPrincipal p, string ns, NamespacePermission perm, CancellationToken ct);
    Task<IReadOnlyList<string>> AllowedPatternsAsync(WorkflowPrincipal p, NamespacePermission perm, CancellationToken ct);
}
public sealed class SchemeCatalog                       // tek public yüzey
{
    Task<SchemeDefinition> SaveAsync(SchemeDefinition s, WorkflowPrincipal p, SaveOptions o, CancellationToken ct); // yeni code → Create, var → Update; pasif doğar (V-02)
    Task<ImpactReport> SetActiveAsync(SchemeRef r, SchemeVersion v, bool active, WorkflowPrincipal p, bool force, CancellationToken ct); // Activate (V-02)
    Task<SchemeVersion> SuggestNextVersionAsync(SchemeRef r, WorkflowPrincipal p, CancellationToken ct); // Read (V-02)
    Task<IReadOnlyList<ImpactFinding>> WhoUsesAsync(SchemeRef r, SchemeVersion? v, WorkflowPrincipal p, CancellationToken ct); // Read (V-02)
    // paket / geçiş / export / import işlemleri ayrı yüzeyde: ChangePackageService (change-package.md); yetki tablosu orada
    Task<SchemeDefinition?> GetAsync(SchemeRef r, VersionPattern v, WorkflowPrincipal p, CancellationToken ct); // Read; en yüksek aktif eşleşme
    Task<IReadOnlyList<SchemeHeader>> ListAsync(WorkflowPrincipal p, string? pattern, CancellationToken ct); // Read ile süzülmüş
    Task GrantAsync(NamespaceGrant g, WorkflowPrincipal p, CancellationToken ct);                       // Manage
    Task RevokeAsync(Guid grantId, WorkflowPrincipal p, CancellationToken ct);                          // Manage
}
```
Yetkisiz çağrı → `NamespaceAccessDeniedException(ns, perm, identityId)` + `SchemeAccessDenied` event'i (audit). `SchemeRef(Namespace, Code)`; `Parse("finance.invoicing/InvoiceApproval")`, `ToString()`.

## Örnek senaryo
1. Grant: `("procurement.*", Service, "procurement", Read|Create|Update)`.
2. Kullanıcı `u-ayse` login olur; host `ISubjectResolver` ile `Services = ["procurement"]` döner.
3. `SchemeCatalog.SaveAsync(procurement.contracts/VendorOnboarding)` → `procurement.*` eşleşir, code yeni → `Create` var → kaydedilir.
4. `SaveAsync(finance.invoicing/InvoiceApproval v2)` → eşleşen grant yok → `NamespaceAccessDeniedException`, `SchemeAccessDenied` event.
5. Finans'ın `("finance.*", Department, "finance", Manage|…)` grant'ı var; `GrantAsync(("finance.shared.*", Service, "procurement", Read))` → procurement, `finance.shared` altındaki `public` bileşenleri Call Activity ile kullanabilir.

## MVP durumu
Tam kapsamda (N-01, N-02, N-03). Meta tablo, `Execute` izni, deny grant'ı v2.

## İlişkili
[Scheme](scheme.md) · [Versioning](versioning.md) · [Change Package](change-package.md) · [Subprocess](subprocess.md) · [Tenant](tenant.md) · [Actor / Rule](actor-rule.md) · [Persistence](persistence.md) · [Observability](observability.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md). N-01 bağımsız (Dalga 1); N-02 P-00 ile aynı dalgada (Dalga 3); N-03 Dalga 5. Kritik yolda değil.

### [ ] N-01 · Namespace değer tipleri ve desen eşleme
- **Girdi:** yok.
- **Çıktı:** `Core/Model/SchemeRef.cs`, `Core/Model/NamespacePattern.cs`, `Core/Model/SchemeVisibility.cs`; K-04'e `SchemeDefinition.Namespace`, `Visibility`, `Ref` alanları (K-04 sahibine PR veya burada).
- **Adımlar:**
  1. `readonly record struct SchemeRef(string Namespace, string Code)`: `Parse(string full)` (`/` yoksa `Namespace = ""`), `ToString() => Namespace == "" ? Code : $"{Namespace}/{Code}"`, `WithDefaultNamespace(string ns)` (boşsa doldurur — `subprocess.scheme` çözümü için).
  2. `NamespacePattern`: `Parse(string)` doğrular (segment regex `^[a-z0-9_-]+$`, `*` yalnız son segment) → `InvalidNamespacePatternException`; `Matches(string ns)`: tam eşleşme veya `*` sonlu desende `ns == prefix || ns.StartsWith(prefix + ".")`; `"*"` her şeyi.
  3. `SchemeVisibility { Private, Public }`; `SchemeDefinition.Namespace: string = ""`, `Visibility = Private`, türetilmiş `Ref`.
  4. `IsVisibleFrom(callerNs)`: `Public` → true; `Private` → `callerNs == Namespace || callerNs.StartsWith(Namespace + ".")`.
  5. K-10 kuralları (K-10'a eklenir): `SCH021` `namespace` sözdizimi geçerli (boşsa **uyarı**); `SCH097` Call Activity hedefi `IsVisibleFrom(parent.Namespace)` (`schemeLookup` kancası ile; SP-02 kurallarıyla birlikte).
  6. K-09 parser: `namespace` yoksa `""`, `visibility` yoksa `Private`; `definitionHash`'e ikisi de girer.
- **Kabul testi:** tablo testi — yukarıdaki eşleme tablosunun her satırı; `finance.*.eu` ve `fin*` → exception; `SchemeRef.Parse("a.b/C").ToString() == "a.b/C"`; `Parse("C").Namespace == ""`; `IsVisibleFrom` 4 kombinasyon.

### [ ] N-02 · Grant modeli, `INamespaceGrantStore` ve `ISchemeStore` versiyon anahtarları
- **Girdi:** N-01, V-01, P-00.
- **Çıktı:** Abstractions'ta `NamespaceGrant`, `NamespacePermission`, `SubjectType`, `WorkflowPrincipal`, `INamespaceGrantStore`; P-10 ve P-11'de implementasyon; `workflow_namespace_grant` tablosu.
- **Adımlar:**
  1. Tipler yukarıdaki "Yetki modeli" bölümü birebir. `WorkflowPrincipal.Subjects` türetilmiş: `(Service, s)…`, `(Department, d)…`, `(Role, r)…`, `(Identity, IdentityId)`.
  2. `INamespaceGrantStore { AddAsync(grant); RemoveAsync(id); ListForSubjectsAsync(IReadOnlyCollection<(SubjectType, string)> subjects, tenantId?) : IReadOnlyList<NamespaceGrant>; ListByPatternAsync(pattern, tenantId?); }`.
  3. Tablo (P-11): `workflow_namespace_grant(id uuid pk, pattern text, subject_type smallint, subject text, permissions int, tenant_id text null, granted_by text, granted_at timestamptz)`; unique `(pattern, subject_type, subject, coalesce(tenant_id,''))`; index `(subject_type, subject)`.
  4. `ISchemeStore` anahtarları `SchemeRef` + `SchemeVersion` olur (V-01): `GetByRefAsync(SchemeRef, SchemeVersion, tenantId?)` (süpersede edilmemiş kayıt), `ListVersionsAsync(SchemeRef, tenantId?, onlyActive) : IReadOnlyList<SchemeHeader(SchemeId, Ref, Version, IsActive, Visibility, SupersededBy)>`, `SetActiveAsync(schemeId, bool)`, `SupersedeAsync(oldSchemeId, newSchemeId)`, `FindReferrersAsync(SchemeRef target, tenantId?) : IReadOnlyList<SchemeHeader>` (aktif, süpersede edilmemiş, call activity'si `target`'a işaret eden şemalar), `ListHeadersAsync(namespacePrefix?, tenantId?)`. `GetLatestByRef` ve `SetObsolete` **yok**; "en yüksek aktif" seçimi store'da değil `SchemeResolver`'da (V-02). `workflow_scheme`'e `namespace text not null default ''`, `visibility smallint`, `version text`, `version_major/minor/patch int`, `is_active bool`, `superseded_by uuid null`; unique `(namespace, code, version, coalesce(tenant_id,'')) where superseded_by is null`; index `(namespace)`. `FindReferrersAsync` Postgres'te `definition` jsonb üzerinde `@>` sorgusu veya ayrı `workflow_scheme_ref(scheme_id, target_namespace, target_code)` yardımcı tablosu — P-11 seçer, sözleşme testi ikisine de uyar.
- **Kabul testi:** sözleşme testleri (InMemory + Postgres): aynı `(pattern, subject)` ikinci kez → unique hatası; `ListForSubjects` yalnız verilen öznelerin grant'larını döner; `ISchemeStore` aynı `code` farklı `namespace` iki ayrı şema; aynı `(ref, version)` ikinci kayıt → unique hatası, `SupersedeAsync` sonrası aynı versiyon yeniden kaydedilebilir; `ListVersionsAsync(onlyActive: true)` pasif ve süpersede edilmişleri dışlar; `FindReferrersAsync` yalnız aktif referans vereni döner.

### [ ] N-03 · `NamespaceAuthorizer` ve `SchemeCatalog`
- **Girdi:** N-02, P-01, K-10, O-02 (event sink), R-01 (DI).
- **Çıktı:** `Runtime/Catalog/NamespaceAuthorizer.cs`, `SchemeCatalog.cs`, `ISubjectResolver.cs` (Abstractions), `NamespaceAccessDeniedException`, `SchemeAccessDeniedEvent`.
- **Adımlar:**
  1. `NamespaceAuthorizer : INamespaceAuthorizer`: `ListForSubjectsAsync(p.Subjects, p.TenantId)` → `Any(g => NamespacePattern.Parse(g.Pattern).Matches(ns) && g.Permissions.HasFlag(perm) && (g.TenantId is null || g.TenantId == p.TenantId))`. Grant listesi principal başına çağrı içinde bir kez çekilir (cache yok; MVP).
  2. `SchemeCatalog.SaveAsync`: `ISchemeStore.ListVersionsAsync(ref)` boş ise `Create`, değilse `Update` kontrolü; geçerse `SchemeValidator` (K-10, `schemeLookup` ve `calendarExists` kancalarıyla) → `ISchemeStore.SaveAsync` (pasif). Versiyon çakışması, üzerine yazma, etki kontrolü ve `SetActiveAsync` V-02'de eklenir; N-03 `SaveAsync`'i `(ref, version)` varsa `SchemeVersionExistsException` fırlatacak şekilde bırakır. `GetAsync(ref, pattern)` → `Read`, çözüm `SchemeResolver` gelene kadar `ListVersionsAsync(onlyActive) + VersionPattern.SelectHighest`. `ListAsync(p, pattern?)`: `AllowedPatternsAsync(p, Read)` ile `ListHeadersAsync` sonucunu süz; `pattern` verilmişse ek süzgeç.
  3. `GrantAsync(g, p)`: `IsAllowed(p, g.Pattern'ın kökü, Manage)` — `g.Pattern` `x.*` ise kök `x`; `"*"` ise yalnız `"*"` üzerinde `Manage` olan verebilir; verilen `Permissions ⊆` verenin o desendeki izinleri (aşamaz). `RevokeAsync` aynı kural.
  4. Ret: `NamespaceAccessDeniedException` + `SchemeAccessDeniedEvent(identityId, ns, perm)` (`processId` yok; event zarfında `processId = Guid.Empty`, `schemeCode` tam ad).
  5. `ISubjectResolver` yalnız arayüz; host implement eder. `services.AddWorkflowEngine(...).AddSubjectResolver<T>()`. Yoksa `SchemeCatalog` çağrıları `InvalidOperationException` ("no ISubjectResolver registered") — sessiz izin yok.
  6. `WorkflowRuntime.CreateInstanceAsync(SchemeCode: "ns/code")` tam adı `SchemeRef.Parse` ile çözer; yetki kontrolü **yok** (Execute kapsam dışı).
  7. Metrik `workflow.catalog.denied_total` (etiketler: permission, namespace).
- **Kabul testi:** dosyadaki "Örnek senaryo" 1–5 birebir (InMemory); özne hiç grant'sız → `ListAsync` boş; `Manage` olmadan `GrantAsync` → ret; `Manage` var ama verilen izin kendisinde yok → ret; `ISubjectResolver` kayıtsız → `InvalidOperationException`; `SchemeAccessDenied` event sink'e düşer.
