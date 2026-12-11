# Stage (Aşama)

## Tanım
Activity'lerin üstünde, iş tarafının anlayacağı dilde bir gruplama katmanı: "Hazırlık", "Onay", "Kapanış". Bir activity en fazla bir stage'e aittir; instance'ın bulunduğu stage, bulunduğu activity'den türetilir. Stage, geçiş davranışını **değiştirmez**; raporlama, SLA ve gözlemlenebilirlik için vardır. Bir stage'in arkasında bütün bir alt süreç çalışıyorsa bu [Subprocess](subprocess.md) Call Activity ile sağlanır; stage o call activity'yi sarar.

## Referans ne yapıyor
Stage kavramı yok. Gruplama için yalnız `State` var; o da iş durumu, hiyerarşi değil. Sürecin "hangi aşamada ne kadar bekledi" raporu activity bazında elle toplanır.

## Biz ne yapıyoruz
- Şemada `stages[]` sözlüğü; activity'de `stage` alanı (isteğe bağlı; stage'siz activity "stage dışı" sayılır).
- Stage değişen her geçişte `StageExited` / `StageEntered` event'i ve bir `StageStay` satırı (ActivityStay'in stage düzeyindeki karşılığı).
- Stage üzerinde isteğe bağlı `sla` bloğu: activity SLA'sı ile aynı tip ve mekanizma, fark yalnız yaşam süresi — stage'e ilk girişte kurulur, stage **içindeki** activity geçişlerinde silinmez, stage'den çıkışta silinir.
- `ProcessInstance.CurrentStage` ve `CurrentStageEnteredAt` sütunları: "şu an Onay aşamasında N saattir bekleyenler" sorgusu history'siz çıkar.
- `State` ile ilişkisi: bağımsız. Aynı state farklı stage'lerde, aynı stage'de farklı state'ler olabilir.

## Alanlar
Şemada:
```json
"stages": [
  { "name": "Preparation", "order": 1, "displayName": "Hazırlık" },
  { "name": "Approval",    "order": 2, "displayName": "Onay",
    "sla": { "expected": "5 wdays", "warnAt": ["80%"], "breachAt": "100%", "calendar": "default" },
    "annotations": { "owner": "finance" } },
  { "name": "Closed",      "order": 3, "displayName": "Kapanış" }
]
```
Activity'de:
```json
{ "name": "Review", "state": "Under Review", "stage": "Approval", ... }
```

## Davranış notları
- Geçişte `stageOf(from) != stageOf(to)` ise: önce `StageExited` (süreler dahil), sonra `StageEntered`. Aynı stage içinde kalınan geçişlerde stage event'i yok.
- `SetState` / `SetActivity` ile konum değişiminde de aynı kural; `EnteredVia` alanı bunu taşır.
- `Finalized` / `Terminated` olan instance'ın açık `StageStay`'i kapatılır (`ExitedVia = Finalize|Terminate`).
- Stage'siz activity'ye geçiş = stage'den çıkış; stage'siz activity'den stage'li activity'ye geçiş = stage'e giriş. `CurrentStage` o sırada `null`.
- Stage SLA, activity SLA'sından bağımsız çalışır; ikisi birden tanımlıysa iki ayrı event dizisi üretir.
- Stage'in `order` alanı yalnız sıralama ve raporlama içindir; motor "geri gidilemez" gibi bir kural uygulamaz.

