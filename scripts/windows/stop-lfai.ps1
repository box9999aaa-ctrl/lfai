# Остановка системы LFAI (Windows). Данные (база, файлы) сохраняются.
$ErrorActionPreference = "Continue"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$Host.UI.RawUI.WindowTitle = "LFAI - остановка"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $RepoRoot

function Stop-WithError($text) {
    Write-Host ""
    Write-Host $text -ForegroundColor Red
    Read-Host "Нажмите Enter, чтобы закрыть окно" | Out-Null
    exit 1
}

Write-Host "LFAI: остановка системы" -ForegroundColor White

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Stop-WithError "Docker не найден, останавливать нечего."
}

& docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Docker не запущен, значит и система не работает." -ForegroundColor Green
    Start-Sleep -Seconds 4
    exit 0
}

& docker compose down
if ($LASTEXITCODE -ne 0) {
    Stop-WithError "Не удалось остановить систему. Причину смотрите выше."
}

Write-Host ""
Write-Host "Система остановлена. Данные сохранены и будут на месте при следующем запуске." -ForegroundColor Green
Start-Sleep -Seconds 4
