"""
AuditBot — Portable LLM Client
Supports: OpenRouter, Groq, 9Router
Switch via LLM_PROVIDER env var.
"""

import os
import time
import logging
from openai import OpenAI, RateLimitError
from auditbot.utils.model_catalog import DEFAULT_MODEL, resolve_model
from dotenv import load_dotenv

# Load .env from the auditbot directory with override=True so local .env takes precedence
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"), override=True)

# Import rate limiter (file-backed, thread-safe)
from auditbot.utils.rate_limiter import acquire as _rate_acquire, DailyLimitExceeded

logger = logging.getLogger("auditbot.llm_client")


def get_llm_client(provider_override: str | None = None, model_override: str | None = None) -> tuple[OpenAI, str]:
    """
    Return (client, model_name) berdasarkan LLM_PROVIDER dan model override env vars.
    Default: 9router / GH/deepseek-v4.1-flash
    """
    provider = (provider_override or os.getenv("LLM_PROVIDER", "9router")).strip().lower()
    timeout = int(os.getenv("LLM_TIMEOUT", "300"))
    logger.info(f"LLM Provider: {provider}, timeout={timeout}s")

    if provider == "groq":
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError("GROQ_API_KEY tidak ditemukan di .env! Set GROQ_API_KEY.")
        model = model_override or os.getenv("GROQ_MODEL", "llama3-8b-8192")
        client = OpenAI(
            base_url="https://api.groq.com/openai/v1",
            api_key=api_key,
            timeout=timeout
        )

    elif provider == "9router":
        api_key = os.getenv("9Router_API_KEY")
        if not api_key:
            raise RuntimeError(
                "9Router_API_KEY tidak ditemukan di .env!"
            )
        base_url = os.getenv("9Router_BASE_URL", "https://9router.ihxsan.web.id/v1").rstrip("/")
        requested_model = model_override or os.getenv("9Router_MODEL", os.getenv("ACTIVE_LLM_MODEL", DEFAULT_MODEL))
        model = resolve_model(requested_model)
        timeout_9r = int(os.getenv("LLM_TIMEOUT", "600"))
        # Use a generous timeout for the supported reasoning models.
        client = OpenAI(
            base_url=base_url,
            api_key=api_key,
            default_headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
            timeout=timeout_9r
        )

    elif provider == "omniroute":
        api_key = os.getenv("OMNIROUTE_API_KEY")
        if not api_key:
            raise RuntimeError("OMNIROUTE_API_KEY tidak ditemukan di .env!")
        base_url = os.getenv("OMNIROUTE_BASE_URL", "http://192.168.1.12:20129/v1").rstrip("/")
        model = model_override or os.getenv("OMNIROUTE_MODEL", os.getenv("ACTIVE_LLM_MODEL", "antigravity/gemini-3.5-flash-high"))
        client = OpenAI(
            base_url=base_url,
            api_key=api_key,
            timeout=timeout
        )

    else:  # openrouter
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise RuntimeError("OPENROUTER_API_KEY tidak ditemukan di .env!")
        model = model_override or os.getenv("OPENROUTER_MODEL", os.getenv("ACTIVE_LLM_MODEL", "google/gemma-4-31b-it:free"))
        client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=api_key,
            default_headers={
                "HTTP-Referer": "http://localhost:8501",
                "X-Title": "DB-Doctor Database Agent"
            },
            timeout=timeout
        )

    return client, model


