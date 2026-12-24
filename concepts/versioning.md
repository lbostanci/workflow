# Versioning (Sürümleme) ve Aktif Versiyon Kümesi

## Tanım
Her şema kaydının (akış veya bileşen) `1.1.3` biçiminde **SemVer** versiyonu vardır; aynı `namespace/code` altında sınırsız versiyon yan yana durur, yeni versiyon eskisini silmez. Her versiyonun tek bir yaşam döngüsü bayrağı vardır: `isActive`. **Birden fazla versiyon aynı anda aktif olabilir.** Bir şemaya referans veren her yer (Call Activity, `CreateInstance`, göç) bir **versiyon deseni** verir; çözümleme her zaman aynı kuralla yapılır: desene uyan **aktif** versiyonlar içinde en yükseği.

## Referans ne yapıyor
Versiyon numarası yok. Her kaydediş yeni `SchemeId`; `IsObsolete` bayrağıyla "eski" işaretlenir; "güncel" = obsolete olmayan son kayıt. Alt süreç referansı yalnız `code` ile, her zaman güncel şemaya.

## Biz ne yapıyoruz (karar #24, #25)
- `version` yazar tarafından verilen SemVer string'i: `major.minor.patch`, hepsi negatif olmayan tam sayı. Ön-sürüm ve build etiketi (`-beta.1`, `+build`) MVP'de **yok** (validator `SCH022` ile reddeder).
- `isObsolete` kalkar; yerine `isActive`. Pasif versiyon = yeni hiçbir şey ona bağlanamaz (instance açılmaz, child yaratılmaz, göç hedefi olmaz); çalışan instance'lar kendi `schemeId`'lerinde devam eder.
- **Yeni kaydedilen versiyon pasif doğar.** Aktif yapma ayrı bir işlemdir (`SchemeCatalog.SetActiveAsync`) ve etki kontrolünden geçer. Böylece `1.1.*` kullanan bir parent, henüz denenmemiş `1.1.4`'ü otomatik almaz.
- Tek çözümleme kuralı, tek yardımcı: `VersionPattern.SelectHighest(adaylar)`. Desen dili wildcard tabanlı, namespace deseniyle aynı mantık (`*` yalnız sondan itibaren).
- Aktif kümeyi veya aktif bir tanımı değiştiren her işlem (`SetActive(true/false)`, mevcut versiyonun üzerine yazma) **etki kontrolünden** geçer: bu şemaya referans veren aktif parent'lar taranır, çözümlemesi boşa düşen veya `inputs/outputs` eşlemesi kırılan parent'lar rapor edilir, kırılma varsa işlem durur (`force` ile geçilebilir).
- "Save as": host bir sonraki patch'i öner (`SuggestNextVersionAsync`), kullanıcı değiştirebilir; mevcut bir versiyon adı verilirse onay (`SchemeVersionExistsException`) ve ardından validasyon + etki raporu; kullanıcı vazgeçebilir.
- Üzerine yazma yeni `schemeId` ile yeni kayıt üretir; eski kayıt `supersededBy` ile işaretlenir, ona bağlı instance'lar bozulmaz. Versiyon adı → güncel kayıt eşlemesi `supersededBy is null` olan kayıttır.

## Alanlar
Şemada:
```json
{ "namespace": "finance.invoicing", "code": "InvoiceApproval", "version": "1.2.0", "isActive": true, ... }
```
| Alan | Anlam |
|---|---|
| `version` | `major.minor.patch`; yazar verir. `(tenantId, namespace, code, version)` içinde benzersiz (süpersede edilmiş kayıtlar hariç). |
| `isActive` | Çözümlemeye girer mi. Kaydederken `false` doğar; `SetActiveAsync` ile değişir. JSON'da `false`/yok eşdeğer. |
| `schemeId` | Kaydın GUID'i; instance'lar buna bağlıdır. Üzerine yazmada yeni GUID. |
| `supersededBy` | (yalnız store/okuma) Bu kaydın üzerine yazan kaydın `schemeId`'si; `null` = bu versiyon adının güncel kaydı. Hash'e girmez. |
| `basedOn` | "Farklı kaydet"in çıktığı versiyon (`"1.1.3"`); ortak ata bulmak ve üçlü birleştirme için (`SchemeDiff`, E-04). Hash'e girmez; pakete girer. |

