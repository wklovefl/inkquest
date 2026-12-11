# 打游戏前运行：释放显存 + 停掉容器
Write-Host "释放 Ollama 显存…" -ForegroundColor Yellow
foreach ($m in @("qwen3:8b", "qwen3:4b", "qwen2.5:7b")) {
    try { ollama stop $m 2>$null } catch {}
}
if (Get-Command docker -ErrorAction SilentlyContinue) {
    Write-Host "停止 docker compose 服务…" -ForegroundColor Yellow
    docker compose down 2>$null
}
Write-Host "完成。建议再手动退出 Docker Desktop 托盘程序。" -ForegroundColor Green
ollama ps