def call_llm(
    system_prompt: str,
    user_content: str,
    temperature: float = 0.1,
    max_retries: int = 3,
    max_tokens: int = 8192,
    provider_override: str | None = None,
    model_override: str | None = None,
) -> str:
    """
    Single LLM call. Return raw string.
    Handles rate limit (429) with exponential backoff.
    Raise RuntimeError jika gagal setelah semua retry.

    Auto-clamps max_tokens if prompt would exceed model's context window.
    Per-provider context lengths (approximate, conservative):
      - 9router supported model catalog → safe default 262144
      - openrouter google/gemma-4-31b-it:free → 262144
      - groq llama3-8b-8192 → 8192 (literal)
    """
    client, model = get_llm_client(provider_override=provider_override, model_override=model_override)
    provider = (provider_override or os.getenv("LLM_PROVIDER", "9router")).strip().lower()

    # Estimate prompt tokens (rough: 1 token per 4 chars, conservative)
    input_chars = len(system_prompt) + len(user_content)
    estimated_input_tokens = input_chars // 3  # conservative ratio for English/code

    # Per-provider max context window
    provider_ctx = {
        "gemma-4-31b-it": 262144,
        "llama3-8b-8192": 8192,
    }
    context_window = 262144  # safe default
    for hint, ctx in provider_ctx.items():
        if hint in model:
            context_window = ctx
            break

    # Clamp max_tokens if prompt + max would overflow context window
    safety_margin = 256
    available_for_output = context_window - estimated_input_tokens - safety_margin
    if available_for_output < 256:
        available_for_output = 256  # minimum output budget
    effective_max_tokens = min(max_tokens, available_for_output)

    if effective_max_tokens != max_tokens:
        logger.warning(
            f"Clamping max_tokens {max_tokens} → {effective_max_tokens} "
            f"(estimated input ~{estimated_input_tokens}, context={context_window})"
        )

    logger.info(f"Calling LLM (model={model}, temp={temperature}, content_len={input_chars}, max_tokens={effective_max_tokens})")

    last_error = None
    for attempt in range(max_retries):
        # === Client-side rate gate (sebelum hit provider) ===
        try:
            _rate_acquire(provider=provider)
        except DailyLimitExceeded as e:
            logger.error(f"Daily rate limit reached: {e}")
            raise RuntimeError(f"LLM daily limit: {e}")

        try:
            # 9Router: enforce direct cloudflare endpoint or internal IP with User-Agent
            if provider == "9router":
                reasoning_effort = os.getenv("LLM_REASONING_EFFORT", "").strip().lower()
                if not reasoning_effort and model == "GH/gpt-6.2-sol":
                    reasoning_effort = "medium"
                create_kwargs = {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_content},
                    ],
                    "temperature": temperature,
                    "max_tokens": effective_max_tokens,
                    "stream": True,
                }
                if reasoning_effort in ("low", "medium", "high"):
                    create_kwargs["reasoning_effort"] = reasoning_effort
                response_stream = client.chat.completions.create(**create_kwargs)
                chunks = []
                for chunk in response_stream:
                    if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                        chunks.append(chunk.choices[0].delta.content)
                result = "".join(chunks)
            else:
                response = client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_content}
                    ],
                    temperature=temperature,
                    max_tokens=effective_max_tokens
                )

                if not response or not hasattr(response, "choices") or not response.choices:
                    logger.error(f"LLM returned invalid response structure. Response: {response}")
                    raise RuntimeError("LLM returned response with no choices.")

                choice = response.choices[0]
                if choice is None or not hasattr(choice, "message") or choice.message is None:
                    logger.error(f"LLM choice or message is None. Choice: {choice}")
                    raise RuntimeError("LLM choice or message is None.")

                result = choice.message.content

            if not result:
                logger.error(f"LLM returned empty content.")
                raise RuntimeError("LLM mengembalikan response kosong.")

            logger.info(f"LLM response received (len={len(result)})")
            return result

        except RateLimitError as e:
            wait_time = 10 * (2 ** attempt)  # 10s, 20s, 40s
            logger.warning(f"Rate limited (429). Waiting {wait_time}s before retry {attempt + 1}/{max_retries}...")
            time.sleep(wait_time)
            last_error = e

        except Exception as e:
            logger.error(f"LLM call failed: {type(e).__name__}: {e}")
            raise RuntimeError(f"LLM call gagal ({type(e).__name__}): {e}")

    logger.error(f"LLM call failed after {max_retries} retries due to rate limiting")
    raise RuntimeError(f"LLM call gagal setelah {max_retries} retry (rate limited): {last_error}")

