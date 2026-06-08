"""
AuditBot — Portable LLM Client
Supports: OpenRouter, Groq
Switch via LLM_PROVIDER env var.
"""

import os
import time
import logging
from openai import OpenAI, RateLimitError
from dotenv import load_dotenv

# Load .env from the auditbot directory
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))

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


def call_llm(system_prompt: str, user_content: str, temperature: float = 0.1, max_retries: int = 3) -> str:
    """
    Single LLM call. Return raw string.
    Handles rate limit (429) with exponential backoff.
    Raise RuntimeError jika gagal setelah semua retry.
    """
    client, model = get_llm_client()

    logger.info(f"Calling LLM (model={model}, temp={temperature}, content_len={len(user_content)})")

    last_error = None
    for attempt in range(max_retries):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content}
                ],
                temperature=temperature,
                max_tokens=8192
            )

            result = response.choices[0].message.content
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

