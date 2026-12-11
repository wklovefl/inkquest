# 本机一键启动（Windows）
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "已生成 .env（默认 mock 离线引擎）" -ForegroundColor Yellow
}

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "创建虚拟环境…" -ForegroundColor Yellow
    py -3.12 -m venv .venv
    & ".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
}

Write-Host "启动 InkQuest: http://127.0.0.1:8000" -ForegroundColor Green
& ".venv\Scripts\python.exe" -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
