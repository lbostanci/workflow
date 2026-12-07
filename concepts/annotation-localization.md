# Annotation & Localization

## Annotation
**Tanım:** Activity ve transition'a eklenen serbest key-value metadata. Motor okumaz; designer, raporlama ve uygulama kodu kullanır.

Referans: `Annotations` listesi, `ProcessInstance.ProcessScheme.GetActivityAnnotation(name, key)` ile erişim.

Biz: Aynen. JSON nesnesi (`"annotations": { "owner": "finance", "formId": "inv-review" }`). Değer herhangi bir JSON olabilir (referansta string).

MVP: Tam kapsamda.

## Localization
**Tanım:** Activity `state`, command adı ve parametre etiketlerinin kullanıcıya gösterilecek çevirileri.

Referans: Şemada `<Localization>` bloğu; `GetLocalizedCommandName(name, culture)` gibi API'ler.

Biz: Şemada `localization` bloğu modelde var; `localizedName` alanları command/activity üzerinde tutulur. Çözümleme API'si (`GetLocalizedName(kind, name, culture)`) v2.

```json
"localization": {
  "states":   { "Under Review": { "tr": "İncelemede", "en": "Under Review" } },
  "commands": { "Approve":      { "tr": "Onayla" } }
}
```

MVP: Model var, API v2.

## İlişkili
[Activity](activity.md) · [Transition](transition.md) · [Command](command.md) · [Scheme](scheme.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md).

### [ ] K-17 · Annotation ve Localization modeli (MVP)
- **Girdi:** K-01, K-02, K-04, K-05.
- **Çıktı:** `Core/Model/LocalizationDefinition.cs`; `Annotations: JsonElement?` alanları zaten K-01/K-02'de.
- **Adımlar:** `LocalizationDefinition(States: IReadOnlyDictionary<string, IReadOnlyDictionary<string,string>>, Commands: …, Parameters: …)`; `SchemeDefinition.Localization`. Yardımcı: `scheme.GetAnnotation(activityName, key) : JsonElement?`, `scheme.GetTransitionAnnotation(name, key)`.
- **Kabul testi:** JSON round-trip; `GetAnnotation` bulunamayan → null.

### [ ] R-19 · Localization API <span>(v2)</span>
- Kapsam notu: `GetLocalizedStateAsync(processId, culture)`, `GetLocalizedCommandName(scheme, name, culture)`; fallback zinciri `culture → parent culture → raw name`.
