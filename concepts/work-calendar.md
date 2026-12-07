# Work Calendar (İş Takvimi)

## Tanım
Çalışma günleri, saatleri ve tatiller. Takvim-duyarlı timer'lar (`wdays`, `whours`) ve `WorkingDurationMs` hesabı bunu kullanır.

## Referans ne yapıyor
Runtime seviyesinde tek takvim; `w` prefix'li birimler iş saatlerini atlar.

## Biz ne yapıyoruz
- Adlandırılmış takvimler (`ICalendarStore`); şema `defaultCalendar`, activity SLA ve timer `calendar` ile referans verir.
- MVP'de tek `default` takvim yeterli; çoklu takvim (tenant/departman) modelde hazır.
- Saat dilimi takvime ait; tüm hesaplar UTC'de saklanır, takvim TZ'sinde yorumlanır.
- SLA ve süre takibi MVP'ye alındığı için Work Calendar da MVP'de (karar #11).

## Alanlar
```json
{
  "name": "default",
  "timeZone": "Europe/Istanbul",
  "workingDays": {
    "Monday":    [{ "from": "09:00", "to": "18:00" }],
    "Tuesday":   [{ "from": "09:00", "to": "18:00" }],
    "Wednesday": [{ "from": "09:00", "to": "18:00" }],
    "Thursday":  [{ "from": "09:00", "to": "18:00" }],
    "Friday":    [{ "from": "09:00", "to": "18:00" }]
  },
  "holidays": ["2026-10-29", "2027-01-01"],
  "tenantId": null
}
```

## Arayüz
```csharp
public interface IWorkCalendar
{
    DateTimeOffset Add(DateTimeOffset from, WorkDuration d);
    TimeSpan WorkingTimeBetween(DateTimeOffset from, DateTimeOffset to);
}
```

## MVP durumu
Tek takvim, haftalık şablon + tatil listesi. Yıllık tekrar eden tatil kuralları v2.

## İlişkili
[Timer](timer.md) · [SLA](sla.md) · [Observability](observability.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md).

### [ ] K-16 · WorkCalendar implementasyonu
- **Girdi:** K-00.
- **Çıktı:** `Core/Time/IWorkCalendar.cs`, `WorkCalendar.cs`, `WorkCalendarDefinition.cs`, `AlwaysOnCalendar.cs`
- **Adımlar:**
  1. `WorkCalendarDefinition(Name, TimeZone: string, WorkingDays: IReadOnlyDictionary<DayOfWeek, ImmutableArray<TimeRange>>, Holidays: ImmutableArray<DateOnly>, TenantId?)`; `TimeRange(TimeOnly From, TimeOnly To)`.
  2. `IWorkCalendar { DateTimeOffset Add(DateTimeOffset from, WorkDuration d); TimeSpan WorkingTimeBetween(from, to); bool IsWorkingTime(DateTimeOffset at); }`.
  3. `Add`: `Wall` kısmı doğrudan eklenir; `WorkingHours` → iş saatleri aralıklarında ilerleyerek; `WorkingDays` → tatil olmayan çalışma günleri sayılarak, saat günün aynı saatine (günün dışındaysa ilk çalışma saatine) oturtulur; `WorkingMonths/Years` → takvim ayı/yılı ekle, çalışma gününe ileri yuvarla.
  4. `WorkingTimeBetween`: aralıkları kesiştirip topla; `TimeZoneInfo.FindSystemTimeZoneById` ile TZ dönüşümü, DST geçişlerine dikkat.
  5. `AlwaysOnCalendar` (7×24): takvim yoksa veya `w` birimi kullanılmadıysa.
- **Kabul testi:** Cuma 17:00 + 48 whours → Salı 17:00; Cuma 17:30 + 1 whour → Pazartesi 09:30; 29 Ekim tatil → atlanır; DST günü hesap doğru; `WorkingTimeBetween(Cum 16:00, Pzt 10:00) = 3 h`.

### [ ] P-07 · ICalendarStore (bkz. [persistence.md](persistence.md#görevler))

### [ ] R-13 · Calendar resolver
- **Girdi:** K-16, P-07.
- **Çıktı:** `Runtime/Time/CalendarResolver.cs`
- **Adımlar:** `ResolveAsync(name?, scheme, ct)`: `name ?? scheme.DefaultCalendar ?? "default"` → `ICalendarStore.Get` (5 dk cache) → `WorkCalendar`; bulunamazsa `AlwaysOnCalendar` + uyarı log.
- **Kabul testi:** cache hit; bilinmeyen ad → AlwaysOn + log.
