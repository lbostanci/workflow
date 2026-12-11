# Transition (Geçiş)

## Tanım
İki activity arasındaki yönlü bağlantı. Trigger'ı tetiklenir, restriction'ları ve condition'ları geçerse ateşlenir; instance hedef activity'ye taşınır ve hedefin action'ları çalışır.

## Referans ne yapıyor
- `From`, `To`, `Classifier` (NotSpecified / Direct / Reverse — yalnız sınıflandırma).
- `Trigger`: Command / Auto / Timer.
- `Conditions[]` + `ConditionsConcatenationType` (And/Or).
- `Restrictions[]` (Allow / Restrict actor) + `AllowConcatenationType`, `RestrictConcatenationType`.
- Subprocess: `IsFork`, `SubprocessInOutDefinition` (Auto/Start/Finalize), `MergeViaSetState`, `DisableParentStateControl`.
- **Condition'ı olmayan transition asla ateşlenmez** — sessizce.

## Biz ne yapıyoruz
- Aynı model. Condition'suz transition validator hatası (karar #12).
- Dördüncü trigger tipi **`Subprocess`** (`event: Completed | Failed`): yalnız Call Activity'den çıkan transition'larda; child bitince ateşler, restriction değerlendirilmez. Bkz. [Subprocess](subprocess.md). Model MVP'de, davranış v1.1.
- Fork alanları modelde var, davranış v2.

## Alanlar
```json
{
  "name": "Review_Approve",
  "from": "Review",
  "to": "Approved",
  "classifier": "Direct",
  "trigger": { "type": "Command", "command": "Approve" },
  "conditions": [
    { "type": "Expression", "engine": "ncalc", "expression": "Amount <= 10000" }
  ],
  "conditionsConcatenation": "And",
  "restrictions": [
    { "type": "Allow", "actor": "Manager" }
  ],
  "allowConcatenation": "And",
  "restrictConcatenation": "And",
  "annotations": {},
  "isFork": false
}
```

Timer trigger örneği:
```json
"trigger": { "type": "Timer", "timer": "ReviewDeadline" }
```
Subprocess trigger örneği (yalnız `subprocess` bloğu olan activity'den):
```json
"trigger": { "type": "Subprocess", "event": "Completed" }
```

## Seçim algoritması (aynı trigger'a birden fazla transition)
1. `Always` condition'lı varsa o.
2. Yoksa şema sırasında `Action` / `Expression` condition'ları değerlendir; ilk geçen.
3. Hiçbiri geçmezse `Otherwise`.
4. O da yoksa geçiş yok.

Restriction değerlendirmesi (yalnız Command trigger):
- Allow: `And` → tüm allow kuralları eşleşmeli; `Or` → biri yeter.
- Restrict: `And` → tüm restrict kuralları eşleşirse engelle; `Or` → biri eşleşirse engelle.
- Restrict allow'dan önce uygulanır.

## MVP durumu
Tam kapsamda (fork alanları hariç).

## İlişkili
[Activity](activity.md) · [Command](command.md) · [Condition](condition.md) · [Actor / Rule](actor-rule.md) · [Timer](timer.md) · [Subprocess](subprocess.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md). K-02 bağımsız; K-11 K-04 sonrası.

### [ ] K-02 · TransitionDefinition modeli
- **Girdi:** yok (K-01 ile paralel).
- **Çıktı:** `Core/Model/TransitionDefinition.cs`, `TriggerDefinition.cs`, `ConditionDefinition.cs`, `RestrictionDefinition.cs`
- **Adımlar:**
  1. `sealed record TransitionDefinition(Name, From, To, Classifier = NotSpecified, Trigger, Conditions: ImmutableArray<ConditionDefinition>, ConditionsConcatenation = And, Restrictions: ImmutableArray<RestrictionDefinition>, AllowConcatenation = And, RestrictConcatenation = And, Annotations?, IsFork = false, SubprocessInOut = Auto, MergeViaSetState = false, DisableParentStateControl = false)`.
  2. `TriggerDefinition(Type: TriggerType, Command?, Timer?, SubprocessEvent: SubprocessEvent? = null)`; `TriggerType { Command, Auto, Timer, Subprocess }`; `SubprocessEvent { Completed, Failed }` (SP-02 kullanır; enum burada tanımlanır).
  3. `ConditionDefinition(Type: ConditionType, Action: NamedReference?, Engine?, Expression?, ResultOnPreExecution?)`; `ConditionType { Always, Action, Expression, Otherwise }`.
  4. `RestrictionDefinition(Type: RestrictionType, Actor)`; `RestrictionType { Allow, Restrict }`.
  5. Enum'lar: `TransitionClassifier { NotSpecified, Direct, Reverse }`, `ConcatenationType { And, Or }`, `SubprocessInOut { Auto, Start, Finalize }`.
- **Kabul testi:** JSON round-trip (K-09 ile birlikte); eksik `trigger` → parse hatası.

### [ ] K-11 · TransitionSelector (seçim algoritması)
- **Girdi:** K-04, `IWorkflowCondition` + `IExpressionEvaluator` arayüzleri (K-12), `RestrictionEvaluator` (K-13).
- **Çıktı:** `Core/Execution/TransitionSelector.cs`
- **Adımlar:**
  1. `SelectAsync(SchemeDefinition, currentActivity, TriggerMatch trigger, EvaluationContext ctx, string? identityId, ct) : TransitionDefinition?`
  2. Aday küme: `GetOutgoing(current)` içinden trigger tipi ve adı eşleşenler (`Subprocess` için `event` eşleşir), şema sırası korunur.
  3. Trigger Command ise `RestrictionEvaluator.IsAllowedAsync` geçmeyenleri ele (`Subprocess`, `Timer`, `Auto` için restriction yok).
  4. Kalanlarda: `Always` olan varsa ilk; yoksa `Action/Expression` condition'lı olanları sırayla değerlendir (`ConditionsConcatenation` ile birleştir), ilk geçen; hiçbiri yoksa `Otherwise`; o da yoksa `null`.
  5. Condition değerlendirmesi kısa devre yapar (`And` ilk false'ta, `Or` ilk true'da durur).
- **Kabul testi:** 6 senaryo — yalnız Always; Always + Expression (Always kazanır); iki Expression ilk false ikinci true; hiçbiri geçmez + Otherwise; hiçbiri geçmez, Otherwise yok → null; restriction eler → null.

### [ ] K-13 · RestrictionEvaluator
- **Girdi:** K-02, `IRuleProvider` arayüzü (K-12), `ActorDefinition` (K-07).
- **Çıktı:** `Core/Execution/RestrictionEvaluator.cs`
- **Adımlar:**
  1. `IsAllowedAsync(transition, scheme, identityId, RuleContext ctx, ct) : bool`.
  2. Restriction yoksa → true.
  3. Restrict'ler önce: `And` → hepsi eşleşirse engelle; `Or` → biri eşleşirse engelle.
  4. Allow'lar: yoksa true; `And` → hepsi; `Or` → biri.
  5. Actor → `scheme.FindActor` → `IRuleProvider` ad ile çözülür (`IRuleProviderResolver`), `CheckAsync`.
- **Kabul testi:** her concatenation kombinasyonu için tablo testi (xUnit `Theory`).
