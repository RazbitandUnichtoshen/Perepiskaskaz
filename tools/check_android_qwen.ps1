param(
    [string]$PackageName = "com.skaz.manager",
    [int]$LogLines = 4000
)

$ErrorActionPreference = "Continue"
$adb = Get-Command adb -ErrorAction SilentlyContinue
if (-not $adb) {
    throw "ADB не найден. Установи Android SDK Platform Tools и добавь adb в PATH."
}

$devices = @(& adb devices | Select-String -Pattern "^\S+\s+device$")
if ($devices.Count -eq 0) {
    throw "Нет подключённого Android-устройства. Включи USB debugging и подтверди RSA-запрос на телефоне."
}

$serial = ($devices[0].ToString() -split "\s+")[0]
function Invoke-Adb([string[]]$Arguments) {
    & adb -s $serial @Arguments 2>&1
}

$deviceModel = (Invoke-Adb @("shell", "getprop", "ro.product.model") | Out-String).Trim()
$androidVersion = (Invoke-Adb @("shell", "getprop", "ro.build.version.release") | Out-String).Trim()
$apiLevel = (Invoke-Adb @("shell", "getprop", "ro.build.version.sdk") | Out-String).Trim()
$memory = (Invoke-Adb @("shell", "cat", "/proc/meminfo") | Select-String -Pattern "^MemTotal:").ToString()
$packages = @(Invoke-Adb @("shell", "pm", "list", "packages") | ForEach-Object {
    ($_ -replace "^package:", "").Trim()
} | Where-Object { $_ -match "skaz" })

$packageInstalled = (Invoke-Adb @("shell", "pm", "path", $PackageName) | Out-String).Trim()
$memInfo = @()
if ($packageInstalled -and $packageInstalled -notmatch "Error") {
    $memInfo = @(Invoke-Adb @("shell", "dumpsys", "meminfo", $PackageName))
}

$rawLogs = @(Invoke-Adb @("logcat", "-d", "-t", "$LogLines") | Select-String -Pattern "LiteRT|Qwen|LocalModelRuntime|local_model|Skaz")
$redactedLogs = @($rawLogs | ForEach-Object {
    "$_" -replace "(?i)(prompt|response|message|text)\s*[:=].*$", '$1=[redacted]'
})

$report = [ordered]@{
    checked_at = (Get-Date).ToString("o")
    device_serial = $serial
    device_model = $deviceModel
    android_version = $androidVersion
    android_api = $apiLevel
    memory_total = $memory
    packages_matching_skaz = $packages
    selected_package = $PackageName
    selected_package_installed = [bool]($packageInstalled -and $packageInstalled -notmatch "Error")
    package_path = $packageInstalled
    app_memory_excerpt = @($memInfo | Select-Object -First 35)
    relevant_log_count = $rawLogs.Count
    relevant_logs_redacted = $redactedLogs
    limitations = @(
        "Скрипт не устанавливает APK, не запускает приложение и не отправляет сообщения.",
        "Для smoke-test открой приложение вручную, дождись загрузки локальной модели и отправь одно короткое сообщение.",
        "Проверь редактирование логов перед передачей отчёта."
    )
}

New-Item -ItemType Directory -Force -Path "artifacts" | Out-Null
$outPath = "artifacts/android-qwen-device-report.json"
$report | ConvertTo-Json -Depth 10 | Set-Content -Path $outPath -Encoding utf8
$report | ConvertTo-Json -Depth 10
Write-Host ([Environment]::NewLine + "Отчёт сохранён: $outPath")
