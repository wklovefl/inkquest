from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_compose_declares_required_services_and_port():
    text = _read("docker-compose.yml")
    for service in ("api:", "db:", "ollama:", "model-pull:"):
        assert service in text
    assert "8080:8000" in text
    assert "postgres:16" in text
    assert "DATABASE_URL" in text
    assert "LLM_PROFILE" in text


def test_host_ollama_compose_uses_bridge_host():
    text = _read("docker-compose.host-ollama.yml")
    assert "host.docker.internal:11434" in text
    assert "host-gateway" in text
    assert "8080:8000" in text
    assert "postgres:16" in text
    assert "ollama:" not in text  # 不启动 Ollama 容器


def test_dockerfile_is_self_contained():
    text = _read("backend/Dockerfile")
    assert "python:3.12-slim" in text
    assert "EXPOSE 8000" in text
    assert "uvicorn" in text
    assert "HEALTHCHECK" in text


def test_ci_runs_lint_tests_and_image_build():
    text = _read(".github/workflows/ci.yml")
    assert "ruff check" in text
    assert "pytest" in text
    assert "docker build" in text


def test_gitignore_protects_private_and_generated_files():
    text = _read(".gitignore")
    for pattern in (".env", "*.db", "backend/data/private/", "node_modules/"):
        assert pattern in text
