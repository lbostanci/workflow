## Görev
- Kimlik: `X-nn` · Kavram dosyası: `concepts/<kavram>.md` · Dalga: n
- Başlık `[x] <tarih> #<PR>` yapıldı mı: [ ]

## Kabul testleri (her madde bir test metodu, adı `<Görev>_<ne>`)
- [ ] `Xnn_...`
- [ ] `Xnn_...`

## Kontrol listesi
- [ ] `dotnet build -warnaserror` temiz, tüm test projeleri yeşil (Postgres **ve** SQL Server sözleşme testleri dahil, store dokunulduysa)
- [ ] `dotnet format --verify-no-changes` temiz
- [ ] `tests/WorkflowEngine.Architecture.Tests` yeşil
- [ ] Yalnız bu görevin Çıktı'sındaki dosyalara dokunuldu
- [ ] `PATTERNS.md`'deki desenler kopyalandı; sapma varsa aşağıda gerekçesi ve `PATTERNS.md` güncellemesi aynı PR'da
- [ ] Kavram dosyası Çıktı/Adımlar gerçekle uyuşuyor; `scripts/task-status.sh` çalıştırıldı
- [ ] Tasarım kararı değiştiyse `README.md §2`, soru varsa `§5`

## Sapmalar / notlar
-
