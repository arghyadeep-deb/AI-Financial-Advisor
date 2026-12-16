"""OpenAI-compatible fallback providers: order, rotation, streaming, history, listing. All mocked."""
import pytest
from utils import llm_brain as lb


class Msg:
    def __init__(self, content): self.content = content


@pytest.fixture
def world(monkeypatch):
    """Groq and Gemini fake, extras fake. calls records (provider, key, model)."""
    calls = []
    behaviour = {}   # provider slug -> callable(key, model) returning text or raising

    def factory(slug):
        class Fake:
            def __init__(self, **kw):
                self.key = kw.get("api_key") or kw.get("google_api_key")
                self.model = kw["model"]
            def invoke(self, messages):
                calls.append((slug, self.key, self.model))
                return Msg(behaviour[slug](self.key, self.model))
            def stream(self, messages):
                calls.append((slug, self.key, self.model))
                out = behaviour[slug](self.key, self.model)
                for part in (out if isinstance(out, list) else [out]):
                    yield Msg(part)
        return Fake

    monkeypatch.setattr(lb, "ChatGroq", factory("groq"))
    monkeypatch.setattr(lb, "ChatGoogleGenerativeAI", factory("gemini"))
    compat = {}

    def fake_compat(spec, key, model, max_tokens, streaming=False):
        calls.append(("build", spec.slug, key, model))
        return compat.setdefault(spec.slug, factory(spec.slug))(api_key=key, model=model)
    monkeypatch.setattr(lb, "_compat_llm", fake_compat)

    monkeypatch.setattr(lb, "GROQ_KEYS", [])
    monkeypatch.setattr(lb, "GOOGLE_KEYS", [])
    monkeypatch.setattr(lb, "DISABLED_GROQ_MODELS", set())
    for spec in lb.EXTRA_PROVIDERS:
        monkeypatch.setattr(spec, "keys", [])
        monkeypatch.setattr(spec, "disabled_keys", set())
        monkeypatch.setattr(spec, "disabled_models", set())
    behaviour["__calls"] = calls
    return behaviour, calls


def spec(slug):
    return next(s for s in lb.EXTRA_PROVIDERS if s.slug == slug)


def boom(msg="down"):
    def f(k, m): raise RuntimeError(msg)
    return f


def real(calls):
    return [c for c in calls if c[0] != "build"]


def test_order_groq_gemini_then_extras_then_fixed_answers(world, monkeypatch):
    b, calls = world
    monkeypatch.setattr(lb, "GROQ_KEYS", ["g"]); monkeypatch.setattr(lb, "GOOGLE_KEYS", ["x"])
    for slug in ("openrouter", "cerebras", "mistral"):
        monkeypatch.setattr(spec(slug), "keys", [slug + "-k"])
    b.update(groq=boom(), gemini=boom(), openrouter=boom(), cerebras=boom(), mistral=lambda k, m: "from mistral")
    assert lb.call_llm("s", "u", 50, agent_name="t") == "from mistral"
    order = []
    for c in real(calls):
        if c[0] not in order: order.append(c[0])
    assert order == ["groq", "gemini", "openrouter", "cerebras", "mistral"]
    b["mistral"] = boom()
    with pytest.raises(lb.ProviderUnavailable):
        lb.call_llm("s", "u", 50, agent_name="t")


def test_providers_without_keys_are_skipped(world, monkeypatch):
    b, calls = world
    monkeypatch.setattr(spec("nvidia"), "keys", ["n"])
    b["nvidia"] = lambda k, m: "nv"
    assert lb.call_llm("s", "u", 50, agent_name="t") == "nv"
    assert {c[0] for c in real(calls)} == {"nvidia"}


def test_no_keys_anywhere_raises_provider_unavailable(world):
    with pytest.raises(lb.ProviderUnavailable):
        lb.call_llm("s", "u", 50, agent_name="t")


