# Change Package (Değişiklik Paketi), Release (Geçiş) ve Ortamlar Arası Taşıma

## Tanım
Bir ortamda (test / entegrasyon / prod) yapılan değişikliklerin **değişiklik numarası** altında toplandığı kutu: hangi şema versiyonları, hangi takvimler. Paket üç iş görür:
1. **Seçim:** değişikliğin hangi varlıklardan oluştuğunu açıkça söyler.
2. **Bağlam:** test ortamında paketteki (henüz pasif) versiyonlar yalnız o paketin numarasıyla açılan süreçlerde çalışır; pakete girmeyen her şey varsayılan hâliyle kalır. Böylece iki paket aynı şema üzerinde yan yana çalışabilir.
3. **Taşıma:** mühürlenmiş paket zip olarak dışa aktarılır, başka ortama içe alınır; geçmişi her ortamda değişiklik numarasıyla bulunur.

**Geçiş (release)** paketlerin üstünde ikinci kutu: aynı geçiş takviminde prod'a gidecek paketler entegrasyon ortamında birleştirilir, çakışmaları çözülür, birlikte test edilir, tek zip olarak taşınır ve prod'da **toplu** aktifleştirilir.

## Referans ne yapıyor
Ortam, paket, taşıma kavramı yok. Şema XML'i dosya olarak kopyalanır; geçmiş tutulmaz.

## Biz ne yapıyoruz (karar #26, #27, #28)
- Motor **kütüphane**; HTTP API ve ekran host'undur (README §4: HTTP API v3). Motor `ChangePackageService` (paket/geçiş yaşam döngüsü, bağlam çözümü, export/import), store arayüzleri ve zip formatını verir; host bunları kendi uçlarına ve ekranına bağlar. "Hem API hem arayüz" iki giriş, tek servis.
- Ortam kimliği `WorkflowEngineOptions.EnvironmentName`; başka ortamı motor tanımaz, yalnız paket taşır. Ortam sırası (test → int → prod) **zorlanmaz**, manifest'teki `origin` zinciri kaydedilir; host `AllowedSourceEnvironments` ile kısıtlayabilir.
- Değişiklik bağlamı yalnız `AllowChangeContext = true` olan ortamlarda çalışır (varsayılan `false`; prod host açmaz).
- Export yalnız **mühürlü** paket/geçişten yapılır; içerik mühürdeki parmak iziyle uyuşmazsa reddedilir.
- Import iki adım: **plan** (ne olacak) → **uygula** (tek transaction). İçe alınan versiyonlar **pasif** gelir (karar #24); hedef ortamda aynı numaralı `Imported` paket/geçiş oluşur.
- Geçişte aynı `namespace/code` için farklı versiyon getiren paketler **çakışır**; çözülmeden geçiş mühürlenemez, geçiş bağlamıyla o şema çözümlenemez. Çözüm "birini seç" ya da entegrasyonda yerel **birleştirme paketi**.
- Prod'da geçiş **toplu** aktifleştirilir: tek etki kontrolü, tek transaction.

## Alanlar

### ChangePackage
```
ChangePackage(Id, ChangeNumber, Title, Description?, Status: Open|Sealed, Origin: Local|Imported(sourceEnvironment, chain[]),
              TenantId?, CreatedBy, CreatedAt, SealedBy?, SealedAt?, ReleaseNumber?, Items[])
ChangeItem(Kind: Scheme|Calendar|Grant, Key, Version?, HashAtAdd, HashAtSeal?)
   Scheme   → Key = "finance.invoicing/InvoiceApproval", Version = "1.2.0"
   Calendar → Key = "default"              (versiyonsuz; katalogdaki hâli)
   Grant    → Key = grantId                (varsayılan dışarıda; özneler ortama özgü)
```
- `ChangeNumber` ortam içinde benzersiz (`(tenant, changeNumber)`). Biçim serbest (`CHG-1041`), `[A-Za-z0-9._-]+`.
- Öğe eklenirken içerik hash'i `HashAtAdd`; mühürde `HashAtSeal`. Bir versiyon birden fazla pakette öğe olabilir (aynı kaydı paylaşırlar; birinin üzerine yazması diğerini export'ta bayatlatır, `WhoHoldsAsync` ile görünür).
- `AddWithDependencies`: eklenen şemanın call activity hedefleri, o an **paket bağlamında** çözülen versiyonlarıyla öğe olarak eklenir; listede görünür, çıkarılabilir.

### Release
```
Release(Id, ReleaseNumber, Title, PlannedAt?, Status: Open|Sealed, Origin, TenantId?, CreatedBy, CreatedAt, SealedBy?, SealedAt?,
        Packages[]: changeNumber, Resolutions[]: (SchemeRef, WinnerVersion, DecidedBy, DecidedAt, Note))
```
- Bir paket aynı anda tek `Open` geçişte; eklenebilmesi için bu ortamda var ve `Sealed` olmalı.
- **Etkin küme** = paket öğelerinin birleşimi; çakışan `ref`'lerde `Resolutions` kazananı söyler. Kazanan, geçişteki bir paketin öğesi olmalı.
- `PlannedAt` takvim tarihi; `ListReleasesAsync(from, to)` "takvimdeki geçişler".

