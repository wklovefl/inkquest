from app.core.config import Settings


def _s(**kw):
    return Settings(_env_file=None, **kw)


def test_dev_profile_uses_small_fast_model_with_zero_keep_alive():
    spec = _s(llm_profile="dev").resolve_llm()
    assert spec.provider == "ollama"
    assert spec.compile_model == "qwen3:4b"
    assert spec.npc_model == "qwen3:4b"
    assert spec.keep_alive == "0"


def test_demo_profile_uses_8b_for_compile_and_keeps_model_warm():
    spec = _s(llm_profile="demo").resolve_llm()
    assert spec.compile_model == "qwen3:8b"
    assert spec.keep_alive == "10m"


def test_mock_profile_never_touches_network():
    spec = _s(llm_profile="mock").resolve_llm()
    assert spec.provider == "mock"
    assert spec.keep_alive == 0


def test_api_profile_without_key_degrades_to_mock_instead_of_crashing():
    spec = _s(llm_profile="api", openai_api_key="").resolve_llm()
    assert spec.provider == "mock"


def test_provider_override_wins():
    spec = _s(llm_profile="dev", llm_provider="mock").resolve_llm()
    assert spec.provider == "mock"
