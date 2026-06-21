"""
AuditBot — Portable LLM Client
Supports: OpenRouter, Groq, 9Router
Switch via LLM_PROVIDER env var.
"""

import os
import time
import logging
from openai import OpenAI, RateLimitError
from dotenv import load_dotenv

# Load .env from the auditbot directory
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))

# Import rate limiter (file-backed, thread-safe)
from auditbot.utils.rate_limiter import acquire as _rate_acquire, DailyLimitExceeded

logger = logging.getLogger("auditbot.llm_client")


def get_llm_client() -> tuple[OpenAI, str]:
    """
    Return (client, model_name) berdasarkan LLM_PROVIDER env var.
    Default: openrouter
    """
    provider = os.getenv("LLM_PROVIDER", "openrouter")
    logger.info(f"LLM Provider: {provider}")

    if provider == "groq":
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise RuntimeError("GROQ_API_KEY tidak ditemukan di .env! Set LLM_PROVIDER dan GROQ_API_KEY.")
        model = os.getenv("GROQ_MODEL", "llama3-8b-8192")
        logger.info(f"Groq model: {model}")
        client = OpenAI(
            base_url="https://api.groq.com/openai/v1",
            api_key=api_key
        )

    elif provider == "9router":
        # 9Router = local OpenAI-compatible proxy (default di 192.168.1.12:20128 LAN gateway)
        api_key = os.getenv("9Router_API_KEY")
        if not api_key:
            raise RuntimeError(
                "9Router_API_KEY tidak ditemukan di .env! "
                "Set LLM_PROVIDER=9router dan 9Router_API_KEY (plus 9Router_BASE_URL opsional)."
            )
        base_url = os.getenv("9Router_BASE_URL", "http://192.168.1.12:20128/v1").rstrip("/")
        model = os.getenv("9Router_MODEL", "cx/gpt-5.5")
        logger.info(f"9Router model: {model} (base_url={base_url})")
        client = OpenAI(
            base_url=base_url,
            api_key=api_key
        )

    else:  # openrouter (default untuk dev Windows)
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise RuntimeError("OPENROUTER_API_KEY tidak ditemukan di .env! Set LLM_PROVIDER dan OPENROUTER_API_KEY.")
        model = os.getenv("OPENROUTER_MODEL", "meta-llama/llama-3.1-8b-instruct:free")
        logger.info(f"OpenRouter model: {model}")
        client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=api_key,
            default_headers={
                "HTTP-Referer": "http://localhost:8501",
                "X-Title": "DB-Doctor Database Agent"
            }
        )

    return client, model


def call_llm(system_prompt: str, user_content: str, temperature: float = 0.1, max_retries: int = 3, max_tokens: int = 8192) -> str:
    """
    Single LLM call. Return raw string.
    Handles rate limit (429) with exponential backoff.
    Raise RuntimeError jika gagal setelah semua retry.

    Auto-clamps max_tokens if prompt would exceed model's context window.
    Per-provider context lengths (approximate, conservative):
      - openrouter google/gemma-4-31b-it:free → 262144
      - 9router cx/gpt-5.5 → 256000
      - groq llama3-8b-8192 → 8192 (literal)
    """
    client, model = get_llm_client()
    provider = os.getenv("LLM_PROVIDER", "openrouter")

    # Estimate prompt tokens (rough: 1 token per 4 chars, conservative)
    input_chars = len(system_prompt) + len(user_content)
    estimated_input_tokens = input_chars // 3  # conservative ratio for English/code

    # Per-provider max context window
    provider_ctx = {
        "gemma-4-31b-it": 262144,
        "cx/gpt-5.5": 256000,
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
                logger.error(f"LLM returned empty content. Full response: {response}")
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

