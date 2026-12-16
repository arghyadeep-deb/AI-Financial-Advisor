import os
import random
from typing import Generator
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai.chat_models.base import BaseChatOpenAI   # OpenAI-compatible endpoints via base_url
from langchain_core.messages import SystemMessage, HumanMessage
from backend.core.telemetry import traceable

load_dotenv()

# ─── Tracing ─────────────────────────────────────────────────────────────────
# Raw prompt/response tracing is never enabled here. backend.core.telemetry
# forces payload-hiding flags and exports metadata only when explicitly
# opted in (TELEMETRY_EXPORT_ENABLED=true plus an API key).
import time
import backend.core.telemetry  # noqa: F401  (configures environment on import)
from backend.core.config import config as _cfg

LANGSMITH_ENABLED = backend.core.telemetry.export_enabled()


class ProviderUnavailable(Exception):
    """All configured providers failed (or none are configured)."""


class StreamInterrupted(Exception):
    """A stream failed after some text was already delivered."""


# ─── Load API Keys ────────────────────────────────────────────────────────────

GROQ_KEYS = [k for k in [
    os.getenv("GROQ_API_KEY"),      # plain name, as Groq's own docs and most hosts use it
    os.getenv("GROQ_API_KEY_1"),
    os.getenv("GROQ_API_KEY_2"),
    os.getenv("GROQ_API_KEY_3"),
    os.getenv("GROQ_API_KEY_4"),
] if k]

GOOGLE_KEYS = [k for k in [
    os.getenv("GOOGLE_API_KEY_1"),
    os.getenv("GOOGLE_API_KEY_2"),
    os.getenv("GOOGLE_API_KEY_3"),
    os.getenv("GOOGLE_API_KEY_4"),
] if k]

# Groq retired llama-3.3-70b-versatile and llama-3.1-8b-instant on 16 Aug 2026
# (console.groq.com/docs/deprecations); calls to them return 404 model_not_found.
# GROQ_MODELS (comma-separated) overrides this list without a code change when
# Groq retires the next ones.
DEFAULT_GROQ_MODELS = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
]
GROQ_MODELS = [m.strip() for m in os.getenv("GROQ_MODELS", "").split(",") if m.strip()] or DEFAULT_GROQ_MODELS

# gpt-oss models think before answering, and that thinking counts toward the
# output-token limit. Keep it short and give it room so the answer is not cut.
REASONING_TOKEN_HEADROOM = 1024

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "").strip() or "gemini-2.5-flash"


def _groq_options(model: str, max_tokens: int) -> dict:
    """Per-model options for ChatGroq: reasoning models get low effort and token headroom."""
    if model.startswith("openai/gpt-oss"):
        return {"max_tokens": max_tokens + REASONING_TOKEN_HEADROOM, "reasoning_effort": "low"}
    return {"max_tokens": max_tokens}

DISABLED_GROQ_MODELS = set()


def _is_request_too_large_error(err: str) -> bool:
    # Groq answers HTTP 413 when prompt + reply budget pass the per-minute token limit.
    return "413" in err or "too large" in err or "request_too_large" in err


def _is_rate_limit_error(err: str) -> bool:
    return "rate" in err or "limit" in err or "quota" in err


def _is_invalid_key_error(err: str) -> bool:
    return "auth" in err or "key" in err or "invalid" in err


def _is_unavailable_model_error(err: str) -> bool:
    markers = [
        "decommissioned",
        "model_not_found",
        "does not exist",
        "unsupported",
        "not found",
    ]
    return any(marker in err for marker in markers)

if not GROQ_KEYS:
    print("[LLM] ⚠️  No Groq keys found in .env")
if not GOOGLE_KEYS:
    print("[LLM] ⚠️  No Google keys found in .env")


# ─── Groq Call ────────────────────────────────────────────────────────────────

