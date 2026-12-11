# Tenant (Kiracı)

## Tanım
Aynı veritabanında birden fazla müşteri/organizasyonun verisinin yan yana durması. Her kayıt bir `tenantId` taşır; sorgular bu alana göre filtrelenir, böylece A'nın süreçleri B'ye görünmez.

## Referans ne yapıyor
NEO sürümünde: logical (TenantId sütunu), physical (tenant başına DB/şema), hybrid. `TenantId` `CreateInstanceParams` ile verilir, salt okunur.

## Biz ne yapıyoruz (karar #8)
- `tenantId` (nullable) **ilk günden** tüm tablolarda: scheme, instance, indexed parameter, history, stay, timer, outbox, calendar.
- MVP'de **yalnız taşınır**; filtreleme/izolasyon davranışı yok. Amaç: ileride migration yazmamak.
- v2: `ITenantContext` ile sorgu filtresi, tenant başına şema kataloğu, tenant başına expression izin listesi ve takvim.
- Tenant ile [Namespace](namespace.md) farklı eksenler: tenant **veri izolasyonu** (müşteri), namespace **sahiplik ve tasarım yetkisi** (servis/departman). Grant'larda `tenantId` taşınır; `null` tüm tenant'lar demektir.
- Physical tenancy (tenant başına DB) hedef değil; gerekirse uygulama ayrı runtime kurar.

## Alanlar
```csharp
new CreateInstanceParams("InvoiceApproval", processId) { TenantId = "acme" }
```

## MVP durumu
Sütun var, davranış yok.

## İlişkili
[Scheme](scheme.md) · [Namespace](namespace.md) · [Process Instance](process-instance.md) · [Persistence](persistence.md) · [Expression](expression.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md).

### [ ] T-01 · TenantId alanının her yere taşınması (MVP)
- **Girdi:** P-00, R-02, O-01, O-02.
- **Çıktı:** değişiklik — ayrı dosya yok.
- **Adımlar:** `CreateInstanceParams.TenantId` → `ProcessInstanceRecord.TenantId`; geçişte açılan her kayıt (stay, history, timer, outbox item, event) instance'ın `TenantId`'sini kopyalar; `SchemeDefinition.TenantId` kaydedilir; metrik etiketlerinde `tenant` (`null` → `"-"`). Hiçbir sorgu filtrelemez.
- **Kabul testi:** `TenantId="acme"` ile oluşturulan instance'ın tüm ilişkili satırlarında `tenant_id='acme'`.

### [ ] T-02 · ITenantContext ve sorgu filtresi <span>(v2)</span>
- Kapsam notu: `ITenantContext.Current`; store'lar `tenant_id = @t OR @t IS NULL` filtresi; şema kataloğu tenant başına; `AllowedExpressionEngines` tenant başına; takvim tenant başına. MVP'de yapılmaz.
