param(
    [string[]]$Models = @("qwen2.5:3b", "qwen3:1.7b", "qwen3:0.6b"),
    [switch]$Benchmark
)

$ErrorActionPreference = "Continue"
$baseUrl = "http://127.0.0.1:11434"
$report = [ordered]@{
    checked_at = (Get-Date).ToString("o")
    computer = $env:COMPUTERNAME
    os = (Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Caption)
    processor = (Get-CimInstance Win32_Processor -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty Name)
    python = $null
    gpu = @()
    ollama_path = $null
    ollama_version = $null
    ollama_models = @()
    ollama_running = $false
    smoke_tests = @()
    benchmark_requested = [bool]$Benchmark
    notes = @()
}

$python = Get-Command python -ErrorAction SilentlyContinue
if ($python) {
    $report.python = (& python --version 2>&1 | Out-String).Trim()
} else {
    $report.notes += "Python не найден в PATH."
}

$nvidia = Get-Command nvidia-smi -ErrorAction SilentlyContinue
if ($nvidia) {
    $gpu = & nvidia-smi --query-gpu=name,memory.total,memory.free,driver_version --format=csv,noheader 2>&1
    if ($LASTEXITCODE -eq 0) { $report.gpu = @($gpu | ForEach-Object { "$_".Trim() }) }
    else { $report.notes += "nvidia-smi найден, но не смог прочитать GPU: $gpu" }
} else {
    $report.notes += "nvidia-smi не найден; проверь, установлен ли драйвер NVIDIA."
}

$ollama = Get-Command ollama -ErrorAction SilentlyContinue
$ollamaPath = if ($ollama) { $ollama.Source } else { $null }
if (-not $ollamaPath) {
    $defaultOllamaPath = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
    if (Test-Path $defaultOllamaPath) { $ollamaPath = $defaultOllamaPath }
}
if ($ollamaPath) {
    $report.ollama_path = $ollamaPath
    $report.ollama_version = (& $ollamaPath --version 2>&1 | Out-String).Trim()
} else {
    $report.notes += "Ollama не найден в PATH или стандартной папке установки. Скрипт ничего не устанавливает."
}

try {
    $tags = Invoke-RestMethod -Uri "$baseUrl/api/tags" -TimeoutSec 4
    $report.ollama_running = $true
    $report.ollama_models = @($tags.models | ForEach-Object { $_.name })
} catch {
    $report.notes += "Ollama API не отвечает на $baseUrl. Запусти Ollama и повтори."
}

if ($report.ollama_running) {
    foreach ($model in $Models) {
        $installed = @($report.ollama_models | Where-Object {
            $_ -eq $model
        })
        if ($installed.Count -eq 0) {
            $report.smoke_tests += @{
                model = $model
                status = "not_installed"
                note = "Модель не найдена; автоматическая загрузка не выполнялась."
            }
            continue
        }

        $started = Get-Date
        try {
            $body = @{
                model = $model
                messages = @(
                    @{ role = "system"; content = "Отвечай естественно и кратко по-русски." },
                    @{ role = "user"; content = "Проверка связи. Поздоровайся одним предложением." }
                )
                stream = $false
                think = $false
                options = @{ temperature = 0.4; num_predict = 96 }
            } | ConvertTo-Json -Depth 8
            $bytes = [System.Text.Encoding]::UTF8.GetBytes($body)
            $answer = Invoke-RestMethod -Uri "$baseUrl/api/chat" -Method Post -ContentType "application/json; charset=utf-8" -Body $bytes -TimeoutSec 120
            $report.smoke_tests += @{
                model = $model
                status = "ok"
                elapsed_ms = [int]((Get-Date) - $started).TotalMilliseconds
                response = [string]$answer.message.content
            }
        } catch {
            $report.smoke_tests += @{
                model = $model
                status = "failed"
                elapsed_ms = [int]((Get-Date) - $started).TotalMilliseconds
                error = $_.Exception.Message
            }
        }

        if ($Benchmark -and $python) {
            $safeName = $model.Replace(":", "-")
            & python tools/local_model_bench.py --model $model --base-url $baseUrl --output "artifacts/local-$safeName-device-report.json"
            if ($LASTEXITCODE -ne 0) {
                $report.notes += "Полный benchmark $model завершился с дефектами или ошибкой; смотри JSON в artifacts/."
            }
        }
    }
}

New-Item -ItemType Directory -Force -Path "artifacts" | Out-Null
$outPath = "artifacts/local-qwen-device-report.json"
$report | ConvertTo-Json -Depth 10 | Set-Content -Path $outPath -Encoding utf8
$report | ConvertTo-Json -Depth 10
Write-Host ([Environment]::NewLine + "Отчёт сохранён: $outPath")