@traceable(
    run_type = "llm",
    name     = "groq_call",
    tags     = ["groq", "primary_provider"]
)
def _call_groq(
    system_prompt: str,
    user_message:  str,
    max_tokens:    int,
    agent_name:    str = "unknown"
) -> str:
    """
    Call Groq API with key and model rotation.

    @traceable logs this as a CHILD trace under call_llm in LangSmith.
    Shows: model used, full prompt, response, latency, tokens.

    Rotates through:
    - 4 API keys (random order to distribute load)
    - 3 models (llama 70b → llama 3.1 → mixtral)
    """

    keys = GROQ_KEYS.copy()
    random.shuffle(keys)

    # Keep chat responsiveness high by limiting retries in conversational flow.
    if agent_name == "chat_agent":
        keys = keys[:2]

    deadline = time.monotonic() + _cfg.LLM_TIMEOUT_SECONDS * _cfg.LLM_MAX_ATTEMPTS
    attempts = 0
    for key in keys:
        for model in GROQ_MODELS:
            if model in DISABLED_GROQ_MODELS:
                continue
            if attempts >= _cfg.LLM_MAX_ATTEMPTS or time.monotonic() > deadline:
                raise ProviderUnavailable("Groq attempts exhausted")
            attempts += 1
            try:
                llm = ChatGroq(
                    api_key     = key,
                    model       = model,
                    temperature = 0.3,
                    timeout     = _cfg.LLM_TIMEOUT_SECONDS,
                    max_retries = 0,
                    **_groq_options(model, max_tokens),
                )
                messages = [
                    SystemMessage(content=system_prompt),
                    HumanMessage(content=user_message)
                ]
                response = llm.invoke(messages)
                print(f"[LLM] Groq/{model} ok -> {agent_name}")
                return response.content

            except Exception as e:
                err = str(e).lower()
                # A retired model's 404 also says "invalid_request_error", so check it
                # before the key check or the model is never skipped.
                if _is_unavailable_model_error(err):
                    DISABLED_GROQ_MODELS.add(model)
                    print(f"[LLM] Groq model unavailable {model} — skipping from now on")
                    continue
                elif _is_request_too_large_error(err):
                    print(f"[LLM] Groq request too large for {model} ({agent_name}) — trying next...")
                    continue
                elif _is_rate_limit_error(err):
                    print(f"[LLM] Groq rate limit on {model} — trying next...")
                    continue
                elif _is_invalid_key_error(err):
                    print(f"[LLM] Groq invalid key — trying next key...")
                    break
                else:
                    print(f"[LLM] Groq error on {model}: {e}")
                    continue

    raise ProviderUnavailable("All Groq keys and models exhausted")


# ─── Gemini Call ──────────────────────────────────────────────────────────────

@traceable(
    run_type = "llm",
    name     = "gemini_call",
    tags     = ["gemini", "fallback_provider"]
)
def _call_gemini(
    system_prompt: str,
    user_message:  str,
    max_tokens:    int,
    agent_name:    str = "unknown"
) -> str:
    """
    Call Gemini API with key rotation.

    @traceable logs this as a CHILD trace under call_llm in LangSmith.
    Used as fallback when all Groq keys fail.
    """

    keys = GOOGLE_KEYS.copy()
    random.shuffle(keys)

    if agent_name == "chat_agent":
        keys = keys[:2]

    attempts = 0
    for key in keys:
        if attempts >= _cfg.LLM_MAX_ATTEMPTS:
            break
        attempts += 1
        try:
            llm = ChatGoogleGenerativeAI(
                google_api_key    = key,
                model             = GEMINI_MODEL,
                max_output_tokens = max_tokens,
                temperature       = 0.3,
                timeout           = _cfg.LLM_TIMEOUT_SECONDS,
                max_retries       = 0,
            )
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_message)
            ]
            response = llm.invoke(messages)
            print(f"[LLM] Gemini ok -> {agent_name}")
            return response.content

        except Exception as e:
            err = str(e).lower()
            if _is_rate_limit_error(err):
                print(f"[LLM] Gemini quota exceeded — trying next key...")
                continue
            elif _is_invalid_key_error(err):
                print(f"[LLM] Gemini invalid key — trying next key...")
                continue
            else:
                print(f"[LLM] Gemini error: {e} — trying next key...")
                continue

    raise ProviderUnavailable("All Gemini keys exhausted")


