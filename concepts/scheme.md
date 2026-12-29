# Scheme (Şema)

## Tanım
Bir sürecin tamamının bildirimsel tanımı: activity'ler, transition'lar, command'lar, parametreler, actor'lar, timer'lar, takvim ve SLA referansları. Bir şemadan sınırsız sayıda [Process Instance](process-instance.md) üretilir.

## Referans ne yapıyor
- XML `<Process>` kökü.
- `SchemeCode` mantıksal ad; her kaydediş ayrı `SchemeId` (GUID) + `IsObsolete` bayrağı. Artan versiyon numarası yok.
- Çalışan instance'lar başladıkları şema kaydına bağlı kalır; `SetSchemeIsObsolete` + `UpdateSchemeIfObsolete` ile göç.
- Scheme inlining (başka şemayı fragment olarak gömmek) build adımında yapılır.

## Biz ne yapıyoruz
- JSON kök nesnesi.
- `namespace` eklenir — şemanın kimliğinin parçası (`namespace/code`) ve tasarım zamanı yetkisinin birimi; `visibility` bileşenin başka namespace'lerden çağrılabilirliğini belirler. Bkz. [Namespace](namespace.md). Kayıt/güncelleme/aktifleştirme `SchemeCatalog` üzerinden yetki kontrolüyle yapılır.
- `version` SemVer (`"1.1.3"`), yazar verir; `isObsolete` yerine `isActive`. Aynı `namespace/code` altında birden fazla versiyon aktif olabilir; referanslar (`subprocess.version`, `CreateInstance`) wildcard desenle (`1.1.*`) en yüksek aktif versiyona çözülür. Aktif/pasif değişimi ve üzerine yazma **etki kontrolünden** geçer. Bkz. [Versioning](versioning.md).
- Değişiklikler **değişiklik paketi** altında toplanır; test ortamında paketteki pasif versiyonlar yalnız o paketin numarasıyla açılan süreçlerde çalışır; donmuş paketler geçiş takvimine dahil edilir, geçiş zip olarak entegrasyona ve prod'a taşınır. Entegrasyon ve prod'da şema kaydı yoktur, içerik yalnız import'la gelir. Bkz. [Change Package](change-package.md). İki versiyon arasındaki fark `SchemeDiff` ile öğe düzeyinde okunur (E-04).
- `definitionHash`: içerik değişmeden aynı versiyonla tekrar kaydedilirse işlem no-op (yeni kayıt üretilmez).
- Designer koordinatları `designer` bloğunda; motor bu bloğu okumaz.
- `stages[]` sözlüğü: activity'lerin üstünde gruplama katmanı — bkz. [Stage](stage.md).
- Başka şemayı bileşen olarak kullanma **inlining ile değil**, Call Activity ile (karar #20): şema, `subprocess.scheme` ile başka bir `code`'a referans verir; bkz. [Subprocess](subprocess.md).
- Validator kaydetme anında çalışır (bkz. aşağıdaki kurallar).

## Alanlar
```json
{
  "namespace": "finance.invoicing",
  "code": "InvoiceApproval",
  "visibility": "private",
  "schemeId": "guid",
  "version": "1.2.0",
  "isActive": true,
  "basedOn": "1.1.3",
  "definitionHash": "sha256",
  "tenantId": null,
  "defaultCalendar": "default",
  "stages": [],
  "activities": [],
  "transitions": [],
  "commands": [],
  "parameters": [],
  "actors": [],
  "timers": [],
  "localization": {},
  "designer": {}
}
```

## Validator kuralları (kayıt anında hata)
- Tam bir `isInitial` activity.
- Activity adları benzersiz, transition adları benzersiz.
- Her transition en az bir condition içerir (karar #12).
- Transition `from`/`to` mevcut activity'lere işaret eder.
- Command trigger'ı mevcut bir command'a işaret eder.
- `isForSetState` aynı `state` değeri için en fazla bir activity'de.
- Expression'lar seçili `engine`'in `Validate` çağrısından geçer; engine izin listesinde olmalı.
- SLA / timer'da referans verilen takvim mevcut.
- Activity `stage` mevcut bir stage'e işaret eder; stage adları ve `order` benzersiz (K-18).
- `namespace` sözdizimi geçerli (boşsa uyarı); Call Activity hedefi çağırana görünür (`visibility`) (N-01).
- `version` SemVer sözdizimi geçerli; Call Activity `version` deseni geçerli, `*` için uyarı (V-01).
- Call Activity: çağrılan şemanın desene uyan en az bir **aktif** versiyonu var, çağrı grafı döngüsüz, `inputs`/`outputs` parametre adları iki tarafta da tanımlı, `Subprocess` trigger yalnız call activity'den çıkar (SP-02).

## MVP durumu
Tam kapsamda. Inlining (şablon gömme) yapılmayacak; yerine Call Activity (modeli MVP, davranışı v1.1).

## İlişkili
[Namespace](namespace.md) · [Versioning](versioning.md) · [Change Package](change-package.md) · [Activity](activity.md) · [Transition](transition.md) · [Process Instance](process-instance.md) · [Persistence](persistence.md) · [Tenant](tenant.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md). Bu görevler **K-01 ile K-03'ten sonra** yapılır (Activity/Transition modelleri hazır olmalı).

### [ ] K-04 · SchemeDefinition modeli
- **Girdi:** `ActivityDefinition`, `TransitionDefinition`, `CommandDefinition`, `ParameterDefinition`, `ActorDefinition`, `TimerDefinition` record'ları (K-01…K-03, K-05…K-08).
- **Çıktı:** `Core/Model/SchemeDefinition.cs`
- **Adımlar:**
  1. `sealed record SchemeDefinition` — alanlar: `Namespace` (N-01, varsayılan `""`), `Code`, `Visibility` (N-01, varsayılan `Private`), `SchemeId`, `Version: SchemeVersion` (V-01), `IsActive` (V-01, varsayılan `false`), `SupersededBy: Guid?` (V-01), `BasedOn: SchemeVersion?` (E-04), `DefinitionHash`, `TenantId?`, `DefaultCalendar`, `Stages` (K-18), `Activities`, `Transitions`, `Commands`, `Parameters`, `Actors`, `Timers`, `Localization`, `Designer (JsonElement?)`.
  2. Yardımcılar: `InitialActivity`, `FindActivity(name)` (yoksa `ActivityNotFoundException`), `FindTransition(name)`, `GetOutgoing(activityName)`, `FindCommand(name)`, `FindActor(name)`, `FindTimer(name)`, `FindStage(name)` / `StageOf(activityName)` (K-18), `CallActivities` (SP-02; `Subprocess != null` olanlar), `Ref : SchemeRef` ve `IsVisibleFrom(ns)` (N-01).
  3. Koleksiyonlar `ImmutableArray<T>`; isimle erişim için `FrozenDictionary` lazy.
- **Kabul testi:** `FindActivity` yok → exception; `GetOutgoing` sıra şema sırasıyla aynı.

### [ ] K-09 · JSON parser
- **Girdi:** K-04.
- **Çıktı:** `Core/Parsing/SchemeJsonParser.cs`, `SchemeJsonOptions`; `schemas/scheme.schema.json` (bağlayıcı JSON Schema sözleşmesi, karar #35) parser ile senkron tutulur.
- **Adımlar:**
  1. `System.Text.Json` ayarları: camelCase, string enum (okurken büyük/küçük harfe duyarsız; yazarken `scheme.schema.json`'daki kanonik biçim: parametre `type`, `visibility`, `mode`, `backoff` küçük harf, diğer enum'lar PascalCase), `Disallow` bilinmeyen alan, `WorkDuration` için `JsonConverter`.
  2. `Parse(string json) : SchemeDefinition`; `Serialize(SchemeDefinition)` round-trip.
  3. `DefinitionHash`: `designer` ve `schemeId/version/isActive/supersededBy/basedOn` dışındaki içeriğin kanonik JSON'ının SHA-256'sı (`namespace` ve `visibility` dahil). `SchemeVersion` ve `VersionPattern` converter'ları V-01'den.
  4. Model değişince `schemas/scheme.schema.json` aynı PR'da güncellenir; `scripts/validate-scheme.py` (CI, W0-02) örnek şemayı doğrular. .NET içinde JSON Schema doğrulaması yok (bağımlılık kararı README §5).
- **Kabul testi:** `samples/InvoiceApproval/scheme.json` parse → serialize → parse eşit; bilinmeyen alan → `JsonException`; hash designer değişiminde değişmez; `K09_SerializedSampleMatchesJsonSchema` — serialize çıktısı `scheme.schema.json`'a uyar (test `scripts/validate-scheme.py`'yi çalıştırır; python yoksa `Skip`).

### [ ] K-10 · SchemeValidator
- **Girdi:** K-04, K-09, `IExpressionEvaluator` arayüzü (K-12).
- **Çıktı:** `Core/Parsing/SchemeValidator.cs`, `SchemeValidationException` (hata listesi taşır).
- **Adımlar — kurallar, her biri ayrı `ValidationError(code, path, message)`:**
  - `SCH001` tam bir `isInitial`
  - `SCH002` activity adları benzersiz; `SCH003` transition adları benzersiz
  - `SCH004` transition `from`/`to` mevcut
  - `SCH005` transition en az bir condition
  - `SCH006` command trigger mevcut command'a işaret eder; `SCH007` timer trigger mevcut timer'a
  - `SCH008` restriction `actor` mevcut; `SCH009` actor `rule.name` boş değil
  - `SCH010` `isForSetState` aynı `state` için ≤ 1
  - `SCH011` `Otherwise` condition aynı trigger grubunda ≤ 1; `SCH012` `Always` + başka condition birlikte uyarı
  - `SCH013` expression `engine` izin listesinde; `SCH014` evaluator `Validate` geçer
  - `SCH015` `sla.calendar`, `timer.calendar`, `defaultCalendar` → `ICalendarStore`'da var (bu kontrol runtime tarafında `ISchemeStore.Save` öncesi çağrılır; validator'a `Func<string,bool> calendarExists` verilir)
  - `SCH016` command `inputParameters` adları `parameters` içinde tanımlı
  - `SCH017` `exceptionsHandlers.target` mevcut activity (SetActivity) / mevcut state (SetState)
  - `SCH018`–`SCH020` stage kuralları — tanımı [stage.md K-18](stage.md#görevler); K-10 bu kuralları içerir
  - `SCH021` `namespace` sözdizimi (boş → uyarı); `SCH097` Call Activity hedefi görünür değil — tanımı [namespace.md N-01](namespace.md#görevler)
  - `SCH022` `version` SemVer sözdizimi; `SCH098` call activity `version` deseni `*` (uyarı) — tanımı [versioning.md V-01](versioning.md#görevler)
  - `SCH090` fork (SP-01); `SCH091`–`SCH096` Call Activity kuralları — tanımı [subprocess.md SP-02](subprocess.md#görevler); K-10'a `Func<SchemeRef, VersionPattern, SchemeDefinition?> schemeLookup` kancası bu kurallar için eklenir (çağıran `SchemeCatalog` kancayı `SaveOptions.Context` ile kurar, E-03)
- **Kabul testi:** her kural için bir pozitif bir negatif şema (`tests/Core.Tests/Validation/*.json`).

### [ ] P-01 · ISchemeStore (bkz. [persistence.md](persistence.md#görevler))