### Değişiklik bağlamı
```
ChangeContext(Kind: Change|Release, Number)        // CreateInstanceParams.Context
ProcessInstanceRecord.ContextKind?, ContextNumber?  // kalıcı, child'lara miras
```

### Paket (zip) formatı
```
manifest.json      formatVersion, kind: Package|Release, number, revision, sourceEnvironment, originChain[],
                   createdAt, createdBy, engineVersion,
                   packages[] (Release'de), conflicts[] + resolutions[] (Release'de),
                   items[]: { kind, key, version, hash, isActiveAtSource, tenantId }
schemes/<namespace>/<code>/<version>.json
calendars/<name>.json
grants.json        (isteğe bağlı)
```
Şema JSON'ları katalog formatı; `schemeId`, `supersededBy`, `isActive` **pakete girmez** (`isActiveAtSource` manifest'te bilgi olarak). Geçiş zip'i yalnız **etkin** öğeleri taşır; kaybeden versiyonlar manifest'te `conflicts` altında adıyla kalır, içerik olarak gitmez.

## Çözümleme: bağlam kuralı
`SchemeResolver.ResolveAsync(ref, pattern, tenant, context?)`:
1. `context == null` → varsayılan: aktif, süpersede edilmemiş adaylar içinde desene uyan en yüksek ([Versioning](versioning.md)).
2. `context = Change(n)` → paket `n`'in öğeleri içinde `ref` için desene uyan versiyonlar varsa **yalnız onlar** aday (aktiflik aranmaz, süpersede edilmemiş kayıt). Yoksa adım 1.
3. `context = Release(r)` → etkin küme içinde `ref` için: çakışma var ve çözüm yok → `ReleaseConflictException(ref, versions)`; çözüm var → kazanan desene uyuyorsa o, uymuyorsa `SchemeResolutionException`; çakışma yok → paket kuralı gibi. Hiç yoksa adım 1.
4. Paket/geçiş `Open` veya `Sealed` olabilir; `Imported` olanlar `Sealed` geldiği için hedef ortamda hemen bağlam olur.
5. Cache `(kind, number) → öğe kümesi`; paket/geçiş değişince `Invalidate`.

Bağlam yalnız **çözümleme anlarında** etkilidir: `CreateInstance`, child yaratma (parent'ın bağlamı miras), göç (instance'ın bağlamı). Instance açıldıktan sonra `schemeId` sabittir. `AllowChangeContext=false` iken bağlamlı `CreateInstance` → `ChangeContextNotAllowedException`.

**Kaydetme bağlamı:** `SaveOptions.Context`. Validator'ın `schemeLookup` kancası bağlamla çözer (yoksa pasif child'a referans SCH092'de düşerdi). `Context = Change(n)` verilince kaydedilen versiyon pakete öğe olarak eklenir/güncellenir (`Open` değilse `ChangePackageSealedException`). Pasif versiyonun üzerine yazma etki kontrolüne girmez; düzenle-kaydet-çalıştır döngüsü hızlıdır.

