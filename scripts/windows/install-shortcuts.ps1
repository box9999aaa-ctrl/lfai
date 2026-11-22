# Создаёт на рабочем столе два ярлыка: «LFAI - Запустить» и «LFAI - Остановить».
# Запускать один раз. Если папку проекта перенесёте, запустите установщик ещё раз.
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
# Берём реальный рабочий стол: он может быть перенаправлен в OneDrive.
$Desktop = [Environment]::GetFolderPath("Desktop")
$PowerShellExe = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
$Shell = New-Object -ComObject WScript.Shell

function New-Shortcut($name, $scriptName, $description, $iconIndex) {
    $script = Join-Path $PSScriptRoot $scriptName
    if (-not (Test-Path $script)) { throw "Не найден файл $script" }
    $path = Join-Path $Desktop ($name + ".lnk")
    $link = $Shell.CreateShortcut($path)
    $link.TargetPath = $PowerShellExe
    # Bypass действует только на этот запуск и не меняет настройки компьютера.
    $link.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$script`""
    $link.WorkingDirectory = $RepoRoot
    $link.Description = $description
    $link.WindowStyle = 1
    $link.IconLocation = (Join-Path $env:SystemRoot "System32\shell32.dll") + ",$iconIndex"
    $link.Save()
    Write-Host "Создан ярлык: $path" -ForegroundColor Green
}

New-Shortcut "LFAI - Запустить" "start-lfai.ps1" "Запустить систему LFAI и открыть калькулятор" 13
New-Shortcut "LFAI - Остановить" "stop-lfai.ps1" "Остановить систему LFAI (данные сохраняются)" 27

Write-Host ""
Write-Host "Готово. Ярлыки лежат на рабочем столе: $Desktop"