Call Activity'de (bkz. [Subprocess](subprocess.md)):
```json
"subprocess": { "scheme": "CreditCheck", "version": "1.1.*", ... }
```
`CreateInstanceParams.SchemeCode = "finance.invoicing/InvoiceApproval"`, `SchemeVersion = "1.*"` (yoksa `"*"`).

## Versiyon deseni ve çözümleme
`VersionPattern`:
| Desen | Eşleşir | Eşleşmez |
|---|---|---|
| `1.1.3` | yalnız `1.1.3` | `1.1.4` |
| `1.1.*` | `1.1.0`, `1.1.3`, `1.1.14` | `1.2.0`, `2.1.0` |
| `1.*` | `1.0.0`, `1.9.2` | `2.0.0` |
| `*` | her versiyon | — |

- `*` yalnız sondan itibaren: `1.*.3`, `*.1.0`, `1.1.*-x`, `^1.1`, `>=1.0` geçersiz (`InvalidVersionPatternException`). Aralık operatörleri (`^`, `~`, `>=`) MVP dışı; wildcard yeterli.
- **Çözümleme** `Resolve(ref, pattern)`: `(ref, tenant)` altındaki kayıtlardan `isActive && supersededBy is null` olanlar → `pattern.Matches(v)` → SemVer sırasına göre (major, minor, patch sayısal) en yüksek. Boşsa `SchemeResolutionException(ref, pattern)`.
- **Değişiklik bağlamı** (yalnız `Development` rolündeki ortamda): süreç bir paket/geçiş numarasıyla açılmışsa çözümleme önce o paketin öğelerine bakar; pakette desene uyan versiyon varsa aktiflik aranmadan o kullanılır, yoksa buradaki varsayılan kural. Bkz. [Change Package](change-package.md).
- **Çözümleme anı:** her zaman kullanım anı. Child instance yaratılırken, `CreateInstance` çağrılırken, göç yapılırken. Sonuç `schemeId` olarak kayda yazılır; sonradan aktif küme değişse bile çalışan instance etkilenmez.
- B sahibinin aktif/pasif kararı ile A'nın deseni bağımsızdır: B'de aktif `1.0.5` ve `1.1.3` varsa `1.1.*` → `1.1.3`, `1.0.*` → `1.0.5`, `*` → `1.1.3`. A'nın deseni dar tutulması A sahibinin tercihidir.
- SemVer'in "major kırar" anlamını motor **zorlamaz**; etki kontrolü yalnız somut kırılmayı (parametre adı) yakalar. `*` ve `major`'sız desenler için validator uyarısı (`SCH098`).

## Etki kontrolü (`ImpactChecker`)
Girdi: hedef şema `ref`, önerilen değişiklik (`Activate(v)`, `Deactivate(v)`, `Overwrite(v, yeniTanım)`).
1. **Kullanıcıları bul:** aktif olan, `supersededBy is null` tüm şema kayıtları içinde `CallActivities.Any(c => c.Scheme == ref)` olanlar (`ISchemeStore.FindReferrersAsync(ref, tenantId)`). Pasif parent'lar taranmaz; onların kırıklığı kendileri aktif yapılırken yakalanır. Ek olarak `CreateInstance` tarafı için "aktif versiyon kalmıyor" kontrolü: değişiklik sonrası `ref` altında hiç aktif versiyon kalmazsa `Warning`.
2. Her kullanıcı için her call activity'de: `before = Resolve(ref, pattern)` (mevcut küme), `after = Resolve(ref, pattern)` (değişiklik uygulanmış küme, bellekte).
3. Bulgular (`ImpactFinding(ParentRef, ParentVersion, ActivityName, Pattern, Before, After, Severity, Message)`):
   - `after` boş → **Error** `"no active version matches"`.
   - `after != before` ve `after` tanımına göre `inputs` anahtarları / `outputs` değerleri child `parameters`'ta yok → **Error** `"mapping broken: <param>"` (SCH093 ile aynı kontrol, farklı tanıma karşı).
   - `after != before`, eşleme sağlam → **Info** `"resolution changes 1.1.3 → 1.1.4"`.
   - `Activate(v)` için ek: aktif yapılan şemanın kendi call activity hedefleri "sonra" kümesinde varsayılan bağlamda çözülemiyorsa → **Error** `"dependency inactive: <ref> <pattern>"` (parent aktif, child pasif ara durumu önlenir).
