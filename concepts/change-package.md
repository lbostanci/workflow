# Change Package (Değişiklik Paketi), Release (Geçiş) ve Ortamlar Arası Taşıma

## Tanım
Bir değişiklik isteğinin **değişiklik numarası** altında topladığı varlıklar: hangi şema versiyonları, hangi takvimler. Paket üç iş görür:
1. **Seçim:** değişikliğin nelerden oluştuğunu açıkça söyler.
2. **Bağlam:** test ortamında paketteki (henüz pasif) versiyonlar yalnız o paketin numarasıyla açılan süreçlerde çalışır; pakete girmeyen her şey varsayılan hâliyle kalır. İki paket aynı şema üzerinde yan yana çalışabilir.
3. **Taşıma:** donmuş paket, içinde olduğu geçişle birlikte zip olarak ortamlar arası taşınır; geçmişi her ortamda numarayla bulunur.

**Geçiş (release)** paketlerin üstündeki kutu ve **geçiş takvimi**nin birimi: test ortamında yazılır (tarih, dahil edilen paketler, çakışma kararları), tek zip olarak entegrasyona ve prod'a taşınır, her ortamda **toplu** aktifleştirilir. **Entegrasyon prod'un aynasıdır:** orada hiçbir şey yazılmaz, yalnız içe alınır ve geçiş aktifleştirilerek test edilir.

## Referans ne yapıyor
Ortam, paket, geçiş, taşıma kavramı yok. Şema XML'i dosya olarak kopyalanır; geçmiş tutulmaz.