# ─── Optional OpenAI-compatible providers (free tiers) ───────────────────────
# One table, one helper. Each provider is used only when at least one of its key
# env vars is set, and always AFTER Groq and Gemini. Keys: NAME, NAME_1.._N.
# Default model ids were NOT verified against the live providers from the build
# environment; override with the <NAME>_MODELS env var (comma-separated) without
# a code change when a provider renames or retires a model.

def _env_keys(base: str, count: int) -> list:
    names = [base] + [f"{base}_{i}" for i in range(1, count + 1)]
    out = []
    for name in names:
        value = (os.getenv(name) or "").strip()
        if value and value not in out:
            out.append(value)
    return out


class _CompatProvider:
    def __init__(self, slug, name, country, base_url, key_env, key_count, models_env, default_models,
                 requires_env=None):
        self.slug = slug
        self.name = name
        self.country = country
        # <SLUG>_BASE_URL overrides the endpoint without a code change.
        self.base_url = (os.getenv(f"{slug.upper()}_BASE_URL") or "").strip() or base_url
        self.keys = _env_keys(key_env, key_count)
        if requires_env and not (os.getenv(requires_env) or "").strip():
            self.keys = []          # e.g. Cloudflare needs an account id as well as a token
        listed = [m.strip() for m in os.getenv(models_env, "").split(",") if m.strip()]
        self.models = listed or list(default_models)
        self.disabled_models = set()   # retired / unknown model ids, for the life of the process
        self.disabled_keys = set()     # keys the provider rejected as invalid, for the life of the process

    def usable_keys(self) -> list:
        return [k for k in self.keys if k not in self.disabled_keys]

    def usable_models(self) -> list:
        return [m for m in self.models if m not in self.disabled_models]

    def active(self) -> bool:
        return bool(self.usable_keys() and self.usable_models())


EXTRA_PROVIDERS = [
    _CompatProvider("openrouter", "OpenRouter", "United States", "https://openrouter.ai/api/v1",
                    "OPENROUTER_API_KEY", 3, "OPENROUTER_MODELS",
                    ["openai/gpt-oss-120b:free", "meta-llama/llama-3.3-70b-instruct:free"]),
    _CompatProvider("cerebras", "Cerebras", "United States", "https://api.cerebras.ai/v1",
                    "CEREBRAS_API_KEY", 3, "CEREBRAS_MODELS",
                    ["gpt-oss-120b", "llama3.1-8b"]),
    _CompatProvider("mistral", "Mistral", "France", "https://api.mistral.ai/v1",
                    "MISTRAL_API_KEY", 3, "MISTRAL_MODELS",
                    ["mistral-small-latest", "open-mistral-nemo"]),
    _CompatProvider("sambanova", "SambaNova", "United States", "https://api.sambanova.ai/v1",
                    "SAMBANOVA_API_KEY", 3, "SAMBANOVA_MODELS",
                    ["Meta-Llama-3.3-70B-Instruct", "Meta-Llama-3.1-8B-Instruct"]),
    _CompatProvider("nvidia", "NVIDIA NIM", "United States", "https://integrate.api.nvidia.com/v1",
                    "NVIDIA_API_KEY", 3, "NVIDIA_MODELS",
                    ["meta/llama-3.3-70b-instruct", "meta/llama-3.1-8b-instruct"]),
    # Endpoint URLs below come from memory of each provider's docs and were not checked live.
    _CompatProvider("cloudflare", "Cloudflare Workers AI", "United States",
                    "https://api.cloudflare.com/client/v4/accounts/"
                    + (os.getenv("CLOUDFLARE_ACCOUNT_ID") or "").strip() + "/ai/v1",
                    "CLOUDFLARE_API_TOKEN", 3, "CLOUDFLARE_MODELS",
                    ["@cf/openai/gpt-oss-120b", "@cf/meta/llama-3.3-70b-instruct-fp8-fast"],
                    requires_env="CLOUDFLARE_ACCOUNT_ID"),
    _CompatProvider("cohere", "Cohere", "Canada", "https://api.cohere.ai/compatibility/v1",
                    "COHERE_API_KEY", 3, "COHERE_MODELS",
                    ["command-a-03-2025", "command-r-08-2024"]),
    _CompatProvider("huggingface", "Hugging Face", "United States", "https://router.huggingface.co/v1",
                    "HF_TOKEN", 3, "HUGGINGFACE_MODELS",
                    ["openai/gpt-oss-120b", "meta-llama/Llama-3.3-70B-Instruct"]),
    _CompatProvider("zai", "Z.ai (Zhipu)", "China", "https://api.z.ai/api/paas/v4",
                    "ZAI_API_KEY", 3, "ZAI_MODELS",
                    ["glm-4.5-flash", "glm-4.7-flash"]),
    _CompatProvider("modelscope", "ModelScope", "China", "https://api-inference.modelscope.cn/v1",
                    "MODELSCOPE_API_KEY", 3, "MODELSCOPE_MODELS",
                    ["Qwen/Qwen3-235B-A22B-Instruct-2507", "deepseek-ai/DeepSeek-V3.1"]),
]