def test_key_rotation_and_attempt_limit(world, monkeypatch):
    b, calls = world
    monkeypatch.setattr(spec("cerebras"), "keys", ["k1", "k2", "k3"])
    monkeypatch.setattr(lb._cfg, "LLM_MAX_ATTEMPTS", 2, raising=False)
    b["cerebras"] = lambda k, m: (_ for _ in ()).throw(RuntimeError("429 rate limit"))
    with pytest.raises(lb.ProviderUnavailable):
        lb.call_llm("s", "u", 50, agent_name="t")
    assert len(real(calls)) == 2        # attempt budget respected, not every key x model tried
    # good second key
    calls.clear()
    monkeypatch.setattr(lb._cfg, "LLM_MAX_ATTEMPTS", 4, raising=False)
    monkeypatch.setattr(spec("cerebras"), "keys", ["bad", "good"])
    monkeypatch.setattr(lb.random, "shuffle", lambda x: None)
    b["cerebras"] = lambda k, m: "ok" if k == "good" else (_ for _ in ()).throw(RuntimeError("429 rate limit"))
    assert lb.call_llm("s", "u", 50, agent_name="t") == "ok"
    assert [c[1] for c in real(calls)][-1] == "good"


def test_invalid_key_and_retired_model_are_disabled_for_the_process(world, monkeypatch):
    b, calls = world
    s = spec("mistral")
    monkeypatch.setattr(s, "keys", ["bad", "good"])
    monkeypatch.setattr(s, "models", ["retired", "current"])
    monkeypatch.setattr(lb.random, "shuffle", lambda x: None)
    monkeypatch.setattr(lb._cfg, "LLM_MAX_ATTEMPTS", 6, raising=False)

    def f(k, m):
        if k == "bad": raise RuntimeError("Error code: 401 - invalid api key")
        if m == "retired": raise RuntimeError("Error code: 404 - model_not_found")
        return "fine"
    b["mistral"] = f
    assert lb.call_llm("s", "u", 50, agent_name="t") == "fine"
    assert "bad" in s.disabled_keys and "retired" in s.disabled_models
    calls.clear()
    assert lb.call_llm("s", "u", 50, agent_name="t") == "fine"
    assert [(c[1], c[2]) for c in real(calls)] == [("good", "current")] if False else [(c[1], c[2]) for c in calls if c[0] == "mistral"] == [("good", "current")]


def test_model_overrides_from_env(monkeypatch):
    monkeypatch.setenv("OPENROUTER_MODELS", "a:free, b:free")
    monkeypatch.setenv("OPENROUTER_API_KEY_2", "k2")
    p = lb._CompatProvider("openrouter", "OpenRouter", "United States", "u", "OPENROUTER_API_KEY", 3,
                           "OPENROUTER_MODELS", ["d"])
    assert p.models == ["a:free", "b:free"] and p.keys == ["k2"]


def test_default_model_for_openrouter_is_a_free_id():
    assert all(m.endswith(":free") for m in spec("openrouter").models)


def test_history_call_uses_extras(world, monkeypatch):
    b, calls = world
    monkeypatch.setattr(spec("sambanova"), "keys", ["s"])
    seen = {}
    def f(k, m): return "hist"
    b["sambanova"] = f
    out = lb.call_llm_with_history("sys", [{"role": "user", "content": "hi"}], 50)
    assert out == "hist"


def test_stream_falls_over_to_extra_before_first_chunk(world, monkeypatch):
    b, calls = world
    monkeypatch.setattr(lb, "GROQ_KEYS", ["g"]); monkeypatch.setattr(lb, "GROQ_MODELS", ["m"])
    monkeypatch.setattr(spec("openrouter"), "keys", ["o"])
    b["groq"] = boom(); b["openrouter"] = lambda k, m: ["he", "llo"]
    assert "".join(lb.stream_llm("s", "u", 10, "t")) == "hello"


