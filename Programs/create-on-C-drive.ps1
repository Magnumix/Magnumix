# Создаёт на диске C: папку для программ и наработок
# Запуск: PowerShell -> .\create-on-C-drive.ps1

$folders = @(
    "C:\Programs",
    "C:\Programs\apps",
    "C:\Programs\developments",
    "C:\Programs\drafts",
    "C:\Programs\archive"
)

foreach ($folder in $folders) {
    if (-not (Test-Path $folder)) {
        New-Item -ItemType Directory -Path $folder | Out-Null
        Write-Host "Создано: $folder"
    } else {
        Write-Host "Уже существует: $folder"
    }
}

Write-Host "Готово: C:\Programs"
