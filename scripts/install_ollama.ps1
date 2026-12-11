# 安装 Ollama 并拉取本项目使用的模型（Windows）
$ErrorActionPreference = "Continue"

if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    Write-Host "安装 Ollama（winget）…" -ForegroundColor Yellow
    winget install -e --id Ollama.Ollama --accept-package-agreements --accept-source-agreements
}

$ollama = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
if (-not (Test-Path $ollama)) { $ollama = "ollama" }

Write-Host "拉取 qwen3:4b（日常，约 2.5GB）…" -ForegroundColor Yellow
& $ollama pull qwen3:4b
Write-Host "拉取 qwen3:8b（演示，约 5.2GB，可跳过）…" -ForegroundColor Yellow
& $ollama pull qwen3:8b
& $ollama list
Write-Host "完成。把 .env 改成 LLM_PROFILE=dev 或 demo，然后重启服务。" -ForegroundColor Green
