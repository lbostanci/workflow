# Timer

## Tanım
Zaman tetikli geçiş. Instance kaynak activity'ye girince timer kaydedilir; başka bir transition ile çıkarsa silinir; süresi dolunca transition ateşlenir (condition yeniden kontrol edilir).

## Referans ne yapıyor
- Beş tip: `Interval` (ms veya `"1 d 3 h"`), `Time` (`HH:mm`, geçmişse yarın), `Date` (00:00), `DateAndTime`, `Expression` (DateTime döner).
- Takvim-duyarlı birimler: `whours`, `wdays`, `wmonth`, `wyears`.
- `NotOverrideIfExists`: aynı ada sahip timer varsa üzerine yazma.
- Restart sonrası gecikmiş timer'lar işlenir. Çoklu sunucuda dağıtım ücretli özellik.

## Biz ne yapıyoruz
- Aynı beş tip ve birimler.
- **Claim-based dağıtım çekirdekte**: kilitli batch claim (`ISqlDialect.ClaimTimers`: Postgres `FOR UPDATE SKIP LOCKED`, SQL Server `UPDLOCK, READPAST`), `ClaimedBy` / `ClaimedUntil` lease. Koordinatör yok.
- Gecikme metriği `workflow.timer.lag_seconds`; gecikmiş işlenen timer `TimerMissed` event'i üretir.
- SLA eşikleri de bu tabloyu kullanır (`kind: Sla`).

## Alanlar
```json
// şema: timers[]
{ "name": "ReviewDeadline", "type": "Interval", "value": "2 wdays", "calendar": "default", "notOverrideIfExists": false }
{ "name": "NightlyRun",     "type": "Time",     "value": "02:00" }
{ "name": "Dynamic",        "type": "Expression", "engine": "ncalc", "expression": "Now + Hours(Priority == 'High' ? 24 : 72)" }
```

## Tablo (`WorkflowProcessTimer`)
`Id, ProcessId, Name, Kind (Transition|Sla|IdleTimeout), NextExecutionAt, ClaimedBy, ClaimedUntil, Ignore, TenantId`

## Worker döngüsü
1. Due + claim edilmemiş timer'ları `batch` kadar claim et.
2. Her biri için instance'ı yükle, lease al, transition yürüt.
3. Başarı → timer sil (veya tekrar eden tip için ileri taşı). Hata → instance status hata akışı; timer sil.
4. Boş batch → exponential backoff (min/max yapılandırılabilir).

## MVP durumu
Tam kapsamda.

## İlişkili
[Transition](transition.md) · [Work Calendar](work-calendar.md) · [SLA](sla.md) · [Workflow Runtime](workflow-runtime.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md).

### [ ] K-00 · WorkDuration ve DurationParser
- **Girdi:** yok. **İlk görevlerden**; birçok model buna bağımlı.
- **Çıktı:** `Core/Time/WorkDuration.cs`, `DurationParser.cs`, `WorkDurationJsonConverter.cs`
- **Adımlar:**
  1. `WorkDuration(TimeSpan Wall, int WorkingHours, int WorkingDays, int WorkingMonths, int WorkingYears, string Raw)` — duvar saati ve iş birimleri ayrı tutulur; `IsCalendarAware`.
  2. Parser girdileri: saf sayı → ms; `"1 d 3 h 20 m 5 s"`; `"2 wdays"`, `"4 whours"`, `"1 wmonth"`, `"1 wyear"`; karışık (`"1 d 4 whours"`) kabul. Birim kısaltmaları: `ms s m h d w` ve `whours wdays wmonth wyears` (+ `wd wh` kısaları).
  3. Hata → `FormatException` açıklayıcı mesaj (`"unknown unit 'x' in '…'"`).
  4. `ToString()` kanonik: `"1d 3h"`, `"2wd"`.
- **Kabul testi:** 15 örnek tablo testi; round-trip parse(ToString()) eşit.

### [ ] K-08 · TimerDefinition modeli
- **Girdi:** K-00.
- **Çıktı:** `Core/Model/TimerDefinition.cs`
- **Adımlar:** `TimerDefinition(Name, Type: TimerType, Value: string, Engine?, Calendar?, NotOverrideIfExists = false)`; `TimerType { Interval, Time, Date, DateAndTime, Expression }`. `Value` tipe göre yorumlanır (parse zamanı değil, hesap zamanı — K-15).
- **Kabul testi:** JSON round-trip.

### [ ] K-15 · TimerDueCalculator
- **Girdi:** K-08, K-00, `IWorkCalendar` (K-16), `IExpressionEvaluator` (K-12).
- **Çıktı:** `Core/Time/TimerDueCalculator.cs`
- **Adımlar:**
  1. `CalculateAsync(TimerDefinition t, DateTimeOffset now, IWorkCalendar cal, EvaluationContext ctx, ct) : DateTimeOffset`.
  2. `Interval` → `cal.Add(now, WorkDuration)`; `Time` → bugün `HH:mm` takvim TZ'sinde, geçmişse yarın; `Date` → o gün 00:00 takvim TZ; `DateAndTime` → verilen; `Expression` → evaluator `EvaluateAsync<DateTimeOffset>`.
- **Kabul testi:** Cuma 17:00 + `"48 whours"` (09–18, Pzt–Cum) → Salı 17:00 … hesabı doğrulayan 6 vaka; `Time` geçmiş saat → yarın.

### [ ] P-05 · ITimerStore (bkz. [persistence.md](persistence.md#görevler))

### [ ] R-04 · TimerWorker
- **Girdi:** P-05, R-03 (TransitionExecutor), R-01 (worker altyapısı).
- **Çıktı:** `Runtime/Timers/TimerWorker.cs`, `TimerOptions.cs`, `TimerRecord.cs`
- **Adımlar:**
  1. `TimerRecord(Id, ProcessId, Name, Kind: Transition|Sla|IdleTimeout, NextExecutionAt, ClaimedBy?, ClaimedUntil?, Payload: JsonElement?, TenantId?)`.
  2. `BackgroundService`: döngü → `ITimerStore.ClaimDueAsync(batch, nodeId, lease)`; boşsa backoff (`PollInterval` → ×2 → `MaxPollInterval`); doluysa her kaydı worker pool'a (R-01) ver.
  3. Her kayıt: `kind` switch → `Transition`: `TransitionExecutor.ExecuteAsync(instance, TriggerMatch.Timer(name))`; `Sla`: `SlaScheduler.Fire` (O-04); `IdleTimeout`: R-07.
  4. Başarı/başarısızlık sonunda `ITimerStore.Complete(id)`. Instance `ConcurrencyException` → `Reschedule(id, now + 5 s)`.
  5. `lag = now - NextExecutionAt` → `workflow.timer.lag_seconds`; `lag > MissedThreshold` → `TimerMissed` event.
  6. Kayıt: activity girişinde `TimerRegistrar.RegisterForActivity(instance, activity)` outgoing Timer-trigger transition'ları için `TimerDueCalculator` + `Register`; `NotOverrideIfExists` kontrolü. Çıkışta `DeleteByProcess(processId, kinds: Transition|Sla|IdleTimeout)`.
- **Kabul testi:** InMemory store + `FakeTimeProvider`: timer kaydı, zaman ileri, worker tek tur → geçiş oldu; 2 worker aynı store → her timer bir kez; condition false → timer tüketildi, activity değişmedi.
