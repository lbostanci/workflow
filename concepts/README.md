# Kavramlar — Dizin

Her kavram kendi dosyasında. Her dosya aynı şablonu izler:
**Tanım → Referans ne yapıyor → Biz ne yapıyoruz → Alanlar → MVP durumu → İlişkili kavramlar → Görevler**

Görevler bölümü, o kavramı başka bir yere bakmadan geliştirebilecek detaydadır: Girdi / Çıktı / Adımlar / Kabul testi.
Durum işaretleri `[ ]` başlanmadı · `[~]` devam · `[x]` tamam · `[!]` bloke — kural: [../PROJECT-STRUCTURE.md §Görev durumu takibi](../PROJECT-STRUCTURE.md#görev-durumu-takibi-zorunlu). Bu sayfa `scripts/task-status.sh` ile yeniden üretilir.
Ortak kurallar [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md)'de; yapım sırası ve paralellik [../README.md §8](../README.md#8-yapım-planı--sıra-ve-paralellik)'de.

## Şema katmanı (tasarım zamanı)
| Kavram | Dosya | Tek cümle | Görevler (durum) |
|---|---|---|---|
| Scheme | [scheme.md](scheme.md) | Sürecin JSON tanımı; versiyonlanır | [ ] K-04, [ ] K-09, [ ] K-10 |
| Namespace | [namespace.md](namespace.md) | `namespace/code` kimliği; wildcard grant'larla tasarım zamanı yetkisi | [ ] N-01, [ ] N-02, [ ] N-03 |
| Versioning | [versioning.md](versioning.md) | SemVer, çoklu aktif versiyon, `1.1.*` desenle çözümleme, etki kontrolü, save-as | [ ] V-01, [ ] V-02 |
| Change Package | [change-package.md](change-package.md) | Değişiklik paketi (Freeze), değişiklik bağlamı, geçiş takvimi, birleştirme paketi, ortam rolleri, zip export/import, SchemeDiff | [ ] E-01, [ ] E-02, [ ] E-03, [ ] E-04 ([ ] E-05 v1.1) |
| Stage | [stage.md](stage.md) | Activity'lerin üstünde gruplama; raporlama ve stage SLA | [ ] K-18, [ ] O-06 |
| Activity | [activity.md](activity.md) | Sürecin beklediği kararlı adım | [ ] K-01, [ ] R-06, [ ] R-07 |
| Transition | [transition.md](transition.md) | İki activity arasındaki yönlü geçiş | [ ] K-02, [ ] K-11, [ ] K-13 |
| Command | [command.md](command.md) | Dışarıdan tetiklenen adlandırılmış eylem | [ ] K-05, [ ] R-08, [ ] R-09 |
| Parameter | [parameter.md](parameter.md) | Instance'a bağlı veri | [ ] K-06 |
| Condition | [condition.md](condition.md) | Geçişin ateşlenip ateşlenmeyeceği | [ ] K-12, [ ] K-14 |
| Actor / Rule | [actor-rule.md](actor-rule.md) | Geçişi kimin ateşleyebileceği | [ ] K-07, [ ] R-10 |
| Action | [action.md](action.md) | Activity'ye girişte çalışan kod (inline / outbox) | [ ] R-11, [ ] R-12 |
| Builtin Actions | [builtin-actions.md](builtin-actions.md) | Yerleşik `SetParameter`, `HttpCall`, `PublishEvent`, `Log`; şablon + ifade; `SCH031/032` | [ ] A-01, [ ] A-02, [ ] A-03 ([ ] A-04 v1.1) |
| Timer | [timer.md](timer.md) | Zamanla tetiklenen geçiş | [ ] K-00, [ ] K-08, [ ] K-15, [ ] R-04 |
| Work Calendar | [work-calendar.md](work-calendar.md) | İş günü/saat tanımı | [ ] K-16, [ ] R-13 |
| SLA | [sla.md](sla.md) | Adımda beklenen süre ve eşikleri | [ ] O-04 |
| Expression | [expression.md](expression.md) | Pluggable ifade değerlendirme | [ ] X-01, [ ] X-02, [ ] R-14 |
| Subprocess | [subprocess.md](subprocess.md) | Call Activity (ayrı şemayı bileşen olarak çağırma) + fork | [ ] SP-01, [ ] SP-02 ([ ] SP-03 v1.1, [ ] SP-04 v2) |
| Annotation / Localization | [annotation-localization.md](annotation-localization.md) | Metadata ve çeviri | [ ] K-17 ([ ] R-19 v2) |

## Çalışma zamanı katmanı
| Kavram | Dosya | Tek cümle | Görevler (durum) |
|---|---|---|---|
| Process Instance | [process-instance.md](process-instance.md) | Bir şemanın çalışan tek kopyası | [ ] R-02, [ ] R-15, [ ] R-16 |
| Workflow Runtime | [workflow-runtime.md](workflow-runtime.md) | Motor; API ve geçiş algoritması | [ ] R-01, **[ ] R-03**, [ ] R-05, [ ] R-17, [ ] R-18 |
| Persistence | [persistence.md](persistence.md) | Store arayüzleri, tablolar, sağlayıcı-bağımsız EF katmanı (Postgres + SQL Server) | [ ] P-00, [ ] P-10, [ ] P-11, [ ] P-12 |
| Observability | [observability.md](observability.md) | ActivityStay, StageStay, event'ler, metrikler | [ ] O-01, [ ] O-02, [ ] O-03, [ ] O-05 (O-06 → stage.md) |
| Tenant | [tenant.md](tenant.md) | Çok kiracılılık alanı | [ ] T-01 ([ ] T-02 v2) |

Scenarios görevleri (S-01…S-05) yalnız [../README.md §8](../README.md#8-yapım-planı--sıra-ve-paralellik)'de tanımlıdır.
