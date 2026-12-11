# SLA

## Tanım
Bir activity'de **beklenen** kalış süresi ve eşikleri. Aşıldığında süreci taşımaz; yalnız event ve metrik üretir. Alert mekanizması bu event'leri tüketir.

## Referans ne yapıyor
Doğrudan SLA kavramı yok. `IdleTimeout` var ama o süreci başka adıma taşır.

## Biz ne yapıyoruz
- Activity üzerinde `sla` bloğu.
- Girişte `SlaDeadlineAt` hesaplanır (takvim-duyarlı), `ActivityStay` satırına yazılır.
- Her `warnAt` ve `breachAt` için timer tablosuna `kind: Sla` kaydı; timer worker ateşleyince `SlaWarning` / `SlaBreached` event'i.
- Activity'den çıkışta bekleyen SLA timer'ları silinir; breach sonrası çıkış `SlaRecovered` üretir.
- `IdleTimeout` ile birlikte kullanılabilir: SLA uyarır, IdleTimeout taşır.
- Aynı `sla` bloğu [Stage](stage.md) üzerinde de tanımlanabilir: stage'e ilk girişte kurulur, stage içindeki activity geçişlerinde silinmez, stage'den çıkışta silinir. Timer adı `sla:stage:<stage>:<threshold>`; event payload'ında `stage` dolu. Yürütme O-06'da.

## Alanlar
```json
"sla": {
  "expected": "2 wdays",
  "warnAt": ["50%", "80%"],
  "breachAt": "100%",
  "calendar": "default"
}
```
Yüzde değerleri `expected`'a göre; mutlak süre de kabul edilir (`"4 whours"`).

## Event payload
```json
{ "type": "SlaWarning", "processId": "...", "activity": "Review", "threshold": "80%",
  "deadlineAt": "...", "elapsedWorking": "PT12H", "tenantId": null }
```

## Sorgu
`GetSlaStatusAsync(processId)` → deadline, kalan iş süresi, geçilen eşikler.
`GetOverdueProcessesAsync(schemeCode?, activity?, olderThan)` → anlık liste.

## MVP durumu
Tam kapsamda (karar #11).

## İlişkili
[Activity](activity.md) · [Timer](timer.md) · [Work Calendar](work-calendar.md) · [Observability](observability.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md).

### [ ] O-04 · SlaScheduler
- **Girdi:** K-01 (`SlaDefinition`), K-16, P-05, O-01 (`ActivityStay`), O-02 (event sink).
- **Çıktı:** `Observability/Sla/SlaScheduler.cs`, `SlaStatus.cs`
- **Adımlar:**
  1. `ScheduleAsync(instance, activity, enteredAt, ct)` — activity girişinde `TransitionExecutor` çağırır: `deadline = cal.Add(enteredAt, sla.Expected)`; her `warnAt` eşiği için `at = yüzde ise cal.Add(enteredAt, Expected × p) / mutlak ise cal.Add(enteredAt, d)`; `ITimerStore.Register(kind: Sla, name: $"sla:{activity}:{threshold}", payload: { threshold, deadline })`; breach için aynı şekilde `name: $"sla:{activity}:breach"`. `ActivityStay.SlaDeadlineAt = deadline`.
  2. `FireAsync(TimerRecord r, ct)` — TimerWorker'dan: instance yükle; hâlâ aynı activity ve aynı `CurrentActivityEnteredAt` ise (payload ile karşılaştır) `SlaWarning` / `SlaBreached` event yayınla; breach'te `ActivityStay.SlaBreached = true`; metrik `sla.warning_total` / `sla.breach_total`. Değilse sessizce tamamla.
  3. Çıkışta (TransitionExecutor): breached ise `SlaRecovered` event.
  4. `GetSlaStatusAsync(processId)`: açık stay'in `SlaDeadlineAt`, `remainingWorking = cal.WorkingTimeBetween(now, deadline)`, geçilen eşikler (timer tablosunda kalmayanlar). O-06 ile `SlaStatus.Stage` alt bloğu eklenir (açık stage stay'in deadline'ı).
  5. `ScheduleStageAsync` / stage payload'lı `FireAsync` dalı O-06'da yazılır; bu görev yalnız activity SLA'sını kapsar ama `FireAsync` payload'ı `stage` alanını baştan taşır (null).
- **Kabul testi:** `FakeTimeProvider` ile 2 wdays SLA, 80% uyarı: 1.6 iş günü → Warning event; 2 iş günü → Breached; çıkış → Recovered; activity değiştikten sonra eski timer ateşlenirse event yok.