def test_stream_broken_midway_raises_interrupted_and_does_not_switch(world, monkeypatch):
    b, calls = world
    monkeypatch.setattr(spec("openrouter"), "keys", ["o"])
    monkeypatch.setattr(spec("cerebras"), "keys", ["c"])

    def partial(k, m): return ["part"]
    b["openrouter"] = partial; b["cerebras"] = lambda k, m: ["other"]

    class Breaks:
        def __init__(self, **kw): pass
        def stream(self, m):
            yield Msg("part")
            raise RuntimeError("cut")
    monkeypatch.setattr(lb, "_compat_llm", lambda s, k, m, mt, streaming=False: Breaks() if s.slug == "openrouter" else None)
    got = []
    with pytest.raises(lb.StreamInterrupted):
        for c in lb.stream_llm("s", "u", 10, "t"):
            got.append(c)
    assert got == ["part"]


def test_stream_with_nothing_available_raises_provider_unavailable(world):
    with pytest.raises(lb.ProviderUnavailable):
        list(lb.stream_llm("s", "u", 10, "t"))


def test_real_client_is_openai_compatible_with_base_url_and_max_tokens():
    llm = lb._compat_llm(spec("cerebras"), "k", "m", 77)
    assert str(llm.openai_api_base).startswith("https://api.cerebras.ai/v1")
    from langchain_core.messages import HumanMessage
    payload = llm._get_request_payload([HumanMessage(content="x")])
    assert payload["max_tokens"] == 77 and "max_completion_tokens" not in payload


def test_ai_providers_lists_names_and_countries_only(world, monkeypatch):
    from backend.controllers import platform_controller as pc
    monkeypatch.setattr(lb, "GROQ_KEYS", ["secret-groq"])
    monkeypatch.setattr(spec("mistral"), "keys", ["secret-mistral"])
    monkeypatch.setattr(spec("openrouter"), "keys", ["secret-or"])
    found = pc.ai_providers()
    assert [p["name"] for p in found] == ["Groq", "OpenRouter", "Mistral"]
    assert {p["name"]: p["country"] for p in found}["Mistral"] == "France"
    assert all(set(p) == {"name", "country"} for p in found)
    assert "secret" not in repr(found)


def test_second_batch_providers_are_table_entries_after_the_first_batch():
    slugs = [x.slug for x in lb.EXTRA_PROVIDERS]
    assert slugs[-5:] == ["cloudflare", "cohere", "huggingface", "zai", "modelscope"]
    assert slugs[:5] == ["openrouter", "cerebras", "mistral", "sambanova", "nvidia"]


def test_cloudflare_needs_account_id_and_builds_base_url(monkeypatch):
    monkeypatch.delenv("CLOUDFLARE_ACCOUNT_ID", raising=False)
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "t")
    make = lambda: lb._CompatProvider("cloudflare", "Cloudflare Workers AI", "United States", "https://x/accounts/acc/ai/v1",
                                      "CLOUDFLARE_API_TOKEN", 3, "CLOUDFLARE_MODELS", ["m"], requires_env="CLOUDFLARE_ACCOUNT_ID")
    assert not make().active()
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acc")
    assert make().active()


def test_base_url_override_and_hf_token_name(monkeypatch):
    monkeypatch.setenv("COHERE_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("HF_TOKEN", "h")
    c = lb._CompatProvider("cohere", "Cohere", "Canada", "https://d", "COHERE_API_KEY", 3, "COHERE_MODELS", ["m"])
    h = lb._CompatProvider("huggingface", "Hugging Face", "United States", "https://d", "HF_TOKEN", 3, "X_MODELS", ["m"])
    assert c.base_url == "https://example.test/v1" and h.keys == ["h"]


def test_new_batch_falls_back_in_order_and_is_listed(world, monkeypatch):
    from backend.controllers import platform_controller as pc
    b, calls = world
    for slug in ("zai", "modelscope"):
        monkeypatch.setattr(spec(slug), "keys", [slug + "-k"])
    b["zai"] = boom(); b["modelscope"] = lambda k, m: "ms"
    assert lb.call_llm("s", "u", 50, agent_name="t") == "ms"
    assert [c[0] for c in real(calls)][0] == "zai"
    assert [p["name"] for p in pc.ai_providers()] == ["Z.ai (Zhipu)", "ModelScope"]
