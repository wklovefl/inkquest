# 部署说明（Docker / 本机）

## 0. 先回答一个常见疑问

**Docker 不需要装在项目文件夹里。** Docker Desktop 是系统级软件，默认装到
`C:\Program Files\Docker`；镜像与容器数据存在 WSL2 的虚拟磁盘里
（`%LOCALAPPDATA%\Docker\wsl\...`）。项目目录里只有两份“配方”：

```
docker-compose.yml               # 全容器：api + postgres + ollama（作业一键启动用）
docker-compose.host-ollama.yml   # 只容器化 api + postgres，模型用本机 Ollama
backend/Dockerfile               # 镜像构建脚本
```

## 1. 装之前确认

| 项目 | 要求 |
|---|---|
| 权限 | 第一次安装需要管理员（会装 WSL2 组件） |
| 虚拟化 | BIOS 里开启 VT-x/AMD-V；`wsl --status` 显示默认版本 2 |
| 磁盘 | 安装约 2GB；镜像 + 模型约 6~8GB（你的 C 盘剩 144GB，够用） |
| 重启 | 安装 WSL2/Docker 后通常需要重启一次 |

## 2. 安装

```powershell
winget install -e --id Docker.DockerDesktop --accept-package-agreements --accept-source-agreements
# 安装完重启电脑，然后：
wsl --update
docker --version
docker compose version
```

首次启动 Docker Desktop，等托盘图标变绿（Engine running）。

## 3. 两种运行方式

### 3.1 全容器（作业“依赖自包含”演示）

```powershell
cd d:\project\softwareProject
docker compose up -d --build
# 可选：拉模型（约 2.5GB）
docker compose --profile models up model-pull
# 打开 http://localhost:8080
```

说明：`api` 连 compose 内的 `db` 与 `ollama`；即使不拉模型，预置书架也能玩
（把 `LLM_PROFILE` 设为 `mock`）。

### 3.2 容器只跑 API + 本机 Ollama（Windows 8GB 显卡推荐）

GPU 由 Windows 上的 Ollama 直接用，避免 Docker GPU 透传的麻烦。

```powershell
# 让 Ollama 监听所有网卡（否则容器访问不到 127.0.0.1）
setx OLLAMA_HOST 0.0.0.0:11434
# 退出托盘里的 Ollama 再重新打开（或 ollama serve）

docker compose -f docker-compose.host-ollama.yml up -d --build
# http://localhost:8080
```

## 4. 验证清单

```powershell
docker compose ps                       # api/db 都是 healthy/running
curl http://localhost:8080/api/health   # {"status":"ok",...}
docker compose logs -f api              # 看启动日志与种子加载
docker compose down                     # 停止（数据在 volume 里）
```

## 5. 不装 Docker 也能完成作业

| 场景 | 做法 |
|---|---|
| 本机演示 | `.\scripts\dev.ps1`（venv + SQLite），功能完全一致 |
| 证明可容器化 | GitHub Actions 的 `docker` job 会真实构建镜像（`.github/workflows/ci.yml`） |
| 本地静态校验 | `pytest backend/tests/test_deploy.py` 校验 compose/Dockerfile/CI |
| 借用机器 | 在同学/云主机上 `docker compose up -d --build` 录屏 30 秒即可 |

## 6. 本机验证记录（2026-12-11）

环境：Windows 11 · Docker Desktop 29.10.1 · Compose v5.8.1（linux/overlayfs）

| 场景 | 结果 |
|---|---|
| `docker compose up -d --build`（api + db + ollama） | 3 个服务启动，api/db 均 `healthy`，`http://localhost:8080` 可访问 |
| 容器内 PostgreSQL + 种子 | 3 本预置书加载成功（封闭圆 / 多线 / 单元剧） |
| 容器版全链路 | 审问 → 守卫拦截 → 搜证 → 出示（慌张 +25）→ 推进 → 指认正确 → 导出 Markdown |
| `LLM_PROFILE=mock` 容器 | 无需任何模型即可玩（`/api/health` 显示 `provider=mock`） |
| `docker-compose.host-ollama.yml` + 本机 Ollama | 容器内 `host.docker.internal:11434` 返回 200；`demo` 档位（qwen3:8b）真实回复，缓存 2 条 / 命中 1 次 |

### 国内网络踩坑与解决

1. **`docker-credential-desktop` not found in %PATH%**
   Docker Desktop 装在用户目录时，新开的终端可能还没刷新 PATH。临时解决：
   ```powershell
   $bin = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin"
   $env:PATH = "$bin;$env:PATH"
   ```
2. **Docker Hub 鉴权超时**（`auth.docker.io` 直连失败）
   本机代理可用时，先在宿主机确认：
   ```powershell
   curl.exe -x http://127.0.0.1:7890 https://auth.docker.io/token
   ```
   若 Docker 仍拉不动，改用镜像或预拉基础镜像。
3. **pip 在镜像构建时超时**
   已支持构建参数（默认官方源）：
   ```powershell
   $env:PIP_INDEX_URL = "https://mirrors.aliyun.com/pypi/simple/"
   docker compose build
   ```
4. **11434 端口冲突**
   宿主机已跑 Ollama 时，compose 里的 ollama 不再映射宿主机端口（`expose` 仅容器网络可见）。
   需要从宿主机调试时：
   ```powershell
   docker compose exec ollama ollama list
   ```

## 7. 常见问题

| 现象 | 处理 |
|---|---|
| `port 8080 already allocated` | 改 `docker-compose.yml` 的 `8080:8000` 为 `8081:8000` |
| 容器访问 Ollama 超时 | 确认 `OLLAMA_HOST=0.0.0.0:11434` 且已重启 Ollama；`curl http://host.docker.internal:11434/api/tags` |
| 拉镜像很慢 | 给 Docker Desktop 配置镜像加速，或先用 `LLM_PROFILE=mock` |
| 8B 在容器里很慢/OOM | 用 3.2 方案让宿主机 Ollama 跑模型 |
| 磁盘疯涨 | `docker system prune -a`（会删未使用镜像） |