4. Çıktı `ImpactReport(Findings, HasErrors)`. `CheckBatch(changes[])` birden fazla değişikliği tek "sonra" kümesiyle değerlendirir (geçiş toplu aktifleştirme, [Change Package](change-package.md)). `HasErrors && !force` → `SchemeImpactException(report)`; işlem yapılmaz. `force=true` → işlem yapılır, rapor yine döner, `SchemeImpactForced` event'i (audit).
5. Aynı motor `SchemeCatalog.WhoUsesAsync(ref, version?)` ile salt okuma olarak sunulur: UI "bu versiyonu kim kullanıyor / pasif yaparsam kim kırılır" gösterir.

## Kayıt akışı (`SchemeCatalog.SaveAsync`)
```
SaveAsync(def, principal, SaveOptions { Overwrite = false, Force = false, Context = null })
  1. yetki: ref yeni → Create; var → Update                        (N-03)
  2. SCH022 versiyon sözdizimi + tüm validator                    (K-10; schemeLookup Context ile çözer, E-03)
  3. (ref, version) var mı?
       yok  → yeni kayıt, isActive=false, schemeId yeni            → döner
       var, !Overwrite → SchemeVersionExistsException(ref, version, existing.IsActive)
       var,  Overwrite:
            existing.IsActive → ImpactChecker.Overwrite → HasErrors && !Force → SchemeImpactException
            yeni kayıt (schemeId yeni, isActive = existing.IsActive), existing.SupersededBy = yeni
            cache invalidate (ref)
  4. Context = Change(n) ise kaydedilen versiyon n paketine öğe olarak eklenir (paket Open değilse adım 1'den önce ChangePackageFrozenException; E-03)
  0. (hepsinden önce) EnvironmentRole != Development → EnvironmentRoleException; import yolu bu kontrolü atlayan iç imzayı kullanır (E-03)
```
Host akışı ("save as"): `SuggestNextVersionAsync(ref)` → ekranda düzenlenebilir → `SaveAsync` → `SchemeVersionExistsException` ise onay sor → `Overwrite=true` → `SchemeImpactException` ise raporu göster → vazgeç ya da `Force=true`.

`SuggestNextVersionAsync(ref)`: `(ref, tenant)` altındaki tüm versiyonların (aktif/pasif, süpersede hariç) en yükseği `M.m.p` → `M.m.(p+1)`; hiç yoksa `1.0.0`.

## Aktif/pasif akışı (`SchemeCatalog.SetActiveAsync`)
```
SetActiveAsync(ref, version, active, principal, force=false)
  1. yetki: Activate
  2. kayıt var ve supersededBy is null; zaten istenen durumdaysa no-op
  3. ImpactChecker (Activate | Deactivate) → HasErrors && !force → SchemeImpactException
  4. ISchemeStore.SetActiveAsync(schemeId, active); cache invalidate (ref)
  5. event SchemeActivated / SchemeDeactivated (payload: ref, version, by, forced, findingCount)
```

## Göç ile ilişki
`UpdateSchemeIfInactiveAsync(processId)` (R-17; eski adı `UpdateSchemeIfObsolete`): instance'ın `schemeId`'si pasifleşmiş veya süpersede edilmişse, `Resolve(ref, migrationPattern)` ile hedef bulunur. `migrationPattern` varsayılan `"<major>.*"` (aynı major içinde en yüksek aktif; major atlama otomatik yapılmaz), host `ignoreMajor=true` ile `"*"` isteyebilir. Uyumluluk kontrolü (mevcut activity adı hedefte var mı) değişmez.

## Örnek senaryo
1. `finance.invoicing/CreditCheck` versiyonları: `1.0.5` aktif, `1.1.3` aktif, `1.1.4` pasif (yeni kaydedildi).
2. `InvoiceApproval 2.0.0` (aktif) call activity: `"version": "1.1.*"` → çözüm `1.1.3`.
3. Sahip `SetActiveAsync(CreditCheck, 1.1.4, true)`: etki → InvoiceApproval 2.0.0 için `1.1.3 → 1.1.4`, eşleme sağlam → Info. Aktif olur; sonraki child'lar `1.1.4`.
4. `1.1.4`'te `CreditResult` çıktısı silinmiş olsaydı → Error `"mapping broken: CreditResult"` → `SchemeImpactException`; UI gösterir; sahip ya `1.1.4`'ü düzeltir ya `force` ile geçer (InvoiceApproval'ın `CreditOk` parametresi dolmaz, kendi `conditions`'ı buna göre davranır).
5. `SetActiveAsync(CreditCheck, 1.1.3, false)` artık güvenli: `1.1.*` → `1.1.4`. Ama `1.1.4` de pasifse → Error `"no active version matches"`.
6. "Save as" `1.1.4` → öneri `1.1.5`; kullanıcı `1.1.4` yazar → `SchemeVersionExistsException(isActive=true)` → onay → `Overwrite` → etki (Overwrite) → yeni `schemeId`, eski kayıt süpersede. `1.1.4` ile çalışan instance'lar eski `schemeId`'de devam eder.