def _compat_llm(spec: _CompatProvider, key: str, model: str, max_tokens: int, streaming: bool = False):
    # BaseChatOpenAI (not ChatOpenAI) so the request carries max_tokens, which every
    # OpenAI-compatible host accepts, instead of OpenAI-only max_completion_tokens.
    return BaseChatOpenAI(api_key=key, base_url=spec.base_url, model=model, temperature=0.3,
                          max_tokens=max_tokens, timeout=_cfg.LLM_TIMEOUT_SECONDS, max_retries=0,
                          streaming=streaming)


def _is_hard_auth_error(err: str) -> bool:
    return any(m in err for m in ("401", "unauthorized", "invalid api key", "incorrect api key",
                                  "invalid_api_key", "authentication"))


def _handle_compat_error(spec: _CompatProvider, key: str, model: str, exc: Exception) -> str:
    """Classify a failed call, disable what is permanently bad, and say how to move on:
    "next_model" or "next_key". Never logs the error text (it can echo request data)."""
    err = str(exc).lower()
    if _is_hard_auth_error(err):
        spec.disabled_keys.add(key)
        print(f"[LLM] {spec.name} key rejected - skipping from now on")
        return "next_key"
    if _is_unavailable_model_error(err) or "no endpoints found" in err:
        spec.disabled_models.add(model)
        print(f"[LLM] {spec.name} model unavailable {model} - skipping from now on")
        return "next_model"
    if _is_request_too_large_error(err):
        print(f"[LLM] {spec.name} request too large for {model} - trying next...")
        return "next_model"
    if _is_rate_limit_error(err):
        print(f"[LLM] {spec.name} rate limit on {model} - trying next...")
        return "next_model"
    if _is_invalid_key_error(err):
        print(f"[LLM] {spec.name} invalid key - trying next key...")
        return "next_key"
    print(f"[LLM] {spec.name} error on {model}: {type(exc).__name__}")
    return "next_model"


@traceable(run_type="llm", name="openai_compat_call", tags=["fallback_provider"])
def _call_compat(spec: _CompatProvider, system_prompt: str, user_message: str,
                 max_tokens: int, agent_name: str = "unknown") -> str:
    """One OpenAI-compatible provider: random key order, key then model rotation, same
    attempt/timeout limits as Groq."""
    keys = spec.usable_keys()
    random.shuffle(keys)
    if agent_name == "chat_agent":
        keys = keys[:2]
    messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_message)]
    deadline = time.monotonic() + _cfg.LLM_TIMEOUT_SECONDS * _cfg.LLM_MAX_ATTEMPTS
    attempts = 0
    for key in keys:
        for model in spec.usable_models():
            if key in spec.disabled_keys:
                break
            if attempts >= _cfg.LLM_MAX_ATTEMPTS or time.monotonic() > deadline:
                raise ProviderUnavailable(f"{spec.name} attempts exhausted")
            attempts += 1
            try:
                content = _compat_llm(spec, key, model, max_tokens).invoke(messages).content
                if isinstance(content, str) and content.strip():
                    print(f"[LLM] {spec.name}/{model} ok -> {agent_name}")
                    return content
                print(f"[LLM] {spec.name}/{model} returned no text - trying next...")
            except Exception as e:
                if _handle_compat_error(spec, key, model, e) == "next_key":
                    break
    raise ProviderUnavailable(f"All {spec.name} keys and models exhausted")