## Yaşam döngüleri
```
Paket:  Open ──seal──▶ Sealed ──export──▶ Sealed (exports: rev1, rev2…)
          ▲              │
          └───reopen─────┘  yalnız hiç export edilmemiş ve bir geçişte değilse
Geçiş:  Open ──seal──▶ Sealed ──export──▶ …   seal için: tüm paketler Sealed, çakışmalar çözülmüş
          ▲              │
          └───reopen─────┘  yalnız hiç export edilmemişse
```
- Silme: yalnız `Open` ve oluşturan (ya da ilgili namespace'lerde `Manage`). `Sealed` silinmez.
- Export: `Sealed` şart; her öğe kataloğdan yeniden okunur, hash `HashAtSeal` ile karşılaştırılır; fark → `ChangePackageStaleException(items)`. Her export yeni **revizyon** kaydı (`ExportRecord`), zip saklanır (`IPackageBlobStore`; varsayılan DB, `MaxPackageBytes = 16 MB`).
- Import: `PlanImportAsync(zip, options, principal) : ImportPlan` → her öğe için `Create | Skip (aynı hash) | Overwrite (aynı versiyon farklı hash) | Denied (yetki)`; şemalar çağrı grafına göre sıralanır (önce child); etki raporu (aktif versiyon üzerine yazılacaksa). `ImportAsync(plan | zip, ImportOptions { Overwrite=false, Force=false, ApplyActivation=false }, principal)`: `Overwrite` içeren plan `Overwrite=false` ile → `ImportConflictException(plan)`; tek transaction; her şema `SchemeCatalog.SaveAsync(def, p, SaveOptions { Overwrite, Force, Context = Change(number) })`; `ApplyActivation=true` → `isActiveAtSource` olanlar `SetActiveAsync` (Activate izni, etki kontrolü). Hedefte aynı numaralı **Local** paket varsa `ChangeNumberConflictException`; aynı numaralı `Imported` varsa yeni import kaydı eklenir, öğeler güncellenir. Geçiş import'u önce paketleri (Imported, Sealed) sonra geçişi (Imported, Sealed, Resolutions kopyalı) oluşturur.
- Toplu aktifleştirme `ActivateReleaseAsync(releaseNumber, force, principal) : ImpactReport`: etkin kümedeki tüm şema versiyonları tek işlemde aktif; `ImpactChecker.CheckBatch(changes[])` "sonra" kümesini hepsini içerecek şekilde kurar; `HasErrors && !force` → `SchemeImpactException`; tek transaction; event `ReleaseActivated`.

## Yetki
| İşlem | İzin |
|---|---|
| Paket/geçiş oluşturma, kendi paketini düzenleme | herhangi bir namespace'te en az bir grant (kimliği olan herkes) |
| Öğe ekleme | öğenin namespace'inde `Read` |
| Mühürleme, export | tüm öğelerin namespace'lerinde `Read` |
| Import plan | hedef namespace'lerde `Read` (plan) |
| Import uygula | yeni `code` → `Create`, var olan → `Update`; `ApplyActivation` → `Activate` |
| Çakışma çözümü | kazanan versiyonun namespace'inde `Update` |
| `ActivateReleaseAsync` | etkin kümedeki tüm namespace'lerde `Activate` |
Yetki kontrolleri `NamespaceAuthorizer` (N-03) ile; ret `NamespaceAccessDeniedException` + `SchemeAccessDenied`.

## Servis yüzeyi
```csharp
public sealed class ChangePackageService                      // Runtime/Transfer
{
    // paket
    Task<ChangePackage> CreatePackageAsync(string changeNumber, string title, string? description, WorkflowPrincipal p, CancellationToken ct);
    Task<ChangePackage> AddItemAsync(string changeNumber, ChangeItemKey key, bool withDependencies, WorkflowPrincipal p, CancellationToken ct);
    Task<ChangePackage> RemoveItemAsync(string changeNumber, ChangeItemKey key, WorkflowPrincipal p, CancellationToken ct);
    Task<ChangePackage> SealPackageAsync(string changeNumber, WorkflowPrincipal p, CancellationToken ct);
    Task<ChangePackage> ReopenPackageAsync(string changeNumber, WorkflowPrincipal p, CancellationToken ct);
    Task DeletePackageAsync(string changeNumber, WorkflowPrincipal p, CancellationToken ct);
    Task<ChangePackage?> GetPackageAsync(string changeNumber, WorkflowPrincipal p, CancellationToken ct);           // öğeler + export/import geçmişi
    Task<PagedResult<ChangePackageHeader>> ListPackagesAsync(PackageQuery q, WorkflowPrincipal p, CancellationToken ct); // changeNumber?, status?, origin?, createdBy?, from?, to?, releaseNumber?
    Task<IReadOnlyList<string>> WhoHoldsAsync(SchemeRef r, SchemeVersion v, WorkflowPrincipal p, CancellationToken ct); // bu versiyon hangi paketlerde
    // geçiş
    Task<Release> CreateReleaseAsync(string releaseNumber, string title, DateTimeOffset? plannedAt, WorkflowPrincipal p, CancellationToken ct);
    Task<Release> AttachPackageAsync(string releaseNumber, string changeNumber, WorkflowPrincipal p, CancellationToken ct);
    Task<Release> DetachPackageAsync(string releaseNumber, string changeNumber, WorkflowPrincipal p, CancellationToken ct);
    Task<IReadOnlyList<ReleaseConflict>> GetConflictsAsync(string releaseNumber, WorkflowPrincipal p, CancellationToken ct);
    Task<Release> ResolveConflictAsync(string releaseNumber, SchemeRef r, SchemeVersion winner, string? note, WorkflowPrincipal p, CancellationToken ct);
    Task<Release> SealReleaseAsync(string releaseNumber, WorkflowPrincipal p, CancellationToken ct);
    Task<Release> ReopenReleaseAsync(string releaseNumber, WorkflowPrincipal p, CancellationToken ct);
    Task<Release?> GetReleaseAsync(string releaseNumber, WorkflowPrincipal p, CancellationToken ct);
    Task<PagedResult<ReleaseHeader>> ListReleasesAsync(ReleaseQuery q, WorkflowPrincipal p, CancellationToken ct);  // from/to (PlannedAt), status, origin
    Task<ImpactReport> ActivateReleaseAsync(string releaseNumber, bool force, WorkflowPrincipal p, CancellationToken ct);
    // taşıma
    Task<(ExportRecord Record, Stream Zip)> ExportAsync(TransferRef target, WorkflowPrincipal p, CancellationToken ct);  // target = Package(n) | Release(r)
    Task<Stream> DownloadExportAsync(TransferRef target, int revision, WorkflowPrincipal p, CancellationToken ct);
    Task<ImportPlan> PlanImportAsync(Stream zip, ImportOptions o, WorkflowPrincipal p, CancellationToken ct);
    Task<ImportResult> ImportAsync(Stream zip, ImportOptions o, WorkflowPrincipal p, CancellationToken ct);
}
```
`WorkflowQueries`'e `ListByContextAsync(ChangeContext, status?, page)` (O-05; "CHG-1041'in test koşuları").

## Gözlemlenebilirlik
Event zarfına `contextKind`, `contextNumber`; `ActivityStay`/`StageStay`'e aynı iki alan; `StayQuery`'ye `Context` süzgeci. Katalog event'leri (`processId = Guid.Empty`): `ChangePackageCreated`, `ChangePackageSealed`, `ChangePackageExported`, `ChangePackageImported`, `ReleaseSealed`, `ReleaseConflictResolved`, `ReleaseExported`, `ReleaseImported`, `ReleaseActivated`. Metrikler: `workflow.transfer.export_total`, `workflow.transfer.import_total` (etiket: kind, result), `workflow.transfer.stale_total`, `workflow.context.resolutions_total` (etiket: kind).

## Örnek senaryo — baştan sona hikâye
Bu bölüm teknik olmayan okuyucu için yazıldı; kabul testleri (E-03) bu hikâyenin adımlarını birebir izler.

Kavramlar: **Akış (şema)** bir işin adım adım tarifi, örneğin Fatura Onayı. **Bileşen** başka akışların içinden çağrılan küçük akış, örneğin Kredi Kontrolü. **Versiyon** akışın numaralı hâli (1.0.0, 1.1.0…); eskiler silinmez, her versiyon **aktif** (herkes kullanır) ya da **pasif**tir (var ama görünmez); yeni kaydedilen pasif doğar. **Ortam**: test, entegrasyon, prod; ayrı kurulumlar, biri diğerini görmez. **Değişiklik paketi**: değişiklik numarasını taşıyan kutu. **Geçiş**: aynı takvimde prod'a gidecek paketlerin kutusu.

1. **İstek gelir.** Finans: "50.000 TL üstü faturalara ikinci müdür onayı." Numara **CHG-1041**. Prod'da ve test'te Fatura Onayı 1.1.3 aktif.
2. **Ayşe paketi açar.** Test ortamında "Yeni değişiklik paketi", numara CHG-1041, başlık "50 bin üstü ikinci onay". Paket **Açık**, içi boş. Bu paketle açılan bir fatura şimdilik 1.1.3 ile çalışır; hiçbir şey değişmemiştir.
3. **Ayşe akışı değiştirir.** Fatura Onayı 1.1.3'ü açar, "Farklı kaydet"; sistem 1.1.4 önerir, Ayşe özellik eklediği için **1.2.0** yazar, "Hangi pakete?" sorusuna CHG-1041. Sistem 1.2.0'ı **pasif** kaydeder ve pakete öğe olarak ekler. Ayşe "İkinci Müdür Onayı" adımını ekler, aynı 1.2.0'ın üzerine defalarca yazar; pasif olduğu için kimseyi etkilemez.
4. **Ayşe test eder.** Test uygulamasında "Yeni fatura" ekranında **değişiklik numarası** alanı vardır (prod'da yoktur). CHG-1041 ile 80.000 TL fatura açar. Motor: "Bu süreç CHG-1041 bağlamında; pakette Fatura Onayı var mı? Var: 1.2.0." Pasif olmasına rağmen 1.2.0 kullanılır; fatura İkinci Müdür Onayı'na düşer. Aynı anda Mehmet numara vermeden fatura açar: 1.1.3 ile çalışır, Ayşe'den habersiz. Faturanın çağırdığı Kredi Kontrolü pakette yoktur; varsayılan (aktif en yüksek) kullanılır. **Pakete girmeyen her şey dokunulmamış hâliyle çalışır.**
5. **Aynı akışta ikinci değişiklik.** **CHG-1057** "Reddedilen faturaya tedarikçiye e-posta." Can, 1.1.3'ten **1.1.4** kaydeder, CHG-1057'ye bağlar. Test'te üç versiyon yan yana: 1.1.3 aktif (herkes), 1.1.4 pasif (CHG-1057), 1.2.0 pasif (CHG-1041). Ayşe ve Can çarpışmadan çalışır.
6. **Bileşen de değişirse.** Ayşe Kredi Kontrolü'ne "risk puanı" çıktısı eklemek için Kredi Kontrolü **1.2.0** kaydeder, CHG-1041'e bağlar; Fatura Onayı 1.2.0'daki çağrıyı "Kredi Kontrolü 1.2.*" yapar. Kaydederken sistem "1.2.* diye versiyon var mı?" diye bakar; normalde yalnız aktiflere bakıp bulamazdı, ama kayıt CHG-1041 bağlamında olduğu için paketi de sayar ve kabul eder. Paket iki öğe taşır.
7. **Paket mühürlenir.** Testler bitince "Mühürle": öğe listesi donar, her öğenin parmak izi alınır. Mühürlü paket hâlâ bağlam olarak çalıştırılabilir (son kontrol). Henüz dışa verilmemişse "Mührü aç" mümkündür; dışa verilmişse yeni paket açılır.
8. **Dışa aktarma.** "Dışa aktar" (ekrandan ya da API'den). Sistem her öğeyi yeniden okur, parmak izlerini mühürle karşılaştırır; biri 1.2.0'ın üzerine yazmış olsaydı "paket bayat" der ve durur. Uyuşuyorsa zip üretir: manifest (paket, revizyon, kaynak ortam, kim, ne zaman, öğeler, parmak izleri) + iki akış dosyası. Zip indirilir **ve** ortamın geçmişine kaydedilir; tekrar export revizyon 2 olur. Geçmişte "CHG-1041" arandığında paket, öğeleri ve tüm export'lar görünür.
9. **Entegrasyona alma.** Sürüm ekibi zip'i yükler. **Plan:** "Fatura Onayı 1.2.0 yeni eklenecek; Kredi Kontrolü 1.2.0 yeni eklenecek." (Aynı içerik varsa "atlanacak", aynı numara farklı içerikse "üzerine yazılacak, onay gerekir", yetki yoksa onu söyler.) **Uygula:** önce bileşen sonra akış kataloğa yazılır, hepsi **pasif**; entegrasyonda "test'ten geldi" etiketli, mühürlü bir CHG-1041 paketi oluşur. Testçi CHG-1041 numarasıyla fatura açar, yeni versiyonlar çalışır; numarasız herkes eskisini kullanır. Can'ın CHG-1057'si de aynı yoldan gelir; o da kendi numarasıyla test edilir.
10. **Geçiş kurulur.** Bu ayki prod geçişi **R-2026-12**, tarihi 20 Aralık. Sürüm ekibi geçişi açar, CHG-1041 ve CHG-1057'yi ekler. Sistem hemen uyarır: **çakışma** — ikisi de Fatura Onayı getiriyor, biri 1.2.0 diğeri 1.1.4. Geçiş çözülmeden mühürlenemez; geçiş numarasıyla fatura açılmaya kalkılırsa Fatura Onayı için "çözümlenmemiş çakışma" hatası verir, sistem sessizce birini seçmez.
11. **Çakışma çözülür.** İki yol: (a) "1.2.0 kazansın" denir, Can'ın e-posta adımı bu geçişe girmez, karar notla kaydedilir; (b) entegrasyonda yerel bir **birleştirme paketi** CHG-1070 açılır, Fatura Onayı 1.2.0'dan türetilen **1.2.1**'e e-posta adımı eklenir, CHG-1070 mühürlenir, geçişe eklenir, kazanan 1.2.1 seçilir. Dışarıdan gelen paketler mühürlü olduğundan düzeltme her zaman yeni yerel pakette yapılır; kimin ne zaman neyi birleştirdiği görünür. Ekip (b)'yi seçer.
12. **Geçiş bağlamıyla test.** Testçi şimdi R-2026-12 numarasıyla fatura açar: Fatura Onayı 1.2.1, Kredi Kontrolü 1.2.0, pakete girmeyen her şey varsayılan. Bu, "hepsi birlikte çalışıyor mu" sorusunun cevabıdır. Geçiş mühürlenir.
13. **Prod'a taşıma.** Geçiş tek zip olarak dışa aktarılır; içinde yalnız **etkin** öğeler vardır (1.2.1 ve Kredi Kontrolü 1.2.0; kaybeden 1.1.4 ve 1.2.0 gitmez, manifest'te adları ve karar kalır). Manifest'te zincir görünür: test → entegrasyon → prod. Prod'da plan → uygula; hepsi pasif gelir; prod'da da R-2026-12 geçişi ve üç paketi "entegrasyondan geldi" etiketiyle oluşur. Prod'da numarayla süreç açmak kapalıdır.
14. **Toplu aktifleştirme.** Geçiş gününde yetkili "Geçişi aktif yap" der. Sistem tek seferde **etki kontrolü** yapar: "Bu versiyonlar hep birlikte aktif olursa, onları bileşen olarak çağıran aktif akışlar kırılır mı?" Örneğin Yıl Sonu Kapanış akışı Fatura Onayı'ndan artık olmayan bir çıktı okuyorsa, durur ve listeyi gösterir; yetkili vazgeçer ya da bilerek "yine de yap" der, bu da kayda geçer. Tek tek aktif yapmanın ara durumu (akış aktif, bileşeni pasif) burada oluşmaz; zaten tek tek yapılsa da sistem "bağımlılığı pasif" diye durdururdu. Fatura Onayı 1.1.3'ün Kredi Kontrolü'nü "1.1.*" diye çağırması etkilenmez, çünkü 1.2.0 o desene uymaz; eski ve yeni yan yana yaşar. 1.1.3 ile sürmekte olan faturalar kendi versiyonlarında biter.
15. **İz.** Üç ortamda da "CHG-1041" ya da "R-2026-12" arandığında aynı paketler, öğeler, nereden ne zaman geldiği, çakışmanın nasıl çözüldüğü ve nerede aktif yapıldığı görünür.

Kısaca: **paket seçimi belirler, bağlam seçimi görünür kılar, geçiş paketleri birleştirir ve çakışmayı açığa çıkarır, mühür neyi test ettiğini sabitler, zip onu taşır, pasif-doğma kimseye sürpriz yaptırmaz, toplu etki kontrolü aktif yapmadan önce kimin kırılacağını söyler.**

## MVP durumu
Tam kapsamda (E-01, E-02, E-03). v2: grant taşıma varsayılanı, takvim versiyonlama, ortam sırası zorlama, `TerminateByContextAsync` toplu temizlik, paket içinde tenant yeniden eşleme.

## İlişkili
[Versioning](versioning.md) · [Namespace](namespace.md) · [Scheme](scheme.md) · [Subprocess](subprocess.md) · [Workflow Runtime](workflow-runtime.md) · [Process Instance](process-instance.md) · [Persistence](persistence.md) · [Observability](observability.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md). E-01 P-00 ile aynı dalgada (Dalga 3; `ContextKind/ContextNumber` `ProcessInstanceRecord`'a girer). E-02 Dalga 3 (K-09 sonrası, bağımsız). E-03 Dalga 7 (V-02, N-03, O-05 sonrası). Kritik yolda değil.

### [ ] E-01 · `ChangePackage` / `Release` modeli ve store'lar
- **Girdi:** V-01 (`SchemeRef`, `SchemeVersion`), N-01, P-00.
- **Çıktı:** Abstractions'ta `ChangePackage`, `ChangeItem`, `ChangeItemKind`, `ChangeItemKey`, `PackageStatus`, `PackageOrigin`, `Release`, `ReleaseResolution`, `ChangeContext`, `ContextKind`, `ExportRecord`, `ImportRecord`, `IChangePackageStore`, `IReleaseStore`, `IPackageBlobStore`; P-10/P-11 implementasyonları; tablolar.
- **Adımlar:**
  1. Tipler "Alanlar" bölümü birebir; `ChangeItemKey(Kind, Key, Version?)` `readonly record struct`, `Parse("scheme:finance.invoicing/InvoiceApproval@1.2.0")`, `ToString()`.
  2. `IChangePackageStore { CreateAsync; UpdateAsync(pkg, expectedVersion) : bool; GetAsync(changeNumber, tenantId?); ListAsync(PackageQuery) : PagedResult; DeleteAsync(id); FindHoldersAsync(SchemeRef, SchemeVersion, tenantId?) : IReadOnlyList<string>; AddExportAsync(ExportRecord); AddImportAsync(ImportRecord); ListExportsAsync(packageId); ListImportsAsync(packageId); }`
  3. `IReleaseStore { CreateAsync; UpdateAsync(rel, expectedVersion) : bool; GetAsync(releaseNumber, tenantId?); ListAsync(ReleaseQuery) : PagedResult; FindOpenReleaseOfPackageAsync(changeNumber) : string?; AddExportAsync; AddImportAsync; }`
  4. `IPackageBlobStore { PutAsync(key, Stream) ; GetAsync(key) : Stream; DeleteAsync(key); }` — varsayılan implementasyon `workflow_package_blob` tablosu (`bytea`), host blob depoyla değiştirebilir (keyed DI yok, tek kayıt).
  5. `ProcessInstanceRecord.ContextKind: ContextKind?`, `ContextNumber: string?` (R-02 sahibine PR veya burada). `IProcessStore.ListByContextAsync(ChangeContext, status?, page)`.
  6. Tablolar (P-11): `workflow_change_package(id uuid pk, change_number text, title text, description text null, status smallint, origin smallint, source_environment text null, origin_chain jsonb, release_number text null, tenant_id text null, created_by text, created_at timestamptz, sealed_by text null, sealed_at timestamptz null, version int)`; unique `(change_number, coalesce(tenant_id,''))`; index `(status)`, `(created_at)`. `workflow_change_item(package_id uuid, kind smallint, key text, version text null, hash_at_add text, hash_at_seal text null, pk(package_id, kind, key, coalesce(version,'')))`; index `(kind, key, version)`. `workflow_release(id uuid pk, release_number text, title text, planned_at timestamptz null, status smallint, origin smallint, source_environment text null, origin_chain jsonb, resolutions jsonb, tenant_id text null, created_by, created_at, sealed_by null, sealed_at null, version int)`; unique `(release_number, coalesce(tenant_id,''))`; index `(planned_at)`. `workflow_release_package(release_id uuid, change_number text, pk)`. `workflow_transfer_export(id uuid pk, target_kind smallint, target_number text, revision int, manifest jsonb, blob_key text, size_bytes bigint, created_by, created_at)`; unique `(target_kind, target_number, revision)`. `workflow_transfer_import(id uuid pk, target_kind smallint, target_number text, source_environment text, source_revision int, plan jsonb, result jsonb, imported_by, imported_at)`. `workflow_package_blob(key text pk, data bytea, created_at)`. `workflow_process_instance`'a `context_kind smallint null, context_number text null`; index `(context_number) where context_number is not null`. Stay tablolarına `context_kind`, `context_number`.
- **Kabul testi:** sözleşme (InMemory + Postgres): aynı `change_number` ikinci kayıt → unique; `UpdateAsync` yanlış `expectedVersion` → `false`; `FindHoldersAsync` iki pakette aynı versiyon → ikisi; `FindOpenReleaseOfPackageAsync` yalnız `Open` geçişi döner; blob put/get round-trip 1 MB; `ListByContextAsync` yalnız o bağlamın instance'ları.

### [ ] E-02 · Paket formatı: manifest, zip yazıcı/okuyucu
- **Girdi:** K-09 (parser), V-01.
- **Çıktı:** `Core/Transfer/PackageManifest.cs`, `PackageWriter.cs`, `PackageReader.cs`, `PackageFormatException`. (`System.IO.Compression` BCL; yeni NuGet yok.)
- **Adımlar:**
  1. `PackageManifest` "Paket formatı" bölümü birebir; `formatVersion = 1`; `ManifestItem(Kind, Key, Version?, Hash, IsActiveAtSource, TenantId?)`.
  2. `PackageWriter.Write(manifest, IReadOnlyList<(ManifestItem, string json)>) : Stream` — deterministik sıra (manifest, sonra öğeler `kind/key/version` sırasıyla), `CompressionLevel.Optimal`, UTF-8, LF.
  3. `PackageReader.Read(Stream) : (PackageManifest, IReadOnlyList<(ManifestItem, string json)>)` — `formatVersion` desteklenmiyor / manifest yok / öğe dosyası eksik / fazla dosya / hash uyuşmuyor → `PackageFormatException(code, path)`; zip bombası koruması: açılmış toplam `MaxPackageBytes` üstü → ret. Şema JSON'ları `SchemeJsonParser.Parse` ile doğrulanır (`schemeId`/`isActive`/`supersededBy` içeriyorsa **ret**).
- **Kabul testi:** write → read round-trip (manifest ve içerikler eşit); eksik manifest, bozuk hash, fazla dosya, desteklenmeyen `formatVersion`, `schemeId` içeren şema → `PackageFormatException` (her biri ayrı kod); deterministik: aynı girdi iki kez → byte-eşit zip.

### [ ] E-03 · `ChangePackageService`: yaşam döngüsü, bağlam, export/import, toplu aktifleştirme
- **Girdi:** E-01, E-02, V-02 (`SchemeResolver`, `ImpactChecker`, `SchemeCatalog`), N-03, SP-02 (`CallActivities`, `MappingValidator`), O-02, O-05.
- **Çıktı:** `Runtime/Transfer/ChangePackageService.cs`, `ReleaseConflictDetector.cs`, `ContextResolver.cs` (`SchemeResolver`'a bağlam katmanı), `ImportPlanner.cs`, `TransferExceptions.cs` (`ChangePackageSealedException`, `ChangePackageStaleException`, `ChangeNumberConflictException`, `ReleaseConflictException`, `ImportConflictException`, `ChangeContextNotAllowedException`), event'ler ve metrikler ("Gözlemlenebilirlik" bölümü), `WorkflowEngineOptions.EnvironmentName`, `AllowChangeContext`, `AllowedSourceEnvironments`, `Transfer.MaxPackageBytes`; `CreateInstanceParams.Context`; `SaveOptions.Context`; `WorkflowQueries.ListByContextAsync`; `samples/InvoiceApproval` host'una `POST /change-packages/{n}/export`, `POST /imports/plan`, `POST /imports` örnek uçları.
- **Adımlar:**
  1. Servis yüzeyi "Servis yüzeyi" bölümü birebir; yetki tablosu birebir; her mutasyon `UpdateAsync(expectedVersion)` ile optimistic.
  2. `ContextResolver`: "Çözümleme: bağlam kuralı" 1–5 birebir; `SchemeResolver.ResolveAsync` imzasına `ChangeContext? context` eklenir (V-02 sahibine not; V-02'de parametre vardır, `null` dışı E-03'te işlenir). R-18 `CreateInstance`, SP-03 child yaratma, R-17 göç bağlamı geçirir; `AllowChangeContext=false` ve `context != null` → `ChangeContextNotAllowedException`.
  3. `SaveOptions.Context`: K-10 `schemeLookup` kancası `ContextResolver` ile kurulur; `Change(n)` → kayıt sonrası `AddItemAsync` (hash güncellenir); paket `Sealed` → kayıt **yapılmadan** `ChangePackageSealedException`.
  4. `AddItemAsync(withDependencies: true)`: şemanın `CallActivities` hedefleri `ContextResolver(Change(n))` ile çözülür, her biri öğe; döngü SCH091 ile zaten yok.
  5. `SealPackageAsync`: `Open` değilse hata; her öğe için güncel hash → `HashAtSeal`; `ReopenPackageAsync`: export kaydı varsa veya bir geçişe bağlıysa `InvalidOperationException`.
  6. `ReleaseConflictDetector.Detect(release, packages) : IReadOnlyList<ReleaseConflict(SchemeRef, (changeNumber, version)[])>`; `AttachPackageAsync` paket `Sealed` ve başka `Open` geçişte değilse; `DetachPackageAsync` o pakete dayanan `Resolutions`'ı siler; `ResolveConflictAsync` kazanan geçişteki bir paketin öğesi olmalı; `SealReleaseAsync` çakışma kalmışsa `ReleaseConflictException`.
  7. `ExportAsync`: `Sealed` şart; öğeleri oku, hash ≠ `HashAtSeal` → `ChangePackageStaleException(items)`; geçişte etkin küme (kazananlar + çakışmasızlar); `PackageWriter`; `IPackageBlobStore.Put`; `ExportRecord(revision = son+1)`; event.
  8. `PlanImportAsync`: `PackageReader`; `AllowedSourceEnvironments` kontrolü; aynı numaralı `Local` paket → `ChangeNumberConflictException`; öğeler çağrı grafına göre topolojik sıra (child önce); her öğe için eylem (`Create | Skip | Overwrite | Denied`) + yetki + `ImpactChecker.Overwrite` (aktif üzerine yazılacaksa); `ImportPlan(Items, HasConflicts, HasDenied, Impact)`.
  9. `ImportAsync`: plan yeniden hesaplanır (zip tek gerçek kaynak); `HasDenied` → `NamespaceAccessDeniedException`; `Overwrite` gereken öğe ve `o.Overwrite=false` → `ImportConflictException(plan)`; tek uow: paket/geçiş (`Imported`, `Sealed`, `originChain += sourceEnvironment`) oluştur/güncelle, her şema `SchemeCatalog.SaveAsync(def, p, SaveOptions { Overwrite, Force, Context = Change(number) })` (sıra topolojik), takvimler `ICalendarStore.SaveAsync`, grant'lar varsa `INamespaceGrantStore.AddAsync`; `ApplyActivation` → `SetActiveAsync` her biri; `ImportRecord`; event; commit.
  10. `ActivateReleaseAsync`: etkin kümedeki şema versiyonları → `ImpactChecker.CheckBatch(Activate(v)[])` ("sonra" kümesi hepsini içerir; V-02'ye `CheckBatch` eklenir, V-02 sahibine not) → `HasErrors && !force` → `SchemeImpactException`; tek uow `SetActiveAsync` hepsi; `ReleaseActivated`.
  11. Tek versiyon `SetActiveAsync(active: true)` için V-02'ye ek kural (V-02 sahibine not): şemanın `CallActivities` hedefleri varsayılan bağlamda çözülemiyorsa `Error "dependency inactive: <ref> <pattern>"`.
  12. Gözlemlenebilirlik: O-01/O-06 stay yazımında `ContextKind/Number` kopyalanır; O-02 zarfı; O-05 `StayQuery.Context`; metrikler.
- **Kabul testi (Scenarios, InMemory, iki "ortam" = iki ayrı runtime + store):** "Örnek senaryo" 1–15 birebir, adım başına test: `E03_EmptyPackageRunsDefault` (2), `E03_SaveIntoPackageAddsInactiveItem` (3), `E03_ContextPicksPackageVersion_OthersDefault` (4), `E03_TwoPackagesSameSchemeIsolated` (5), `E03_SaveInContextValidatesAgainstPackage` (6), `E03_SealFreezesHash_ReopenRules` (7), `E03_ExportRejectsStale_RevisionIncrements` (8), `E03_ImportPlanThenApply_InactiveAndImportedPackage` (9), `E03_ReleaseDetectsConflict_ContextThrows` (10), `E03_ResolveViaMergePackage` (11), `E03_ReleaseContextResolvesWinner` (12), `E03_ReleaseExportCarriesEffectiveOnly_OriginChain` (13), `E03_ActivateReleaseBatchImpact_DependencyRule` (14), `E03_FindByNumberInAllEnvironments` (15); ek: `E03_ContextNotAllowedInProd`, `E03_ChildInheritsContext`, `E03_ImportLocalNumberConflict`, `E03_ImportOverwriteRequiresFlag`, `E03_AttachRequiresSealedPackage`, `E03_DetachDropsResolutions`.