## MVP durumu
Tam kapsamda (V-01, V-02; store tarafı N-02/P-00 içinde). Aralık operatörleri (`^`, `~`), ön-sürüm etiketi, pasif parent taraması, "aktif versiyonu kim açtı" meta'sı v2.

## İlişkili
[Scheme](scheme.md) · [Namespace](namespace.md) · [Change Package](change-package.md) · [Subprocess](subprocess.md) · [Workflow Runtime](workflow-runtime.md) · [Persistence](persistence.md) · [Process Instance](process-instance.md) · [Observability](observability.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md). V-01 bağımsız (Dalga 1; `SchemeVersion` P-00 ve K-04 imzalarına girer, bu yüzden Dalga 1'de bitmeli). Store değişiklikleri N-02 ve P-00'ın parçası. V-02 Dalga 6 (N-03 ve SP-02 sonrası); R-17/R-18 (Dalga 8) ve SP-03 (Dalga 10) `SchemeResolver`'ı kullanır. Kritik yolda değil.

### [ ] V-01 · `SchemeVersion`, `VersionPattern` ve çözümleme kuralı
- **Girdi:** yok.
- **Çıktı:** `Core/Model/SchemeVersion.cs`, `Core/Model/VersionPattern.cs`, `InvalidVersionPatternException`, `SchemeResolutionException`; K-04'e `SchemeDefinition.Version: SchemeVersion`, `IsActive`; K-09'a converter'lar; K-10'a `SCH022`, `SCH098`.
- **Adımlar:**
  1. `readonly record struct SchemeVersion(int Major, int Minor, int Patch) : IComparable<SchemeVersion>`: `Parse("1.1.3")` / `TryParse` (regex `^\d+\.\d+\.\d+$`, her parça `int`; başta sıfır yasak: `01.0.0` geçersiz), `ToString()`, sıralama sayısal (`1.1.10 > 1.1.9`), `NextPatch()`.
  2. `VersionPattern`: `Parse(string)` → tam versiyon veya `M.m.*`, `M.*`, `*`; başka her şey `InvalidVersionPatternException`. `Matches(SchemeVersion)`, `IsExact`, `IsUnbounded` (`*`), `CrossesMajor` (`*`). `ToString()` round-trip. `SelectHighest(IEnumerable<SchemeVersion>) : SchemeVersion?` — eşleşenlerin maksimumu.
  3. `SchemeDefinition.Version: SchemeVersion`, `IsActive: bool = false`, `SupersededBy: Guid? = null`, `BasedOn: SchemeVersion? = null` (K-04 sahibine PR veya burada). `DefinitionHash` `version/isActive/supersededBy/basedOn`'u **kapsamaz** (K-09).
  4. K-09: `SchemeVersion` ve `VersionPattern` için `JsonConverter` (string ↔ tip); `isActive` yoksa `false`.
  5. K-10 kuralları: `SCH022` `version` sözdizimi geçerli (hata); `SCH098` call activity `version` deseni `*` (**uyarı**: major sınırını aşar).
- **Kabul testi:** `V01_ParsesAndOrders` (`1.1.10 > 1.1.9 > 1.0.99`); `V01_RejectsPrerelease` (`1.0.0-beta`, `01.0.0`, `1.0`); `V01_PatternTable` — yukarıdaki tablo satır satır; `V01_RejectsBadPattern` (`1.*.3`, `*.1.0`, `^1.1`, `>=1.0`); `V01_SelectHighest` (`1.1.*` ∈ {1.0.5, 1.1.3, 1.1.14, 1.2.0} → `1.1.14`; boş → null); `V01_HashIgnoresVersionActiveBasedOn`.

### [ ] V-02 · `SchemeResolver`, `ImpactChecker` ve katalog kayıt/aktif akışları
- **Girdi:** V-01, N-02 (store imzaları), N-03 (`SchemeCatalog`), SP-02 (`CallActivities`, SCH093 eşleme kontrolü), O-02 (event sink).
- **Çıktı:** `Runtime/Catalog/SchemeResolver.cs`, `IContextResolver.cs` (yalnız arayüz), `ImpactChecker.cs`, `ImpactReport.cs` (`ImpactFinding`, `ImpactSeverity { Info, Warning, Error }`), `SaveOptions` (`Overwrite`, `Force`, `Context`), `SchemeVersionExistsException`, `SchemeImpactException`; `SchemeCatalog`'a `SaveAsync(def, p, SaveOptions, ct)`, `SetActiveAsync`, `SuggestNextVersionAsync`, `WhoUsesAsync`; event'ler `SchemeActivated`, `SchemeDeactivated`, `SchemeImpactForced`.
- **Adımlar:**
  1. `SchemeResolver.ResolveAsync(SchemeRef, VersionPattern, tenantId?, ChangeContext? context, ct) : SchemeDefinition`: `context == null` → `ISchemeStore.ListVersionsAsync(ref, tenantId, onlyActive: true)` → `pattern.SelectHighest` → `GetByIdAsync`; boş → `SchemeResolutionException`. `context != null` → `IContextResolver` (E-03'te gelir; V-02'de yalnız arayüz ve `null` davranışı; kayıtlı implementasyon yoksa `context != null` → `EnvironmentRoleException`). Cache: `(ref, tenant) → aktif header listesi`, kısa TTL + `Invalidate(ref)`; R-17/R-18/SP-03 `GetLatestByRef` yerine bunu kullanır.
  2. `ImpactChecker.CheckAsync(ref, change, tenantId, ct) : ImpactReport` ve `CheckBatchAsync(IReadOnlyList<(SchemeRef, ImpactChange)>, tenantId, ct)` — dosyadaki "Etki kontrolü" bölümü 1–4 birebir ("dependency inactive" kuralı dahil). `change` = `Activate(SchemeVersion) | Deactivate(SchemeVersion) | Overwrite(SchemeVersion, SchemeDefinition)`. "Sonra" kümesi bellekte hesaplanır, store'a yazılmaz; batch'te tüm değişiklikler tek kümeye uygulanır. Eşleme kontrolü SP-02'nin `SCH093` fonksiyonunu çağırır (`MappingValidator.Check(parentCall, childDef)` olarak SP-02'den dışa alınır; SP-02 sahibine not).
  3. `SchemeCatalog.SaveAsync` dosyadaki "Kayıt akışı" birebir; eski imza `SaveAsync(def, p, ct)` → `SaveOptions` varsayılanıyla çağırır.
  4. `SchemeCatalog.SetActiveAsync` dosyadaki "Aktif/pasif akışı" birebir; `SetObsoleteAsync` kalkar.
  5. `SuggestNextVersionAsync(ref, p, ct) : SchemeVersion` (`Read` izni); `WhoUsesAsync(ref, version?, p, ct) : IReadOnlyList<ImpactFinding>` (`Read`; `version` verilirse o versiyona çözülen parent'lar, verilmezse hepsi, Severity `Info`).
  6. Metrikler: `workflow.catalog.impact_blocked_total`, `workflow.catalog.impact_forced_total` (etiket: change).
- **Kabul testi (InMemory):** dosyadaki "Örnek senaryo" 1–6 birebir (`V02_ActivateChangesResolution`, `V02_ActivateBrokenMappingBlocks`, `V02_ForceOverridesWithEvent`, `V02_DeactivateLastMatchBlocks`, `V02_SaveAsSuggestsNextPatch`, `V02_OverwriteSupersedesKeepsInstances` — eski `schemeId`'ye bağlı instance `GetByIdAsync` ile hâlâ okunur); `V02_NewVersionIsInactive`; `V02_PassiveParentNotScanned`; `V02_ResolveSkipsInactiveAndSuperseded`; `V02_NoActiveVersionThrows`; `V02_ActivateWithInactiveDependencyBlocks`; `V02_CheckBatchActivatesParentAndChildTogether`; `V02_ContextWithoutResolverThrows`.
