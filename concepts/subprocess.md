# Subprocess (Alt Süreç)

## Tanım
Bir parent instance'ın bağımsız state/parametre/yaşam döngüsüne sahip child instance'lar üretmesi; paralel onaylar, çoklu sistem provizyonu gibi eşzamanlı işler için.

## Referans ne yapıyor
- Ayrı şema değil; aynı şema içinde `nestingLevel`. Fork transition (`isFork`) alt seviyeden üst seviyeye geçişte child oluşturur (`Start`), geri geçişte merge eder (`Finalize`).
- `SubprocessStartupType`: SameThread / AnotherThread / TimerQueue.
- Parametre: `StartupParameterCopyStrategy` (All / None / List), `FinalizeParameterMergeStrategy` (Overwrite / OnlyNull / List).
- Parent state kontrolü: parent subprocess'in var olamayacağı activity'ye geçerse child silinir (`DisableParentStateControl` ile kapatılır).
- `MergeViaSetState`: finalize'da parent'ı zorla hedef activity'ye taşı.
- Ayrı şemayı gömmek için Inline Activity (build adımında kopyalanır).

## Biz ne yapıyoruz
- **MVP'de yalnız model alanları**: `ProcessInstance.rootProcessId`, `parentProcessId`; `Activity.nestingLevel`; `Transition.isFork`, `subprocessInOut`, `mergeViaSetState`, `disableParentStateControl`.
- Davranış v2. Alanları şimdi koymanın sebebi: sonra migration ve model kırılması yaşamamak.
- v2'de tasarım kararı bekleyen nokta: referansın "aynı şema içinde nesting" modeli mi, yoksa "ayrı şemaya referans" modeli mi (daha okunabilir JSON, ama versiyonlama karmaşası).

## MVP durumu
Model var, davranış yok.

## İlişkili
[Transition](transition.md) · [Process Instance](process-instance.md) · [Scheme](scheme.md)

---

## Görevler

Ortak kurallar: [../PROJECT-STRUCTURE.md](../PROJECT-STRUCTURE.md).

### [ ] SP-01 · Model alanları (MVP)
- **Girdi:** K-01, K-02, R-02.
- **Çıktı:** alanlar ilgili record'larda (ayrı dosya yok).
- **Adımlar:** `ActivityDefinition.NestingLevel`, `TransitionDefinition.IsFork / SubprocessInOut / MergeViaSetState / DisableParentStateControl`, `ProcessInstanceRecord.RootProcessId / ParentProcessId`. `CreateInstance` → `RootProcessId = ProcessId`, `ParentProcessId = null`. Validator: `IsFork=true` olan transition varsa `SCH090 "subprocess not supported in this version"` **hata** (sessiz yok sayma yok).
- **Kabul testi:** fork içeren şema kaydı reddedilir; normal şemada `RootProcessId == ProcessId`.

### [ ] SP-02 · Fork/merge davranışı <span>(v2)</span>
- Kapsam notu: `ForkStart` → child record (`ParentProcessId`, `RootProcessId` kopya, `NestingLevel+1`), parametre copy stratejisi; `ForkFinalize` → merge stratejisi, child silme, `MergeViaSetState`; parent state control. Karar bekliyor: aynı-şema nesting mi, ayrı şema referansı mı.
