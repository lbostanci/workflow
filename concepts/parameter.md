# Parameter (Parametre)

## Tanım
Process instance'a bağlı adlandırılmış veri. Condition, rule, action ve expression'lar bu veriyi okur/yazar.

## Referans ne yapıyor
- `Name`, `Type` (.NET tip adı), `Purpose`:
  - `Temporary` — yalnız o geçiş boyunca, DB'ye yazılmaz.
  - `Persistence` — DB'ye yazılır.
  - `System` — motorun kendi değerleri (ProcessId, CurrentActivity, IdentityId...).
- Her parametre ayrı satır (`WorkflowProcessInstancePersistence` tablosu).

## Biz ne yapıyoruz
- Üçlü `purpose` aynen.
- `type`: basit JSON tip seti (`string | number | integer | boolean | datetime | object | array`) + opsiyonel `clrType`.
- Tüm persistent parametreler tek `jsonb` sütununda; `isIndexed: true` olanlar ayrıca `WorkflowIndexedParameter` tablosuna yazılır (sorgulanabilirlik için).
- Expression'lara `EvaluationContext` üzerinden aynı adlarla sunulur.

## Alanlar
```json
{
  "name": "Amount",
  "type": "number",
  "clrType": "System.Decimal",
  "purpose": "Persistence",
  "isIndexed": true,
  "defaultValue": 0
}
```

## System parametreleri (salt okunur)
`ProcessId`, `SchemeCode`, `SchemeVersion`, `CurrentActivity`, `CurrentState`, `PreviousActivity`, `PreviousState`, `IdentityId`, `ImpersonatedIdentityId`, `CurrentCommand`, `ExecutedTimer`, `TenantId`, `Now`, `CurrentActivityEnteredAt`.

## MVP durumu
Tam kapsamda; `isIndexed` tablosu MVP'de, sorgu API'si v3.

## İlişkili
[Command](command.md) · [Expression](expression.md) · [Persistence](persistence.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md).

### [ ] K-06 · ParameterDefinition modeli ve ParameterBag
- **Girdi:** yok.
- **Çıktı:** `Core/Model/ParameterDefinition.cs`, `Core/Model/ParameterPurpose.cs`, `Core/Execution/ParameterBag.cs`
- **Adımlar:**
  1. `ParameterDefinition(Name, Type: ParameterType, ClrType?, Purpose: ParameterPurpose, IsIndexed = false, DefaultValue: JsonElement?)`; `ParameterType { String, Number, Integer, Boolean, DateTime, Object, Array }`; `ParameterPurpose { Temporary, Persistence, System }`.
  2. `ParameterBag`: `Get<T>(name)`, `Set(name, value, purpose)`, `Remove`, `PersistentSnapshot() : JsonObject`, `Dirty` seti (hangi persistent parametreler değişti), `TemporaryNames`.
  3. Değerler `JsonElement` olarak saklanır; `Get<T>` `JsonSerializer.Deserialize`.
  4. System parametreleri `ParameterBag.System` ayrı salt-okunur sözlük; adlar `SystemParameterNames` sabitlerinde (ProcessId, SchemeCode, SchemeVersion, CurrentActivity, CurrentState, PreviousActivity, PreviousState, IdentityId, ImpersonatedIdentityId, CurrentCommand, ExecutedTimer, TenantId, Now, CurrentActivityEnteredAt).
- **Kabul testi:** Set(Temporary) snapshot'a girmez; Set(Persistence) Dirty'e girer; System'e Set → `InvalidOperationException`.

### [ ] P-04 · Indexed parameter yazımı (bkz. [persistence.md](persistence.md#görevler))
