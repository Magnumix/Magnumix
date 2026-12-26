# Сюда положить APK для разбора

Положите файл приложения сюда, например:

```text
Programs/apps/app.apk
```

## Важно: ваш компьютер и этот репозиторий — не одно и то же

Папка `C:\Programs\apps` на вашем Windows-компьютере **не попадает сюда сама**.
Файл нужно передать в Arena/GitHub одним из способов:

### Способ 1 — прикрепить в чат (самый простой)
Прикрепите `.apk` к следующему сообщению в этом чате (скрепка 📎).

### Способ 2 — загрузить на GitHub
1. Откройте: https://github.com/Magnumix/Magnumix/tree/arena/379f15ba-magnumix/Programs/apps
2. `Add file` → `Upload files` → выберите `.apk` → `Commit changes`
3. Напишите в чат «готово» и точное имя файла

> Через веб-интерфейс GitHub файл должен быть до 25 МБ. Если больше —
> используйте способ 1 или `git add Programs/apps/имя.apk && git commit && git push`
> в локальном клоне репозитория.

### Способ 3 — в локальном клоне
Если клонировали репозиторий к себе: положите APK в `Programs\apps\`
внутри клона, затем закоммитьте и запушьте в ветку
`arena/379f15ba-magnumix`.

После загрузки разбор запускается так:

```bash
python3 tools/apk_inspect.py Programs/apps/app.apk --json report.json --md report.md
```