# ─── Main LLM Router ─────────────────────────────────────────────────────────

@traceable(
    run_type = "chain",
    name     = "call_llm",
    tags     = ["router", "main_brain"]
)
def call_llm(
    system_prompt: str,
    user_message:  str,
    max_tokens:    int = 2000,
    agent_name:    str = "unknown_agent"
) -> str:
    """
    Smart LLM router with automatic fallback.

    LangSmith trace tree per call:
        call_llm (parent — run_type: chain)
        └── groq_call (child — run_type: llm)    ← if Groq succeeds
         OR
        └── gemini_call (child — run_type: llm)  ← if Groq fails

    Priority:
    1. Groq (fastest, free, 4 keys rotating across 3 models)
    2. Gemini (free fallback, 4 keys rotating)
    3. Optional OpenAI-compatible free tiers, only when their key is set:
       OpenRouter, Cerebras, Mistral, SambaNova, NVIDIA NIM (see EXTRA_PROVIDERS)

    Both are @traceable so LangSmith shows every call with:
    - Full system prompt
    - Full user message
    - Full response
    - Latency in ms
    - Token count
    - Which model was used
    - Which agent called it
    """

    # ── Try Groq first ────────────────────────────────────────────────────
    if GROQ_KEYS:
        try:
            return _call_groq(
                system_prompt = system_prompt,
                user_message  = user_message,
                max_tokens    = max_tokens,
                agent_name    = agent_name
            )
        except Exception as e:
            print(f"[LLM] ⚠️  Groq failed for {agent_name}: {e}")
            print(f"[LLM] Switching to Gemini...")

    # ── Fallback to Gemini ────────────────────────────────────────────────
    if GOOGLE_KEYS:
        try:
            return _call_gemini(
                system_prompt = system_prompt,
                user_message  = user_message,
                max_tokens    = max_tokens,
                agent_name    = agent_name
            )
        except Exception as e:
            print(f"[LLM] ⚠️  Gemini also failed for {agent_name}: {e}")

    # ── Optional OpenAI-compatible providers, in table order ───────────────
    extras_deadline = time.monotonic() + _cfg.LLM_TIMEOUT_SECONDS * _cfg.LLM_MAX_ATTEMPTS * 2
    for spec in EXTRA_PROVIDERS:
        if not spec.active():
            continue
        if time.monotonic() > extras_deadline:
            break
        try:
            return _call_compat(spec, system_prompt, user_message, max_tokens, agent_name)
        except Exception as e:
            print(f"[LLM] ⚠️  {spec.name} failed for {agent_name}: {type(e).__name__}")

    raise ProviderUnavailable(f"All providers failed for agent: {agent_name}")


# ─── Streaming LLM ───────────────────────────────────────────────────────────

