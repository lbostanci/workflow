# GAP-ANALYSIS.md — Tasarımda görülen eksikler (çalışma listesi)

> 2026-12-28 tarihli tasarım okumasından çıkan eksikler. Her madde bir karar ya da görev adayıdır; **karar verilmeden kod yazılmaz**. "Son karar noktası" o maddenin ucuz kaldığı son görevdir: o görev claim edilmeden önce satır `Karar` ya da `Reddedildi` olmalı. Bu dosya README §5'in yerine geçmez; karar verilen madde §5'e ve ilgili kavram dosyasına taşınır, burada satır `Taşındı` olur.
>
> Durumlar: `Açık` · `Tartışılıyor` · `Karar` (ne yapılacağı belli, kavram dosyasına yazılacak) · `Taşındı` (kavram dosyası + §5 + görev) · `Reddedildi` (gerekçe sütunda).

## A. MVP'de boşluk — yoksa MVP fiilen kullanılamaz ya da riskli

| # | Eksik | Neden önemli | Önerilen çözüm | Etkilenen görev | Son karar noktası | ~AG | Durum |
|---|---|---|---|---|---|---|---|
| A1 | Süreci sonlandırma / silme API'si yok (`TerminateProcessAsync`, `DeleteProcessAsync`) | İptal edilen süreç kapatılamaz; KVKK/GDPR silme talebi karşılanamaz | `WorkflowRuntime`'a iki metot; terminate = `Terminated` + stay/timer kapanışı + child'lara `onParentExit`; delete = yalnız `Finalized/Terminated`, history ve stay dahil hard delete, `ProcessDeleted` event | R-16, P-00 (`IProcessStore.DeleteAsync`), O-01 | **P-00** (store imzası) | 2 | Açık |
| A2 | Başarısız outbox kayıtları için operatör işlemi yok | Dış servis kesintisi sonrası yüzlerce kayıt elle DB'den düzeltilir | `IOutboxStore.ListFailedAsync`, `RetryAsync(id)`, `SkipAsync(id, note)`; O-05 sorgusu; host ucu `/api/outbox/failed` | R-12, O-05, P-00 | **P-00** | 2 | Açık |
| A3 | "Benim bekleyen işlerim" sorgusu yok (aktörler kural olduğu için atama tablosu yok) | İnsan onaylı akışların ilk ekranı; bugün yalnız süreç başına `GetAvailableCommands` var | Adıma girişte aktör kurallarını çözüp `workflow_assignment(process_id, activity, subject_type, subject)` yazmak; `ListAssignedAsync(subject)`; devretme/eskalasyon v2. Alternatif: host kendi tablosunu `ActivityEntered` event'inden türetir (motor dışı) | K-13, R-03, P-00, O-05 | **P-00** (tablo) — ya da "motor dışı" kararıyla kapanır | 5 | Açık |
| A4 | Şema için JSON Schema dosyası yok | MVP'de tasarımcı ekran yok; elle yazılan şemada editör otomatik tamamlama ve anlık hata vermez | `schemas/scheme.schema.json` (draft 2020-12), K-09 ile aynı kaynaktan üretilir ya da elle tutulur ve K-10 testinde doğrulanır; `$schema` alanı şemada izinli | K-09, K-10 | **K-09** | 1.5 | Taşındı — `schemas/scheme.schema.json` ve `scripts/validate-scheme.py` yazıldı (2026-12-29, karar #35); K-09 kabul testine ve W0-02 CI adımına eklendi |
| A5 | Komut idempotency'si yok | İstemci tekrarında ikinci geçiş ya da yanıltıcı hata | `WorkflowCommand.RequestId?`; `workflow_transition_history.request_id` unique (process başına); tekrarda ilk sonucu döndür | R-09, P-00, K-05 | **P-00** | 2 | Açık |
| A6 | Health check / hazırlık sinyali yok | Orkestratör ölü node'u fark etmez | `WorkflowHealthCheck` (`IHealthCheck`): DB erişimi, son heartbeat yaşı, worker döngüleri canlı; `AddWorkflowEngine` içinde `TryAdd`; `Microsoft.Extensions.Diagnostics.HealthChecks` bağımlılığı (§5) | R-01 | **R-01** | 1 | Açık |

## B. Tasarım riski — çok sunucu ve işletme

