# InvoiceApproval — ortak örnek şema

Kabul testlerinin çoğu bu şemayı kullanır (K-09, K-10, R-09, R-03, S-02 …). Değiştirmek bir görevin parçası değilse değiştirme; değişiklik gerekirse `README.md §5`'e yaz.

## Akış
Stage'ler: **Preparation** = Draft · **Approval** = Review, DirectorReview, Escalated (stage SLA 5 wdays, 80%) · **Closed** = Approved, Rejected.
```
Draft ──Submit[Owner]──► Review ──Approve[Manager, Amount≤10000]──► Approved (final)
                           │  ──Approve[Manager, Otherwise]──► DirectorReview ──Approve[Director]──► Approved
                           │  ──Reject[Manager]──► Rejected (final)      └──Reject[Director]──► Rejected
                           │  ──Revise[Manager] (Reverse)──► Draft       └──Timer DirectorDeadline──► Escalated
                           └──Timer ReviewDeadline (5 wdays)──► Escalated ──Auto[Priority='High']──► Review
```

## Şemanın kapsadığı özellikler (ne test ediyor)
| Özellik | Nerede |
|---|---|
| Always / Expression / Otherwise condition | Review'den çıkan Approve transition'ları |
| Allow restriction, 3 farklı rule | Owner (parametre=identity), Manager, Director (rol) |
| Direct / Reverse classifier | Submit (Direct), Revise (Reverse) → `PreviousActivityForReverse` |
| Command input parametresi, required | Reject → Comment zorunlu, persistent |
| Interval timer, takvim-duyarlı | ReviewDeadline `5 wdays` |
| Expression timer | DirectorDeadline, Priority'ye göre 24/72 saat |
| Auto transition + condition | Escalated → Review yalnız High priority |
| Auto geçmezse Idled | Escalated'da Normal priority bekler |
| Outbox action | NotifyReviewer, PostToErp |
| Inline action | MarkEscalated |
| Exception handler Retry | Review |
| SLA yüzde eşikleri | Review 50%/80%, DirectorReview 80% |
| Stage gruplaması, stage içi geçiş | Review → DirectorReview aynı stage (Approval); Draft → Review stage değişimi |
| Stage SLA | Approval 5 wdays, 80% (Review → DirectorReview geçişi sıfırlamaz) |
| Stage tekrar ziyareti (`VisitNo`) | Review → Revise → Draft → Submit → Review: Preparation ve Approval 2. ziyaret |
| Aynı state birden çok activity | "Under Review" → Review ve DirectorReview |
| isForSetState | Draft, Review, Escalated |
| isAutoSchemeUpdate | Draft, Review |
| Final activity'de action | Approved → PostToErp |
| Indexed parameter | Amount, OwnerId |
| Localization, Annotation, Designer bloğu | parse/ignore testi |
| Namespace, visibility | `finance.invoicing/InvoiceApproval`, `private`; `SchemeRef` round-trip |
| Versiyon, aktiflik | `"1.0.0"`, `isActive: true`; `SchemeVersion` round-trip; V-02 testleri bu şemayı `1.0.0` aktif, `1.0.1` pasif (save-as) ve `1.1.0` aktif kopyalarıyla çoğaltır; `CreateInstance("1.*")` → `1.1.0` |
| Yerleşik action'lar | A-02 `A02_InvoiceApprovalCreditCheckZeroCode`: `CreditCheck` activity'sine `HttpCall` (`client: credit`, `scores/{VendorId}`, `response.map` → `CreditScore`, `CreditOk`), sahte `HttpMessageHandler`; A-01 `SetParameter` ile `Total = Amount * 1.18`; A-03 `PublishEvent` `Custom.CreditChecked` |
| Değişiklik paketi / bağlam | E-03 testleri `concepts/change-package.md` "Örnek senaryo"yu bu şema üzerinde oynar: `CHG-1041` → `1.2.0` (ikinci onay), `CHG-1057` → `1.1.4`, birleştirme paketi `CHG-1070` (kaynaklar 1041, 1057) → `1.2.1`, düzeltme `CHG-1041-fix` → `1.2.2`, geçiş `R-2026-12`; üç InMemory runtime "test" (`Development`), "int" (`Staging`), "prod" (`Production`) rollerini temsil eder; host örneğine `concepts/change-package.md` "Örnek host uçları" |

Namespace yetkisi (N-03) testleri bu şemayı şu grant'larla kullanır: `("finance.*", Department, "finance", Read|Create|Update|Activate|Manage)` ve `("procurement.*", Service, "procurement", Read|Create|Update)`. Kimlikler: `u-finance` (Departments=["finance"]), `u-proc` (Services=["procurement"]), `u-nobody`. `ISubjectResolver` test implementasyonu `FakeSubjectResolver.cs`.

Şema `schemas/scheme.schema.json`'a uyar; `python scripts/validate-scheme.py` ile doğrulanır (karar #35). Editörde otomatik tamamlama için dosyanın başına `"$schema": "../../schemas/scheme.schema.json"` eklenebilir.

Call Activity (bileşen alt süreç) bu şemada **yok**; MVP'de validator onu reddeder. v1.1'de SP-03 ayrı `samples/CreditCheck/scheme.json` ve bu şemanın `scheme.v2.json` varyantını ekler.

## Testlerde kullanılacak kimlikler
- `u-owner` — OwnerId parametresi bu olur; yalnız Submit yapabilir.
- `u-manager` — rol `manager`.
- `u-director` — rol `director`.
- `u-nobody` — rolü yok; her komut reddedilir.

`IIdentityRoleResolver` test implementasyonu (`tests/.../FakeRoleResolver.cs`) bu dört kimliği sabit döner.

## Eşlik eden action'lar (`samples/InvoiceApproval/Actions/`)
`NotifyReviewer`, `PostToErp`, `MarkEscalated` — test projelerinde çağrıları kaydeden sahte implementasyonlar; `samples` host'ta konsola yazan gerçek implementasyonlar.
