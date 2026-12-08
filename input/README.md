# Сюда положить APK

Положите сюда файл приложения, например:

```text
input/app.apk
```

или с оригинальным именем: `input/com.example.app-1.2.3.apk`

Дальше разбор запускается так:

```bash
python3 tools/apk_inspect.py input/app.apk --json report.json --md report.md
```

Папка `input/` специально исключена из `.gitignore` для `*.apk`,
чтобы файл можно было передать через git. В корень репозитория
(`/home/user/Magnumix/`) тоже можно — поиск идёт рекурсивно по всему проекту,
но для порядка используйте именно `input/`.