## MVP durumu
Tam kapsamda (karar #19).

## İlişkili
[Activity](activity.md) · [Scheme](scheme.md) · [SLA](sla.md) · [Observability](observability.md) · [Subprocess](subprocess.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md). K-18 bağımsız, Dalga 1; O-06 R-03 ile aynı dalgada (Dalga 6), R-03 onu `IStageStayWriter` arayüzü üzerinden çağırır.

### [ ] K-18 · StageDefinition modeli
- **Girdi:** yok. `SlaDefinition` (K-01) paralel yapılabilir; yoksa `// TODO(K-01)` ile geçici tip.
- **Çıktı:** `Core/Model/StageDefinition.cs`; K-01'e `ActivityDefinition.Stage`, K-04'e `SchemeDefinition.Stages` alanı (bu dosyalar o görevlerin sahibindeyse sahibine PR; yoksa burada eklenir).
- **Adımlar:**
  1. `sealed record StageDefinition(Name, Order: int, DisplayName?, Sla: SlaDefinition?, Annotations: JsonElement?)`.
  2. `ActivityDefinition.Stage: string?` (varsayılan `null`).
  3. `SchemeDefinition.Stages: ImmutableArray<StageDefinition>` (varsayılan boş); yardımcılar `FindStage(name)` (yoksa `StageNotFoundException : WorkflowException`), `StageOf(activityName) : StageDefinition?`, `StagesOrdered`.
  4. K-10 validator kuralları (K-10'a eklenir): `SCH018` activity `stage` mevcut bir stage'e işaret eder; `SCH019` stage adları benzersiz, `order` benzersiz; `SCH020` stage `sla.calendar` mevcut (`SCH015` ile aynı `calendarExists` kancası).
  5. K-09 parser: `stages` alanı yoksa boş dizi; `designer` gibi yok sayılmaz, modele girer (hash'e dahil).
- **Kabul testi:** `StageOf("Review") == Approval`; `StageOf("Draft")` stage'siz şemada `null`; `samples/InvoiceApproval/scheme.json` round-trip'te `stages` korunur; `SCH018` için pozitif/negatif şema.

### [ ] O-06 · Stage gözlemlenebilirliği (StageStayWriter, event'ler, stage SLA)
- **Girdi:** K-18, O-01 (`StayWriter`), O-02 (event sink), O-04 (`SlaScheduler`), P-03 (`IHistoryStore` stage metotları), R-02 (`CurrentStage*` alanları), R-03 (çağıran).
- **Çıktı:** `Observability/Stays/StageStayWriter.cs`, `StageStay.cs` (Abstractions'ta), `StageEnteredEvent` / `StageExitedEvent` (O-02 alt tipleri), `WorkflowQueries.GetStageStaysAsync` / `QueryStageStaysAsync` / `GetStageStatisticsAsync` (O-05 ile aynı desen).
- **Adımlar:**
  1. `StageStay(Id, ProcessId, SchemeId, SchemeCode, SchemeVersion, StageName, TenantId, EnteredAt, ExitedAt?, DurationMs?, WorkingDurationMs?, EnteredFromActivity?, EnteredToActivity, ExitedFromActivity?, ExitedToActivity?, EnteredVia, ExitedVia?, VisitNo, SlaDeadlineAt?, SlaBreached)`.
  2. `OnTransitionAsync(instance, fromActivity, toActivity, now, enteredVia, exitTrigger, identityId, ct)` — `TransitionExecutor` adım 9'dan sonra çağırır: `stageOf(from) == stageOf(to)` → hiçbir şey; farklıysa `CloseAsync` (açık stage stay, süreler `IWorkCalendar.WorkingTimeBetween`), `StageExited` event, stage SLA timer'larını sil (`name` öneki `sla:stage:`), sonra `OpenAsync` (`VisitNo` sayımı), `StageEntered` event, stage `sla` varsa `SlaScheduler.ScheduleStageAsync` (`ITimerStore.Register(kind: Sla, name: $"sla:stage:{stage}:{threshold}", payload: { stage, threshold, deadline, stageEnteredAt })`). `CurrentStage` / `CurrentStageEnteredAt` instance üzerinde güncellenir.
  3. `OnFinalAsync(instance, now, exitedVia: Finalize|Terminate)` — `StatusResolver.AfterChain` / `OnUnhandledError` çağırır: açık stage stay kapatılır.
  4. `SlaScheduler.FireAsync` (O-04) stage payload'ını tanır: hâlâ aynı `CurrentStage` ve aynı `CurrentStageEnteredAt` ise `SlaWarning` / `SlaBreached` event (payload'da `stage` alanı dolu, `activity` o anki activity); breach'te `StageStay.SlaBreached = true`. Çıkışta breached ise `SlaRecovered`.
  5. Metrikler (O-03 meter'a eklenir): `workflow.stage.dwell_seconds`, `workflow.stage.working_dwell_seconds` (histogram; etiketler scheme, stage, tenant), `workflow.stage.active_count` (gauge). `sla.warning_total` / `breach_total` etiketlerine `stage` eklenir (activity SLA'sında boş).
  6. `IHistoryStore`'a (P-00): `OpenStageStayAsync`, `CloseStageStayAsync`, `GetOpenStageStayAsync`, `GetStageStaysAsync`, `QueryStageStaysAsync(StageStayQuery)`, `MarkStageSlaBreachedAsync`. Tablo `workflow_stage_stay` (P-11): `activity_stay` ile aynı sütun deseni + `entered_from_activity`, `entered_to_activity`, `exited_from_activity`, `exited_to_activity`; unique partial index `(process_id) where exited_at is null`; index `(scheme_code, stage_name, entered_at)`.
  7. `GetOverdueProcessesAsync` (O-05) `stage` filtresi kazanır: `OverdueProcess` kaydına `Stage`, `StageEnteredAt` eklenir.
- **Kabul testi (Scenarios, InvoiceApproval):** `Draft → Review` → `StageExited(Preparation)` + `StageEntered(Approval)`; `Review → DirectorReview` (aynı stage) → stage event yok, Approval stay açık kalır; `Review → Rejected` → Approval kapanır, `DurationMs` iki activity süresinin toplamı; stage SLA 5 wdays, `80%` → 4 iş günü sonra Warning (Review→DirectorReview geçişinden etkilenmez); `Finalized` → açık stage stay kapanır; `Escalated → Review → Draft` → Preparation `VisitNo = 2`.