def stream_llm(
    system_prompt: str,
    user_message:  str,
    max_tokens:    int = 600,
    agent_name:    str = "chat_agent"
) -> Generator[str, None, None]:
    """
    Stream an LLM response chunk by chunk.

    Failover to another provider happens ONLY before the first chunk was
    delivered, so the client never sees duplicated or spliced text.  When no
    provider can start a stream ``ProviderUnavailable`` is raised and the
    caller renders a deterministic fallback; if a stream breaks after text was
    delivered ``StreamInterrupted`` is raised.  No financial advice is ever
    synthesised here.
    """
    messages = [SystemMessage(content=system_prompt), HumanMessage(content=user_message)]
    delivered = False
    attempts = 0
    deadline = time.monotonic() + _cfg.LLM_TIMEOUT_SECONDS * _cfg.LLM_MAX_ATTEMPTS * 2

    def _providers():
        if GROQ_KEYS:
            keys = GROQ_KEYS.copy()
            random.shuffle(keys)
            for key in keys:
                for model in GROQ_MODELS:
                    if model not in DISABLED_GROQ_MODELS:
                        yield "groq", key, model
        if GOOGLE_KEYS:
            keys = GOOGLE_KEYS.copy()
            random.shuffle(keys)
            for key in keys:
                yield "gemini", key, GEMINI_MODEL
        for spec in EXTRA_PROVIDERS:
            keys = spec.usable_keys()
            random.shuffle(keys)
            for key in keys:
                for model in list(spec.models):
                    if key not in spec.disabled_keys and model not in spec.disabled_models:
                        yield spec.slug, key, model

    compat = {spec.slug: spec for spec in EXTRA_PROVIDERS}
    per_provider = {}       # bounded budget per provider so failover stays reachable
    extras_deadline = None  # extras get their own time budget, started when they are first reached
    for provider, key, model in _providers():
        if provider in compat and extras_deadline is None:
            extras_deadline = time.monotonic() + _cfg.LLM_TIMEOUT_SECONDS * _cfg.LLM_MAX_ATTEMPTS * 2
        limit = extras_deadline if provider in compat else deadline
        if per_provider.get(provider, 0) >= _cfg.LLM_MAX_ATTEMPTS or time.monotonic() > limit:
            continue
        per_provider[provider] = per_provider.get(provider, 0) + 1
        attempts += 1
        try:
            if provider == "groq":
                llm = ChatGroq(api_key=key, model=model, temperature=0.3, streaming=True,
                               timeout=_cfg.LLM_TIMEOUT_SECONDS, max_retries=0,
                               **_groq_options(model, max_tokens))
            elif provider in compat:
                llm = _compat_llm(compat[provider], key, model, max_tokens, streaming=True)
            else:
                llm = ChatGoogleGenerativeAI(google_api_key=key, model=model, max_output_tokens=max_tokens,
                                             temperature=0.3, streaming=True,
                                             timeout=_cfg.LLM_TIMEOUT_SECONDS, max_retries=0)
            for chunk in llm.stream(messages):
                if chunk.content:
                    delivered = True
                    yield chunk.content
            if delivered:
                return
            raise RuntimeError("empty stream")      # nothing delivered: treat as a failed start
        except Exception as e:
            if delivered:
                raise StreamInterrupted(type(e).__name__) from None
            err = str(e).lower()
            if provider == "groq" and _is_unavailable_model_error(err):
                DISABLED_GROQ_MODELS.add(model)
            elif provider in compat:
                _handle_compat_error(compat[provider], key, model, e)
            print(f"[LLM] {provider}/{model} could not start a stream for {agent_name}: {type(e).__name__}")
            continue            # nothing delivered yet: safe to try the next provider

    raise ProviderUnavailable(f"No provider could start a stream for {agent_name}")


# ─── LLM with History ─────────────────────────────────────────────────────────

@traceable(
    run_type = "chain",
    name     = "call_llm_with_history",
    tags     = ["router", "chat_history"]
)
def call_llm_with_history(
    system_prompt: str,
    messages:      list,
    max_tokens:    int = 2000,
    agent_name:    str = "chat_agent"
) -> str:
    """
    Call LLM with full conversation history.

    Flattens history list into a single user message
    and routes through the standard call_llm router.

    @traceable logs this as a separate chain in LangSmith
    with the full history visible in the trace.
    """

    history_text = ""
    for msg in messages:
        role         = msg.get("role", "user").upper()
        content      = msg.get("content", "")
        history_text += f"{role}: {content}\n\n"

    combined = (
        f"Conversation History:\n"
        f"{history_text}\n"
        f"Respond to the last user message."
    )

    return call_llm(
        system_prompt = system_prompt,
        user_message  = combined,
        max_tokens    = max_tokens,
        agent_name    = agent_name
    )