## Biz ne yapıyoruz (karar #26–#31)
- Motor **kütüphane**; HTTP API ve ekran host'undur (README §4: HTTP API v3). Motor `ChangePackageService`, store arayüzleri ve zip formatını verir; host bunları uçlarına ve ekranına bağlar ("Örnek host uçları" aşağıda). Hem arayüz hem uzak API aynı servisi çağırır.
- **Ortam rolü** `WorkflowEngineOptions.EnvironmentRole`: `Development` (test), `Staging` (entegrasyon), `Production`. Yazma işlemleri (şema kaydı, paket açma/düzenleme, geçiş açma/güncelleme/çakışma çözme) yalnız `Development`'ta; değişiklik bağlamı yalnız `Development`'ta. `Staging` ve `Production` yalnız import, geçiş aktifleştirme, export ve yaşam döngüsü işaretleri (`Released`). İhlal → `EnvironmentRoleException`.
- Ortam sırası (test → int → prod) **zorlanmaz**, manifest'teki `originChain` kaydedilir; host `AllowedSourceEnvironments` ile kısıtlayabilir.
- Paket yaşam döngüsü `Open → Frozen → Released`, yan çıkış `Cancelled`. `Freeze` içeriği parmak iziyle dondurur ve paketi **geçiş takvimine aday** yapar. **Aday otomatik dahil olmaz**; geçişe dahil etme açık bir çağrıdır.
- Export yalnız donmuş paketten / mühürlü geçişten; içerik donma anındaki hash'le uyuşmazsa reddedilir. Paket bir kez export edilince içeriği değişmez; geçiş her zaman yeniden açılabilir, her export yeni **revizyon**dur.
- Import iki adım: **plan** → **uygula** (tek transaction). Versiyonlar **pasif** gelir (karar #24). Geçiş zip'i hedefte geçişi ve paketlerini `Imported` olarak oluşturur/günceller.
- Geçişte aynı `namespace/code` için farklı versiyon = **çakışma**; çözülmeden mühür yok. Çözüm "birini seç" ya da **birleştirme paketi** (donmuş kaynaklardan, `PendingMerges` ile).
- `ActivateReleaseAsync`: etkin kümeyi tek etki kontrolüyle (`CheckBatch`) tek transaction'da aktif yapar; geçişin daha önce aktif yaptığı ama artık etkin olmayan versiyonları pasife alır (`ActivatedVersions` izi). `Production`'da başarılı aktifleştirme geçişi ve paketlerini `Released` yapar; `Released` geçişe yeni revizyon import'u reddedilir.
- Şema versiyonu `basedOn` taşır; `SchemeDiff` iki versiyonu öğe düzeyinde karşılaştırır (MVP). Birleştirme yardımcısı (önizle/seç/uygula) v1.1.

## Alanlar

### ChangePackage
```
ChangePackage(Id, ChangeNumber, Title, Description?, Status: Open|Frozen|Released|Cancelled,
              Origin: Local|Imported(sourceEnvironment, chain[]), TenantId?,
              CreatedBy, CreatedAt, FrozenBy?, FrozenAt?, ClosedBy?, ClosedAt?, CloseNote?,
              ReleaseNumber?, Sources[]?, MergedInto?, PendingMerges[]?, Items[], Version)
ChangeItem(Kind: Scheme|Calendar|Grant, Key, Version?, HashAtAdd, HashAtFreeze?)
   Scheme   → Key = "finance.invoicing/InvoiceApproval", Version = "1.2.0"
   Calendar → Key = "default"              (versiyonsuz; katalogdaki hâli)
   Grant    → Key = grantId                (varsayılan dışarıda; özneler ortama özgü)
PendingMerge(SchemeRef, Candidates[]: (changeNumber, version))      // yalnız birleştirme paketinde
```
- `ChangeNumber` dışarıdan gelir (değişiklik yönetimi aracı), motor üretmez. `[A-Za-z0-9._-]{1,64}`, ortam içinde `(tenant, changeNumber)` benzersiz; tekrar → `ChangeNumberConflictException`.
- Öğe eklenirken içerik hash'i `HashAtAdd`; dondururken `HashAtFreeze`. Bir versiyon birden fazla pakette öğe olabilir (aynı kaydı paylaşırlar; `WhoHoldsAsync`).
- `AddWithDependencies`: şemanın call activity hedefleri paket bağlamında çözülen versiyonlarıyla öğe olur; listede görünür, çıkarılabilir.
- `Sources` birleştirme paketinde kaynak numaraları; kaynaklarda `MergedInto`.

### Release
```
Release(Id, ReleaseNumber, Title, Notes?, PlannedAt?, CutoffAt?, Status: Open|Sealed|Released|Cancelled, Origin, TenantId?,
        CreatedBy, CreatedAt, SealedBy?, SealedAt?, ClosedBy?, ClosedAt?,
        Packages[]: changeNumber, Resolutions[]: (SchemeRef, WinnerVersion, DecidedBy, DecidedAt, Note),
        ActivatedVersions[]: (SchemeRef, SchemeVersion), Version)
```
- `PlannedAt` takvim tarihi, `CutoffAt` paket kabul kesme tarihi (sonrası `ReleaseCutoffException`, `force` ile aşılır ve kayda geçer). `ListReleasesAsync(from, to)` takvimdir.
- Bir paket aynı anda tek `Open`/`Sealed` geçişte. Dahil edilebilmesi için `Frozen` ve bu ortamda olmalı.
- **Etkin küme** = paket öğelerinin birleşimi; çakışan `ref`'lerde `Resolutions` kazananı söyler. Kazanan, geçişteki bir paketin öğesi olmalı.

### Değişiklik bağlamı
```
ChangeContext(Kind: Change|Release, Number)        // CreateInstanceParams.Context
ProcessInstanceRecord.ContextKind?, ContextNumber?  // kalıcı, child'lara miras
```

### Paket (zip) formatı
```
manifest.json      formatVersion, kind: Package|Release, number, revision, sourceEnvironment, originChain[],
                   createdAt, createdBy, engineVersion,
                   release: { title, plannedAt, cutoffAt, packages[]: { changeNumber, title, sources[]? }, conflicts[], resolutions[] }   (Release'de)
                   items[]: { kind, key, version, hash, basedOn?, isActiveAtSource, tenantId }
schemes/<namespace>/<code>/<version>.json
calendars/<name>.json
grants.json        (isteğe bağlı)
```
Şema JSON'ları katalog formatı; `schemeId`, `supersededBy`, `isActive` **pakete girmez**. Geçiş zip'i yalnız **etkin** öğeleri taşır; kaybeden versiyonlar manifest'te `conflicts` altında adıyla kalır.

## Ortam rolleri
| İşlem | Development | Staging | Production |
|---|---|---|---|
| Değişiklik bağlamıyla süreç açma | var | yok | yok |
| Şema kaydı (`SchemeCatalog.SaveAsync`), tek versiyon aktif/pasif | var | yok | yok |
| Paket açma / düzenleme / freeze / cancel / birleştirme | var | yok | yok |
| Geçiş açma / güncelleme / dahil etme / çözme / seal | var | yok | yok |
| Import (paket, geçiş) | var | var | var |
| `ActivateReleaseAsync` | var (prova) | var | var (→ `Released`) |
| Export | var | var | var (yedek) |
| `MarkReleasedAsync` (dış sistem işareti) | var | var | otomatik |
| Okuma, listeleme, `WhoUses`, `WhoHolds`, diff | var | var | var |

## Çözümleme: bağlam kuralı
`SchemeResolver.ResolveAsync(ref, pattern, tenant, context?)`:
1. `context == null` → varsayılan: aktif, süpersede edilmemiş adaylar içinde desene uyan en yüksek ([Versioning](versioning.md)).
2. `context = Change(n)`: paket `Open` veya `Frozen` olmalı (`Released`/`Cancelled` → `ChangeContextClosedException`). Paketin öğeleri içinde `ref` için desene uyan versiyonlar varsa **yalnız onlar** aday (aktiflik aranmaz). Birleştirme paketinde `ref` `PendingMerges`'te ise kaynak adaylardan desene uyan **en yüksek** (çözüm yoldadır). Yoksa adım 1.
3. `context = Release(r)`: etkin küme içinde `ref` için çakışma var ve çözüm yok → `ReleaseConflictException`; çözüm var → kazanan desene uyuyorsa o; çakışma yok → paket kuralı. Hiç yoksa adım 1.
4. Rol `Development` değilse `context != null` → `EnvironmentRoleException`.
5. Cache `(kind, number) → öğe kümesi`; paket/geçiş değişince `Invalidate`.

Bağlam yalnız çözümleme anlarında etkilidir: `CreateInstance`, child yaratma (parent'ın bağlamı miras), göç. Instance açıldıktan sonra `schemeId` sabittir.

**Kaydetme bağlamı:** `SaveOptions.Context = Change(n)`. Validator'ın `schemeLookup` kancası bağlamla çözer (pasif child'a referans SCH092'de düşmez). Kaydedilen versiyon pakete öğe olarak eklenir/güncellenir; `PendingMerges`'te ise oradan düşer. Paket `Open` değilse kayıt yapılmadan `ChangePackageFrozenException`. Pasif versiyonun üzerine yazma etki kontrolüne girmez.

## Yaşam döngüleri
```
Paket:   Open ──freeze──▶ Frozen ──(geçiş Released)──▶ Released
           ▲                │
           └───unfreeze─────┘   yalnız export edilmemiş, geçişte değil, MergedInto boş
         Open | Frozen ──cancel──▶ Cancelled   (geçişte değilse)

Geçiş:   Open ──seal──▶ Sealed ──activate (Production) | MarkReleased──▶ Released
           ▲              │
           └───reopen─────┘   her zaman (sonraki export yeni revizyon)
         Open | Sealed ──cancel──▶ Cancelled   (paketler Frozen kalır, serbest)
```
- **Paket oluşturma** (`Development`): numara + başlık (+ açıklama, + isteğe bağlı başlangıç öğeleri). Oluşturan `CreatedBy`. `PATCH` yalnız başlık/açıklama/not; numara kimliktir. Silme yalnız `Open`, oluşturan ya da öğe namespace'lerinde `Manage`.
- **Freeze:** öğe hash'leri → `HashAtFreeze`; `PendingMerges` boş değilse `PendingMergesException`. **Unfreeze** kuralı yukarıda. **Cancel:** `deleteUnusedVersions=true` ise paketin pasif, başka pakette olmayan ve instance'ı olmayan versiyonları `ISchemeStore.DropUnused` ile silinir (varsayılan `false`); birleştirme paketi iptalinde kaynakların `MergedInto` temizlenir; geçişteyken `PackageInReleaseException`.
- **Birleştirme paketi** `CreateMergePackageAsync(changeNumber, title, sources[])`: her kaynak `Frozen`, aynı ortamda, `MergedInto` boş (`SourceNotFrozenException` / `AlreadyMergedException`); ≥ 2 kaynak, üst sınır yok. Çakışmayan öğeler kopyalanır; aynı `ref` için farklı versiyon getiren kaynaklar `PendingMerges`'e düşer. Geliştirici birleşik versiyonu `context=merge` ile kaydeder (elle tasarımcıda; v1.1'de `MergeAssistant`). Zincirleme birleştirme serbest (`Sources` doğrudan kaynaklar).
- **Geçişe dahil etme** `AttachPackagesAsync(release, changeNumbers[])`: her paket `Frozen`, başka açık geçişte değil, geçiş `Open`, `CutoffAt` geçilmemiş (ya da `force`); hepsi birden ya da hiçbiri. Birleştirme paketi dahil edilince kaynakları geçişten çıkarılır (`DetachedReason = MergedInto`). **Çıkarma** o pakete dayanan `Resolutions`'ı siler.
- **Seal:** çakışma kalmışsa `ReleaseConflictException`. **Reopen:** her zaman; sonraki export revizyon+1.
- **Export:** paket `Frozen` / geçiş `Sealed` şart; öğeler yeniden okunur, hash ≠ `HashAtFreeze` → `ChangePackageStaleException(items)`; geçişte etkin küme; `PackageWriter`; `IPackageBlobStore`; `ExportRecord(revision)`.
- **Import:** `PlanImportAsync(zip, options, principal) : ImportPlan` — manifest; `AllowedSourceEnvironments`; aynı numaralı **Local** paket/geçiş → `ChangeNumberConflictException`; hedefte `Released` geçiş → `ReleaseClosedException`; öğeler çağrı grafına göre sıralı (child önce); her öğe `Create | Skip (aynı hash) | Overwrite (aynı versiyon farklı hash) | Denied`; etki raporu. `ImportAsync(zip, ImportOptions { Overwrite=false, Force=false, ApplyActivation=false })`: `Overwrite` gerekip `Overwrite=false` → `ImportConflictException(plan)`; tek transaction: geçiş ve paketler `Imported` (`Frozen`/`Sealed`, `originChain += source`), varsa güncellenir; her şema `SchemeCatalog.SaveAsync(def, p, SaveOptions { Overwrite, Force, Context = Change(number) })` (rol kontrolü import yolunda atlanır; bu, Staging/Production'a içerik girmenin tek yoludur); takvimler, grant'lar; `ApplyActivation` → `SetActiveAsync`; `ImportRecord`.
- **Toplu aktifleştirme** `ActivateReleaseAsync(release, force) : ImpactReport`: geçiş `Sealed`; `changes = etkin küme Activate[] + (ActivatedVersions \ etkin küme) Deactivate[]`; `ImpactChecker.CheckBatch(changes)`; `HasErrors && !force` → `SchemeImpactException`; tek transaction; `ActivatedVersions = etkin küme`; `Production`'da ardından `MarkReleased` (geçiş + paketler + birleştirme kaynakları `Released`).
- **MarkReleasedAsync(release, note):** dış sistem canlıya çıkış sonrası test/entegrasyonda çağırır; kaskad aynı. Released paketle bağlam açılamaz; `unfreeze`, `cancel`, dahil etme reddedilir.

## Yetki
| İşlem | İzin |
|---|---|
| Paket/geçiş oluşturma, kendi paketini düzenleme | herhangi bir namespace'te en az bir grant |
| Öğe ekleme, freeze, export | öğe namespace'lerinde `Read` |
| Bağlamla kaydetme | kaydedilen şemanın namespace'inde `Create`/`Update` |
| Import plan | hedef namespace'lerde `Read` |
| Import uygula | yeni `code` → `Create`, var olan → `Update`; `ApplyActivation` → `Activate` |
| Geçişe dahil etme / çıkarma, çakışma çözümü, seal | kazanan/etkilenen namespace'lerde `Update` |
| `ActivateReleaseAsync`, `MarkReleasedAsync`, cancel (başkasının paketi) | ilgili namespace'lerde `Activate` |
Kontroller `NamespaceAuthorizer` (N-03) ile; ret `NamespaceAccessDeniedException` + `SchemeAccessDenied`.

## Servis yüzeyi
```csharp
public sealed class ChangePackageService                      // Runtime/Transfer
{
    // paket
    Task<ChangePackage> CreatePackageAsync(string changeNumber, string title, string? description, IReadOnlyList<ChangeItemKey>? initialItems, WorkflowPrincipal p, CancellationToken ct);
    Task<ChangePackage> CreateMergePackageAsync(string changeNumber, string title, IReadOnlyList<string> sources, WorkflowPrincipal p, CancellationToken ct);
    Task<ChangePackage> UpdatePackageAsync(string changeNumber, string? title, string? description, WorkflowPrincipal p, CancellationToken ct);
    Task<ChangePackage> AddItemAsync(string changeNumber, ChangeItemKey key, bool withDependencies, WorkflowPrincipal p, CancellationToken ct);
    Task<ChangePackage> RemoveItemAsync(string changeNumber, ChangeItemKey key, WorkflowPrincipal p, CancellationToken ct);
    Task<ChangePackage> FreezePackageAsync(string changeNumber, string? note, WorkflowPrincipal p, CancellationToken ct);
    Task<ChangePackage> UnfreezePackageAsync(string changeNumber, WorkflowPrincipal p, CancellationToken ct);
    Task<ChangePackage> CancelPackageAsync(string changeNumber, string? note, bool deleteUnusedVersions, WorkflowPrincipal p, CancellationToken ct);
    Task DeletePackageAsync(string changeNumber, WorkflowPrincipal p, CancellationToken ct);
    Task<ChangePackage?> GetPackageAsync(string changeNumber, WorkflowPrincipal p, CancellationToken ct);
    Task<PagedResult<ChangePackageHeader>> ListPackagesAsync(PackageQuery q, WorkflowPrincipal p, CancellationToken ct); // changeNumber?, status?, origin?, createdBy?, from?, to?, releaseNumber? (null = takvime aday)
    Task<IReadOnlyList<string>> WhoHoldsAsync(SchemeRef r, SchemeVersion v, WorkflowPrincipal p, CancellationToken ct);
    // geçiş (takvim)
    Task<Release> CreateReleaseAsync(string releaseNumber, string title, DateTimeOffset? plannedAt, DateTimeOffset? cutoffAt, string? notes, WorkflowPrincipal p, CancellationToken ct);
    Task<Release> UpdateReleaseAsync(string releaseNumber, string? title, DateTimeOffset? plannedAt, DateTimeOffset? cutoffAt, string? notes, WorkflowPrincipal p, CancellationToken ct);
    Task<Release> AttachPackagesAsync(string releaseNumber, IReadOnlyList<string> changeNumbers, bool force, WorkflowPrincipal p, CancellationToken ct);
    Task<Release> DetachPackageAsync(string releaseNumber, string changeNumber, WorkflowPrincipal p, CancellationToken ct);
    Task<IReadOnlyList<ReleaseConflict>> GetConflictsAsync(string releaseNumber, WorkflowPrincipal p, CancellationToken ct);
    Task<Release> ResolveConflictAsync(string releaseNumber, SchemeRef r, SchemeVersion winner, string? note, WorkflowPrincipal p, CancellationToken ct);
    Task<Release> SealReleaseAsync(string releaseNumber, WorkflowPrincipal p, CancellationToken ct);
    Task<Release> ReopenReleaseAsync(string releaseNumber, WorkflowPrincipal p, CancellationToken ct);
    Task<Release> CancelReleaseAsync(string releaseNumber, string? note, WorkflowPrincipal p, CancellationToken ct);
    Task<Release> MarkReleasedAsync(string releaseNumber, string? note, WorkflowPrincipal p, CancellationToken ct);
    Task<Release?> GetReleaseAsync(string releaseNumber, WorkflowPrincipal p, CancellationToken ct);
    Task<PagedResult<ReleaseHeader>> ListReleasesAsync(ReleaseQuery q, WorkflowPrincipal p, CancellationToken ct);  // from/to (PlannedAt), status, origin
    Task<ImpactReport> ActivateReleaseAsync(string releaseNumber, bool force, WorkflowPrincipal p, CancellationToken ct);
    // taşıma
    Task<(ExportRecord Record, Stream Zip)> ExportAsync(TransferRef target, WorkflowPrincipal p, CancellationToken ct);  // Package(n) | Release(r)
    Task<Stream> DownloadExportAsync(TransferRef target, int revision, WorkflowPrincipal p, CancellationToken ct);
    Task<ImportPlan> PlanImportAsync(Stream zip, ImportOptions o, WorkflowPrincipal p, CancellationToken ct);
    Task<ImportResult> ImportAsync(Stream zip, ImportOptions o, WorkflowPrincipal p, CancellationToken ct);
}
```
`WorkflowQueries.ListByContextAsync(ChangeContext, status?, page)` (O-05). `SchemeCatalog.DiffAsync(ref, from, to, p)` (E-04).

## Örnek host uçları (`samples/InvoiceApproval` host)
Motorun parçası değil; servis metotlarının bire bir REST karşılığı. Kimlik `Authorization` başlığından, host `ISubjectResolver` ile `WorkflowPrincipal`'a çevirir. Hatalar `409` + hata kodu (`SchemeVersionExists`, `SchemeImpact`, `ChangePackageFrozen`, `ChangePackageStale`, `ReleaseConflict`, `EnvironmentRole`, …), gövdede detay/rapor.
```
POST   /api/change-packages                          { changeNumber, title, description?, items?[] }
POST   /api/change-packages/merge                    { changeNumber, title, sources[] }
PATCH  /api/change-packages/{n}                      { title?, description? }
GET    /api/change-packages?changeNumber=&status=&origin=&createdBy=&from=&to=&releaseNumber=
GET    /api/change-packages/{n}                      → paket + öğeler + pendingMerges + export/import geçmişi
POST   /api/change-packages/{n}/items                { key, withDependencies }
DELETE /api/change-packages/{n}/items/{key}
POST   /api/change-packages/{n}/freeze | unfreeze
POST   /api/change-packages/{n}/cancel               { note?, deleteUnusedVersions? }
DELETE /api/change-packages/{n}
POST   /api/change-packages/{n}/export               → zip, X-Export-Revision
GET    /api/change-packages/{n}/exports/{rev}        → zip

POST   /api/releases                                 { releaseNumber, title, plannedAt?, cutoffAt?, notes? }
PATCH  /api/releases/{r}                             { title?, plannedAt?, cutoffAt?, notes? }
GET    /api/releases?from=&to=&status=&origin=       → takvim
GET    /api/releases/{r}                             → paketler, kararlar, revizyonlar, activatedVersions
POST   /api/releases/{r}/packages                    { changeNumbers[], force? }
DELETE /api/releases/{r}/packages/{n}
GET    /api/releases/{r}/conflicts
POST   /api/releases/{r}/conflicts/resolve           { scheme, winner, note? }
POST   /api/releases/{r}/seal | reopen
POST   /api/releases/{r}/cancel                      { note? }
POST   /api/releases/{r}/release                     { note? }            // MarkReleased
POST   /api/releases/{r}/activate                    { force? }           → ImpactReport
POST   /api/releases/{r}/export                      → zip, X-Export-Revision
GET    /api/releases/{r}/exports/{rev}

POST   /api/imports/plan                             multipart file      → ImportPlan
POST   /api/imports                                  multipart file; overwrite?, force?, applyActivation?

POST   /api/schemes?context={n}&overwrite=&force=    şema JSON           // SchemeCatalog.SaveAsync
GET    /api/schemes/{ns}/{code}/next-version
GET    /api/schemes/{ns}/{code}/diff?from=&to=       → SchemeDiff (E-04)
GET    /api/schemes/{ns}/{code}/{v}/who-uses | who-holds
POST   /api/schemes/{ns}/{code}/{v}/activate | deactivate   { force? }

POST   /api/processes                                { schemeCode, schemeVersion?, context?: { kind, number }, parameters }
GET    /api/processes?contextNumber=
```

## Gözlemlenebilirlik
Event zarfına `contextKind`, `contextNumber`; `ActivityStay`/`StageStay`'e aynı; `StayQuery.Context`. Katalog event'leri (`processId = Guid.Empty`): `ChangePackageCreated`, `ChangePackageFrozen`, `ChangePackageCancelled`, `ChangePackageExported`, `ChangePackageImported`, `MergePackageCreated`, `ReleaseCreated`, `ReleaseUpdated`, `ReleaseSealed`, `ReleaseConflictResolved`, `ReleaseExported`, `ReleaseImported`, `ReleaseActivated`, `ReleaseReleased`, `ReleaseCancelled`. Metrikler: `workflow.transfer.export_total` / `import_total` (kind, result), `workflow.transfer.stale_total`, `workflow.context.resolutions_total` (kind), `workflow.release.activations_total` (role, forced).

## Örnek senaryo — baştan sona hikâye
Teknik olmayan okuyucu için; E-03 kabul testleri bu adımları birebir izler.

Kavramlar: **Akış (şema)** bir işin adım adım tarifi (Fatura Onayı). **Bileşen** başka akışların çağırdığı küçük akış (Kredi Kontrolü). **Versiyon** akışın numaralı hâli; eskiler silinmez; her versiyon **aktif** (herkes kullanır) ya da **pasif**tir (var ama görünmez); yeni kaydedilen pasif doğar. **Ortam**: test (yazılan yer), entegrasyon (prod'un aynası), prod. **Değişiklik paketi**: değişiklik numarasını taşıyan kutu. **Geçiş**: aynı takvim tarihinde prod'a gidecek paketlerin kutusu.

1. **İstek gelir.** Finans: "50.000 TL üstü faturalara ikinci müdür onayı." Numara **CHG-1041**. Prod'da ve test'te Fatura Onayı 1.1.3 aktif.
2. **Ayşe paketi açar** (test ortamı, ekrandan ya da değişiklik aracı API'den): numara CHG-1041, başlık. Paket **Açık**, boş. Bu numarayla açılan fatura henüz 1.1.3 ile çalışır.
3. **Ayşe akışı değiştirir.** 1.1.3'ü açar, "Farklı kaydet", sistem 1.1.4 önerir, Ayşe **1.2.0** yazar, "Hangi pakete?" → CHG-1041. 1.2.0 **pasif** kaydedilir ve pakete öğe olur. Ayşe adımı ekler, aynı 1.2.0'ın üzerine defalarca yazar; pasif olduğu için kimseyi etkilemez.
4. **Ayşe test eder.** "Yeni fatura" ekranındaki değişiklik numarası alanına CHG-1041 yazar (yalnız test ortamında vardır). Motor pakette Fatura Onayı'nı bulur, pasif 1.2.0'ı kullanır. Aynı anda Mehmet numarasız fatura açar: 1.1.3. Faturanın çağırdığı Kredi Kontrolü pakette yok, varsayılanıyla çalışır. **Pakete girmeyen her şey dokunulmamış hâliyle çalışır.**
5. **Aynı akışta ikinci değişiklik.** **CHG-1057** "reddedilen faturaya e-posta." Can 1.1.3'ten **1.1.4** kaydeder, CHG-1057'ye bağlar. Test'te üç versiyon yan yana: 1.1.3 aktif, 1.1.4 (CHG-1057), 1.2.0 (CHG-1041). Çarpışmazlar.
6. **Bileşen de değişirse.** Ayşe Kredi Kontrolü **1.2.0** kaydeder (CHG-1041), Fatura Onayı'ndaki çağrıyı "1.2.*" yapar. Doğrulama paketi de saydığı için pasif bileşen kabul edilir. Paket iki öğe taşır.
7. **Dondurma.** Ayşe "Dondur" der: öğe listesi ve parmak izleri donar, paket **takvime aday** olur; hâlâ bağlamla test edilebilir. Can da CHG-1057'yi dondurur. Donmak geçişe girmek değildir; paketler bekler.
8. **Geçiş takvimi** (test ortamı). Sürüm ekibi ya da değişiklik aracı API'den **R-2026-12** geçişini açar: tarih 20 Aralık, kesme 15 Aralık. Tarih değişirse günceller. Takvimde bu ve sonraki geçişler görünür.
9. **Geçişe dahil etme.** Aday listesinde CHG-1041 ve CHG-1057 görünür; sürüm ekibi ikisini **açıkça** geçişe ekler. Sistem hemen uyarır: **çakışma** — ikisi de Fatura Onayı getiriyor (1.2.0 ve 1.1.4). Geçiş çözülmeden mühürlenemez.
10. **Birleştirme.** İki yol: (a) "1.2.0 kazansın", Can'ın e-postası sonraki geçişe, karar notla; (b) **birleştirme paketi**: CHG-1041 ve CHG-1057 (ikisi de donmuş) kaynak gösterilerek **CHG-1070** açılır. Çakışmayan öğeler (Kredi Kontrolü 1.2.0) kendiliğinden gelir; Fatura Onayı "birleştirme bekliyor" listesine düşer. Ayşe 1.2.0'ı taban alıp e-posta adımını ekler, **1.2.1** olarak CHG-1070'e kaydeder (v1.1'de yardımcı, iki tarafın farklarını gösterip seçtirir). CHG-1070 bağlamla test edilir, dondurulur, geçişe eklenir; kaynakları geçişten kendiliğinden çıkar, çakışma kapanır. Ekip (b)'yi seçer.
11. **Prova, mühür, dışa aktarma.** İsteyen test'te R-2026-12 numarasıyla fatura açıp hepsini birlikte dener. Geçiş mühürlenir ve tek zip olarak dışa aktarılır: içinde yalnız **etkin** öğeler (Fatura Onayı 1.2.1, Kredi Kontrolü 1.2.0), manifest'te paketler, kaynaklar ve kararlar.
12. **Entegrasyon.** Zip yüklenir: önce **plan** ("1.2.1 yeni eklenecek; Kredi Kontrolü 1.2.0 yeni eklenecek"), sonra **uygula**. Her şey pasif; geçiş ve paketleri "test'ten geldi" etiketiyle oluşur. Entegrasyonda numara alanı yoktur; test için **geçiş aktifleştirilir**: etkin küme tek seferde, tek etki kontrolüyle aktif olur. Entegrasyon artık prod'un geçiş sonrası hâlidir; testçi normal fatura açar, herkes yeni versiyonları görür.
13. **Düzeltme döngüsü.** Hata çıkarsa entegrasyonda dokunulmaz. Test'te yeni paket (CHG-1041-fix → 1.2.2), test, dondur; geçiş yeniden açılır, paket eklenir, çakışma çözülür (kazanan 1.2.2), mühür, export (revizyon 2). Entegrasyon yeniden import eder, yeniden aktifleştirir: 1.2.2 aktif, geçişin daha önce aktif yaptığı 1.2.1 pasif. Entegrasyon ve prod eşit kalır.
14. **Prod.** Entegrasyondan export (manifest'te zincir: test → int → prod), prod'da plan → uygula, hepsi pasif. Geçiş gününde "Geçişi aktif yap": aynı etki kontrolü; Yıl Sonu Kapanış akışı Fatura Onayı'ndan artık olmayan bir çıktı okuyorsa durur ve listeyi gösterir; yetkili vazgeçer ya da bilerek geçer (kayda geçer). Başarılıysa geçiş ve paketleri prod'da **Released** olur; bu geçişe yeni revizyon kabul edilmez, düzeltme yeni geçiştir. Fatura Onayı 1.1.3'ün Kredi Kontrolü'nü "1.1.*" çağırması etkilenmez; sürmekte olan faturalar kendi versiyonlarında biter.
15. **Kapanış ve iz.** Değişiklik aracı test ve entegrasyonda da geçişi "Released" işaretler; paketler kaskadla kapanır, bağlam olarak kullanılamaz. Üç ortamda "CHG-1041" ya da "R-2026-12" arandığında aynı paketler, kaynaklar, nereden ne zaman geldiği, çakışmanın nasıl çözüldüğü ve nerede aktif yapıldığı görünür.

Kısaca: **paket seçimi belirler, bağlam yalnız test'te görünür kılar, dondurma neyi test ettiğini sabitler, geçiş takvimi test'te yazılır ve açık çağrıyla doldurulur, birleştirme paketi çakışmayı içerikle çözer, zip taşır, entegrasyon aynadır ve geçiş aktifleştirilerek test edilir, prod'da aktifleştirme geçişi kapatır.**

## MVP durumu
E-01, E-02, E-03, E-04 MVP. E-05 birleştirme yardımcısı v1.1. v2: grant taşıma varsayılanı, takvim versiyonlama, ortam sırası zorlama, `TerminateByContextAsync`, tenant eşleme, prod acil düzeltme yolu (`Emergency` izni).

## İlişkili
[Versioning](versioning.md) · [Namespace](namespace.md) · [Scheme](scheme.md) · [Subprocess](subprocess.md) · [Workflow Runtime](workflow-runtime.md) · [Process Instance](process-instance.md) · [Persistence](persistence.md) · [Observability](observability.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md). E-01 P-00 ile aynı dalgada (Dalga 3; `ContextKind/ContextNumber` `ProcessInstanceRecord`'a girer). E-02 Dalga 3 (K-09 sonrası). E-04 Dalga 4 (K-09 sonrası, saf Core). E-03 Dalga 7 (V-02, N-03 sonrası; `ListByContextAsync` gövdesini E-03 yazar, O-05 (Dalga 8) ona delege eder — README §8 Kritik yol). E-05 Dalga 10 (v1.1). Kritik yolda değil.

### [ ] E-01 · `ChangePackage` / `Release` modeli ve store'lar
- **Girdi:** V-01 (`SchemeRef`, `SchemeVersion`), N-01, P-00.
- **Çıktı:** Abstractions'ta `ChangePackage`, `ChangeItem`, `ChangeItemKind`, `ChangeItemKey`, `PendingMerge`, `PackageStatus`, `PackageOrigin`, `Release`, `ReleaseStatus`, `ReleaseResolution`, `ChangeContext`, `ContextKind`, `ExportRecord`, `ImportRecord`, `IChangePackageStore`, `IReleaseStore`, `IPackageBlobStore`; P-10/P-11 implementasyonları; tablolar.
- **Adımlar:**
  1. Tipler "Alanlar" bölümü birebir; `ChangeItemKey(Kind, Key, Version?)` `readonly record struct`, `Parse("scheme:finance.invoicing/InvoiceApproval@1.2.0")`, `ToString()`.
  2. `IChangePackageStore { CreateAsync; UpdateAsync(pkg, expectedVersion) : bool; GetAsync(changeNumber, tenantId?); ListAsync(PackageQuery) : PagedResult; DeleteAsync(id); FindHoldersAsync(SchemeRef, SchemeVersion, tenantId?) : IReadOnlyList<string>; AddExportAsync(ExportRecord); AddImportAsync(ImportRecord); ListExportsAsync(packageId); ListImportsAsync(packageId); }`
  3. `IReleaseStore { CreateAsync; UpdateAsync(rel, expectedVersion) : bool; GetAsync(releaseNumber, tenantId?); ListAsync(ReleaseQuery) : PagedResult; FindOpenReleaseOfPackageAsync(changeNumber) : string?; AddExportAsync; AddImportAsync; }`
  4. `IPackageBlobStore { PutAsync(key, Stream); GetAsync(key) : Stream; DeleteAsync(key); }` — varsayılan `workflow_package_blob` (`bytea`), host blob depoyla değiştirebilir.
  5. `ProcessInstanceRecord.ContextKind: ContextKind?`, `ContextNumber: string?` (R-02 sahibine PR veya burada). `IProcessStore.ListByContextAsync(ChangeContext, status?, page)`.
  6. Tablolar (P-11): `workflow_change_package(id uuid pk, change_number text, title text, description text null, status smallint, origin smallint, source_environment text null, origin_chain jsonb, release_number text null, sources jsonb null, merged_into text null, pending_merges jsonb null, tenant_id text null, created_by text, created_at timestamptz, frozen_by text null, frozen_at timestamptz null, closed_by text null, closed_at timestamptz null, close_note text null, version int)`; unique `(change_number, coalesce(tenant_id,''))`; index `(status)`, `(release_number)`, `(created_at)`. `workflow_change_item(package_id uuid, kind smallint, key text, version text null, hash_at_add text, hash_at_freeze text null, pk(package_id, kind, key, coalesce(version,'')))`; index `(kind, key, version)`. `workflow_release(id uuid pk, release_number text, title text, notes text null, planned_at timestamptz null, cutoff_at timestamptz null, status smallint, origin smallint, source_environment text null, origin_chain jsonb, resolutions jsonb, activated_versions jsonb, tenant_id text null, created_by, created_at, sealed_by null, sealed_at null, closed_by null, closed_at null, version int)`; unique `(release_number, coalesce(tenant_id,''))`; index `(planned_at)`, `(status)`. `workflow_release_package(release_id uuid, change_number text, detached_reason smallint null, pk)`. `workflow_transfer_export(id uuid pk, target_kind smallint, target_number text, revision int, manifest jsonb, blob_key text, size_bytes bigint, created_by, created_at)`; unique `(target_kind, target_number, revision)`. `workflow_transfer_import(id uuid pk, target_kind smallint, target_number text, source_environment text, source_revision int, plan jsonb, result jsonb, imported_by, imported_at)`. `workflow_package_blob(key text pk, data bytea, created_at)`. `workflow_process_instance`'a `context_kind smallint null, context_number text null`; index `(context_number) where context_number is not null`. Stay tablolarına `context_kind`, `context_number`.
- **Kabul testi:** sözleşme (InMemory + Postgres): aynı `change_number` ikinci kayıt → unique; `UpdateAsync` yanlış `expectedVersion` → `false`; `FindHoldersAsync` iki pakette aynı versiyon → ikisi; `FindOpenReleaseOfPackageAsync` yalnız `Open`/`Sealed` geçişi döner; `ListAsync(releaseNumber: null, status: Frozen)` yalnız adayları; blob put/get 1 MB; `ListByContextAsync` yalnız o bağlamın instance'ları.

### [ ] E-02 · Paket formatı: manifest, zip yazıcı/okuyucu
- **Girdi:** K-09 (parser), V-01.
- **Çıktı:** `Core/Transfer/PackageManifest.cs`, `PackageWriter.cs`, `PackageReader.cs`, `PackageFormatException`. (`System.IO.Compression` BCL; yeni NuGet yok.)
- **Adımlar:**
  1. `PackageManifest` "Paket formatı" bölümü birebir; `formatVersion = 1`; `ManifestItem(Kind, Key, Version?, Hash, BasedOn?, IsActiveAtSource, TenantId?)`; `ManifestRelease(Title, PlannedAt?, CutoffAt?, Packages[], Conflicts[], Resolutions[])`.
  2. `PackageWriter.Write(manifest, IReadOnlyList<(ManifestItem, string json)>) : Stream` — deterministik sıra, `CompressionLevel.Optimal`, UTF-8, LF.
  3. `PackageReader.Read(Stream) : (PackageManifest, IReadOnlyList<(ManifestItem, string json)>)` — `formatVersion` desteklenmiyor / manifest yok / öğe eksik / fazla dosya / hash uyuşmuyor → `PackageFormatException(code, path)`; açılmış toplam `MaxPackageBytes` üstü → ret. Şema JSON'ları `SchemeJsonParser.Parse` ile doğrulanır (`schemeId`/`isActive`/`supersededBy` varsa **ret**).
- **Kabul testi:** write → read round-trip; eksik manifest, bozuk hash, fazla dosya, desteklenmeyen `formatVersion`, `schemeId` içeren şema → `PackageFormatException` (ayrı kodlar); deterministik: aynı girdi iki kez → byte-eşit zip; Release manifest'i round-trip.

### [ ] E-04 · `SchemeDiff` ve `basedOn`
- **Girdi:** K-04, K-09, V-01.
- **Çıktı:** `Core/Diff/SchemeDiff.cs`, `DiffEntry.cs` (`DiffOp { Added, Removed, Modified }`, `ElementKind`, `ElementName`, `Path?`, `Before?`, `After?`); `SchemeDefinition.BasedOn: SchemeVersion?` (V-01 sahibine not: hash'e girmez, JSON'da `basedOn`); `SchemeCatalog.DiffAsync(ref, from, to, p)` (Read).
- **Adımlar:**
  1. Öğe kümeleri `stages`, `activities`, `transitions`, `commands`, `parameters`, `actors`, `timers` `name` ile eşlenir; `localization` ve kök alanlar (`defaultCalendar`, `visibility`) tek öğe gibi; `designer`, `schemeId`, `version`, `isActive`, `supersededBy`, `basedOn`, `definitionHash` **karşılaştırılmaz**.
  2. `SchemeDiff.Compute(a, b) : IReadOnlyList<DiffEntry>`: yalnız bir tarafta olan → `Added`/`Removed`; ikisinde de olup kanonik JSON'u farklı → alan yolu düzeyinde `Modified` (nesne içi özyineli; dizi alanları (`conditions[]`, `implementation[]`) indeksle).
  3. `SchemeDiff.CommonAncestor(ref, vA, vB, lookup)` `basedOn` zincirinden; yoksa `null`.
  4. `ThreeWay(ancestor, @base, theirs) : IReadOnlyList<MergeChange(Id, Entry, Conflict: bool, Requires[])>` — `theirs`'ın ataya göre değişiklikleri; `base` aynı yolu farklı değere götürmüşse `Conflict`; `Requires`: eklenen transition'ın `from`/`to`'su yalnız `theirs`'ta eklenen activity ise. (E-05 bunu kullanır; burada saf fonksiyon ve testi.)
- **Kabul testi:** aynı şema → boş; activity eklendi → `Added activity:X`; transition expression değişti → `Modified transition:Y conditions[0].expression`; `designer` değişti → boş; üçlü: ata 1.1.3, base 1.2.0 (SLA 2→3 wdays), theirs 1.1.4 (aynı SLA 2→4 wdays) → `Conflict`; theirs yeni activity + ona transition → ikinci `Requires` birincisi; `basedOn` hash'i değiştirmez.

### [ ] E-03 · `ChangePackageService`: yaşam döngüsü, bağlam, geçiş takvimi, export/import, toplu aktifleştirme
- **Girdi:** E-01, E-02, E-04, V-02 (`SchemeResolver`, `ImpactChecker`, `SchemeCatalog`), N-03, SP-02 (`CallActivities`, `MappingValidator`), O-02, O-05.
- **Çıktı:** `Runtime/Transfer/ChangePackageService.cs`, `ReleaseConflictDetector.cs`, `ContextResolver.cs`, `ImportPlanner.cs`, `TransferExceptions.cs` (`EnvironmentRoleException`, `ChangePackageFrozenException`, `ChangePackageStaleException`, `ChangeNumberConflictException`, `ChangeContextClosedException`, `PackageInReleaseException`, `PendingMergesException`, `SourceNotFrozenException`, `AlreadyMergedException`, `ReleaseConflictException`, `ReleaseCutoffException`, `ReleaseClosedException`, `ImportConflictException`), event'ler ve metrikler ("Gözlemlenebilirlik"), `WorkflowEngineOptions.EnvironmentName`, `EnvironmentRole`, `AllowedSourceEnvironments`, `Transfer.MaxPackageBytes`; `CreateInstanceParams.Context`; `SaveOptions.Context`; `WorkflowQueries.ListByContextAsync`; `samples/InvoiceApproval` host'una "Örnek host uçları" bölümündeki uçlar.
- **Adımlar:**
  1. Servis yüzeyi, yetki tablosu, rol tablosu birebir; her mutasyon `UpdateAsync(expectedVersion)` ile optimistic. Rol kontrolü servis girişinde tek yerde (`RoleGuard.Require(Development)`); import yolu `SchemeCatalog.SaveAsync`'i rol kontrolünü atlayan iç imzayla çağırır.
  2. `ContextResolver`: "Çözümleme: bağlam kuralı" 1–5 birebir; `SchemeResolver.ResolveAsync`'in `context` parametresini işler (V-02 arayüzü). R-18 `CreateInstance`, SP-03 child yaratma, R-17 göç bağlamı geçirir.
  3. `SaveOptions.Context`: K-10 `schemeLookup` kancası `ContextResolver` ile; kayıt sonrası `AddItemAsync` (hash güncellenir), `PendingMerges`'ten düşürme; paket `Open` değilse kayıt **yapılmadan** `ChangePackageFrozenException`.
  4. Paket oluşturma/düzenleme/silme kuralları "Yaşam döngüleri" bölümü birebir; `CreateMergePackageAsync` kaynak kontrolü, öğe kopyalama, `PendingMerges` hesaplama (`ReleaseConflictDetector.Detect` aynı fonksiyon, paket kümesi üzerinde), `MergedInto` yazma; `AddItemAsync(withDependencies)`.
  5. `FreezePackageAsync` / `UnfreezePackageAsync` / `CancelPackageAsync` birebir; `Cancel(deleteUnusedVersions)` → `IChangePackageStore.FindHolders` boş ve `IProcessStore` instance yok ise `ISchemeStore.DropUnused`.
  6. Geçiş: `Create/UpdateReleaseAsync`, `AttachPackagesAsync` (hepsi ya da hiçbiri; birleştirme paketinin kaynaklarını `DetachedReason = MergedInto` ile çıkar), `DetachPackageAsync` (dayanan `Resolutions` silinir), `ReleaseConflictDetector.Detect(release, packages) : IReadOnlyList<ReleaseConflict(SchemeRef, (changeNumber, version)[])>`, `ResolveConflictAsync` (kazanan geçişteki bir paketin öğesi), `SealReleaseAsync` (çakışma → `ReleaseConflictException`), `ReopenReleaseAsync` (her zaman; `Released` hariç), `CancelReleaseAsync` (paketler serbest), `MarkReleasedAsync` (kaskad: paketler + birleştirme kaynakları).
  7. `ExportAsync`: durum şartı; hash karşılaştırma → `ChangePackageStaleException(items)`; geçişte etkin küme; `PackageWriter`; blob; `ExportRecord(revision)`; event.
  8. `PlanImportAsync` / `ImportAsync`: "Yaşam döngüleri → Import" birebir; geçiş import'u önce paketleri (`Imported`, `Frozen`) sonra geçişi (`Imported`, `Sealed`, `Resolutions` ve `ActivatedVersions` kopyalı **değil**, boş) oluşturur/günceller; topolojik sıra; `ApplyActivation`.
  9. `ActivateReleaseAsync`: `Sealed` şart; `changes = Activate[etkin] + Deactivate[ActivatedVersions \ etkin]`; `ImpactChecker.CheckBatch`; tek uow; `ActivatedVersions` güncelle; `Production` rolünde `MarkReleased`; `ReleaseActivated`.
  10. Gözlemlenebilirlik: O-01/O-06 stay yazımında `ContextKind/Number`; O-02 zarfı; O-05 `StayQuery.Context`, `ListByContextAsync`; metrikler.
  11. Örnek host: uç tablosu birebir; `409` gövdesi `{ code, message, detail }`; import uçları multipart.
- **Kabul testi (Scenarios, InMemory, üç "ortam" = üç runtime + store, roller Development/Staging/Production):** hikâye adımları birebir: `E03_EmptyPackageRunsDefault` (2), `E03_SaveIntoPackageAddsInactiveItem` (3), `E03_ContextPicksPackageVersion_OthersDefault` (4), `E03_TwoPackagesSameSchemeIsolated` (5), `E03_SaveInContextValidatesAgainstPackage` (6), `E03_FreezeHash_UnfreezeRules_NotAutoAttached` (7), `E03_ReleaseCalendarCreateUpdateList_Cutoff` (8), `E03_AttachExplicit_DetectsConflict` (9), `E03_MergePackage_PendingMerges_SourcesDetached` (10), `E03_ReleaseContextProva_Seal_ExportEffectiveOnly` (11), `E03_StagingImportActivate_NoContext_NoLocalWrite` (12), `E03_FixLoop_ReimportReactivateDeactivatesSuperseded` (13), `E03_ProdActivateMarksReleased_RejectsReimport_ImpactBlocks` (14), `E03_MarkReleasedCascade_ContextClosed_FindEverywhere` (15); ek: `E03_RoleGuards` (Staging'de save/paket/geçiş → `EnvironmentRoleException`), `E03_ChildInheritsContext`, `E03_ImportLocalNumberConflict`, `E03_ImportOverwriteRequiresFlag`, `E03_MergeRequiresFrozenSources_OnePerSource_Chaining`, `E03_CancelMergeRestoresSources`, `E03_CancelDeleteUnusedVersions`, `E03_FreezeBlockedByPendingMerges`.

### [ ] E-05 · `MergeAssistant`: birleştirme önizleme / seçim / uygulama <span>(v1.1)</span>
- **Girdi:** E-03, E-04.
- **Çıktı:** `Runtime/Transfer/MergeAssistant.cs`; `ChangePackageService`'e `GetMergeAsync(changeNumber, SchemeRef)`, `PreviewMergeAsync(changeNumber, SchemeRef, baseVersion)`, `ApplyMergeAsync(changeNumber, SchemeRef, baseVersion, newVersion, selectedIds[], conflictChoices)`; örnek host uçları `GET/POST /api/change-packages/{n}/merges/{scheme}[/preview|/apply]`.
- **Adımlar:**
  1. `GetMergeAsync`: `PendingMerge` adayları, `SchemeDiff.CommonAncestor`, `suggestedBase` = en yüksek aday.
  2. `PreviewMergeAsync`: her diğer aday için `SchemeDiff.ThreeWay(ancestor, base, theirs)`; çakışmasızlar varsayılan seçili; `Requires` kapanışı.
  3. `ApplyMergeAsync`: seçili değişiklikler `base` üzerine uygulanır (`designer` koordinatları eklenen öğe için geldiği adaydan), çakışma kararı eksikse `MergeConflictUnresolvedException`; sonuç `SchemeCatalog.SaveAsync(def with Version = newVersion, BasedOn = base, Context = Change(n))`; "alınmayanlar" listesi döner ve karar notuna yazılır.
- **Kabul testi:** hikâye adım 10'un yardımcıyla yapılan hâli: 1.1.4'ün `NotifyVendor` + transition değişiklikleri 1.2.0 üzerine seçilerek 1.2.1 üretilir, SLA çakışması `base` seçilir; `Requires` seçilmeden `apply` → validator SCH004 yerine önceden `MergeConflictUnresolvedException`; sonuç `PendingMerges`'ten düşer.
