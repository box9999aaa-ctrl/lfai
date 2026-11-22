# Запуск системы LFAI одним кликом (Windows).
# Что делает: проверяет Docker, при необходимости запускает Docker Desktop, поднимает весь стек
# (база, Redis, хранилище, API, воркер, веб), ждёт готовности и открывает калькулятор в браузере.
# Совместим с Windows PowerShell 5.1 (она есть в каждой Windows).

# Ошибки внешних программ проверяем сами по $LASTEXITCODE, поэтому "Continue":
# в PowerShell 5.1 режим "Stop" превращает любой вывод docker в stderr в исключение.
$ErrorActionPreference = "Continue"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$Host.UI.RawUI.WindowTitle = "LFAI - запуск"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $RepoRoot

$AppUrl = "http://localhost:3000/calculator"
$ApiLiveUrl = "http://localhost:8000/api/v1/live"
$Ports = @(3000, 8000, 5432, 6379, 9000)
$EngineWaitSeconds = 240
$StackWaitSeconds = 300

function Write-Step($text) { Write-Host ""; Write-Host $text -ForegroundColor Cyan }
function Write-Ok($text) { Write-Host $text -ForegroundColor Green }

function Stop-WithError($text) {
    Write-Host ""
    Write-Host $text -ForegroundColor Red
    Write-Host ""
    Read-Host "Нажмите Enter, чтобы закрыть окно" | Out-Null
    exit 1
}

function Test-Engine {
    & docker info *> $null
    return ($LASTEXITCODE -eq 0)
}

function Test-Url($url) {
    try {
        $response = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 5
        return ($response.StatusCode -eq 200)
    } catch {
        return $false
    }
}

Write-Host "LFAI: запуск системы" -ForegroundColor White
Write-Host "Папка проекта: $RepoRoot"

# 1. Docker установлен?
Write-Step "1/4  Проверяю Docker"
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Stop-WithError ("Docker не найден. Установите Docker Desktop: https://www.docker.com/products/docker-desktop/`n" +
        "После установки перезагрузите компьютер и запустите этот ярлык снова.")
}

# 2. Docker запущен? Если нет, запускаем Docker Desktop и ждём.
if (-not (Test-Engine)) {
    $dockerDesktop = Join-Path $env:ProgramFiles "Docker\Docker\Docker Desktop.exe"
    if (-not (Test-Path $dockerDesktop)) {
        Stop-WithError "Docker не отвечает, а Docker Desktop не найден по стандартному пути. Запустите Docker Desktop вручную и повторите."
    }
    Write-Host "Docker Desktop не запущен, запускаю. Это занимает до минуты..."
    Start-Process -FilePath $dockerDesktop
    $deadline = (Get-Date).AddSeconds($EngineWaitSeconds)
    while (-not (Test-Engine)) {
        if ((Get-Date) -gt $deadline) {
            Stop-WithError "Docker Desktop не запустился за $EngineWaitSeconds секунд. Откройте его вручную, дождитесь зелёного значка и повторите."
        }
        Write-Host "." -NoNewline
        Start-Sleep -Seconds 3
    }
    Write-Host ""
}
Write-Ok "Docker работает."

& docker compose version *> $null
if ($LASTEXITCODE -ne 0) {
    Stop-WithError 'Не найдена команда "docker compose". Обновите Docker Desktop до свежей версии.'
}

# 3. Порты свободны? Проверяем только если наш стек ещё не запущен.
Write-Step "2/4  Проверяю порты"
$ownContainers = @(& docker compose ps -q)
if ($ownContainers.Count -eq 0) {
    $busy = @()
    foreach ($port in $Ports) {
        $connection = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($connection) {
            $process = Get-Process -Id $connection.OwningProcess -ErrorAction SilentlyContinue
            $name = "неизвестная программа"
            if ($process) { $name = $process.ProcessName }
            $busy += "порт $port занят программой: $name"
        }
    }
    if ($busy.Count -gt 0) {
        Stop-WithError (("Нельзя запуститься: " + ($busy -join "; ") + ".`n") +
            "Закройте эти программы (например, локальный PostgreSQL или Redis) и запустите ярлык снова.")
    }
}
Write-Ok "Порты свободны."

# 4. Собираем и запускаем стек.
Write-Step "3/4  Запускаю систему"
Write-Host "При первом запуске собираются образы, это занимает 5-15 минут. Дальше запуск быстрый."
Write-Host "Образы собираются по очереди: так надёжнее на медленном интернете."
foreach ($service in @("api", "worker", "web")) {
    $built = $false
    for ($attempt = 1; ($attempt -le 2) -and (-not $built); $attempt++) {
        Write-Host ""
        Write-Host "Собираю: $service (попытка $attempt из 2)" -ForegroundColor Cyan
        & docker compose build $service
        if ($LASTEXITCODE -eq 0) { $built = $true }
    }
    if (-not $built) {
        Stop-WithError ("Не удалось собрать образ $service. Чаще всего причина в нестабильном интернете при скачивании пакетов.`n" +
            "Запустите ярлык ещё раз: уже скачанное не загружается заново. Если повторится, пришлите текст ошибки выше.")
    }
}
Write-Host ""
Write-Host "Запускаю контейнеры"
& docker compose up -d
if ($LASTEXITCODE -ne 0) {
    Stop-WithError "Не удалось запустить систему. Причину смотрите выше. Подробности: docker compose logs"
}

# 5. Ждём, пока веб и API ответят.
Write-Step "4/4  Жду готовности"
$deadline = (Get-Date).AddSeconds($StackWaitSeconds)
while (-not ((Test-Url $AppUrl) -and (Test-Url $ApiLiveUrl))) {
    if ((Get-Date) -gt $deadline) {
        Write-Host ""
        & docker compose ps
        Write-Host ""
        Write-Host "Последние строки журнала API и веба:" -ForegroundColor Yellow
        & docker compose logs --tail 30 api web
        Stop-WithError "Система не стала готова за $StackWaitSeconds секунд. Покажите этот текст разработчику."
    }
    Write-Host "." -NoNewline
    Start-Sleep -Seconds 3
}
Write-Host ""

Write-Ok "Система запущена."
Write-Host "  Калькулятор:  $AppUrl"
Write-Host "  API:          http://localhost:8000/docs"
Write-Host ""
Write-Host "Это окно можно закрыть: система продолжит работать."
Write-Host "Остановить её можно ярлыком `"LFAI - Остановить`"."
Start-Process $AppUrl
Start-Sleep -Seconds 8