| # | Eksik | Neden önemli | Önerilen çözüm | Etkilenen görev | Son karar noktası | ~AG | Durum |
|---|---|---|---|---|---|---|---|
| B1 | Çok node'da önbellek geçersizleme (`SchemeResolver`, `ContextResolver`) | B node'u A'da aktifleştirilen versiyonu görmez | `workflow_catalog_version(counter)` tablosu; her katalog/paket mutasyonu `counter++`; node'lar heartbeat'te okur, değiştiyse cache düşer; ek olarak kısa TTL (30 s) | V-02, E-03, R-01, P-00 | **P-00** (tablo) | 2 | Açık |
| B2 | Otomatik migration yarışı (çok node aynı anda `MigrateAsync`) | Migration çakışır, startup düşer | Postgres `pg_advisory_lock`, SQL Server `sp_getapplock` ile tek node migrate eder, diğerleri bekler; `ISqlDialect.MigrationLock` | P-11, P-12 | **P-11** | 1 | Açık |
| B3 | Node'lar arası saat kayması; lease/timer uygulama saatiyle | Erken "süresi dolmuş" lease → aynı instance iki node'da | Kural: `Lease.Duration ≥ 10 × izin verilen kayma` (varsayılan 30 s lease, 3 s kayma); heartbeat'te DB saati ile fark ölçülür, eşik aşımında `Warning` log + metrik | R-01, R-05 | **R-01** | 0.5 | Açık |
| B4 | Karışık sürümlü node'lar (rolling upgrade) | Outbox payload / kayıt biçimi değişince eski node patlar | Kural: bir minor geri uyumlu; `workflow_runtime_node.engine_version`; outbox/timer payload'ında `schemaVersion`; eski node tanımadığı payload'ı claim etmez | R-01, R-12, P-00 | **P-00** | 1 | Açık |
| B5 | Takvimde saat dilimi ve yaz saati | "2 iş günü" DST geçişinde yanlış hesaplanır | `WorkCalendarDefinition.TimeZone` (IANA id), hesap yerel günde, sonuç UTC; test DST sınırında | K-16, K-15 | **K-16** | 1 | Açık |
| B6 | İfade motoru kum havuzu (tip/üye beyaz listesi yok) | Şema yazarı `System.IO` çağırabilir | R-14'e `AllowedTypes` (varsayılan: sayısal, string, DateTimeOffset, Math); DynamicExpresso `ReferenceTypes` kısıtlı, NCalc fonksiyon listesi | R-14, X-02 | **R-14** | 1 | Açık |

## C. Süreç ve ürün

| # | Eksik | Neden önemli | Önerilen çözüm | Son karar noktası | ~AG | Durum |
|---|---|---|---|---|---|---|
| C1 | Hedef performans sayıları yok | S-05 geçti/kaldı diyemez | README §3'e kabul eşikleri: komut p95 < 50 ms (InMemory) / < 150 ms (Postgres), timer ateşleme gecikmesi p95 < 2 s, node başına ≥ 200 geçiş/sn, 10k açık instance'ta overdue sorgusu < 500 ms | **S-05** (ölçüm başlamadan) | 0.5 | Açık |
| C2 | Host geliştiricisi için kılavuz yok | Motoru kullanacak ekip şema/action/host kurulumu öğrenemez | `docs/` : şema yazma, action yazma, host kurulumu, ortamlar ve paketler; örnek host'tan beslenir | **Dalga 9** (S-02 ile) | 3 | Açık |
| C3 | README §5'te dört karar bekliyor (`BannedApiAnalyzers`, prod acil düzeltme, SQL Server sürümü, Postgres birincil) | Dalga 0 ve P-11 bunlara dayanır | Karar ver, §5'te "onaylandı" | **W0-01** | 0 | Açık |
| C4 | Bu dosyadaki A ve B maddelerinin çoğu `P-00` imzasına dokunuyor | P-00 sonrası değişiklik pahalı | P-00 claim edilmeden A1, A2, A3, A5, B1, B4 kararı | **P-00** | — | Açık |

## Çalışma kuralı
- Bir madde tartışılırken satır `Tartışılıyor`; karar çıkınca `Karar` + çözüm sütunu güncellenir; kavram dosyası ve §5 yazılınca `Taşındı` + görev kimliği.
- `scripts/task-status.sh` (W0-03) bu dosyayı okur: "Son karar noktası" sütunundaki görev `[~]` yapılmak istendiğinde satır `Açık`/`Tartışılıyor` ise uyarı basar (`--check` ile hata). Bu kural W0-03'e eklenecek.
- Yeni eksik bulunduğunda buraya satır eklenir; README §5'e doğrudan yazılmaz (§5 karar verilmiş/uygulanmış maddeler içindir).
