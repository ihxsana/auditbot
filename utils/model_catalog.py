"""Canonical 9Router model catalog for DB-Doctor.

The UI and runtime fallbacks import this module so the selectable model IDs stay
identical across Streamlit, CLI runs, and tests.
"""

from __future__ import annotations

LLM_PROVIDER = "9router"

# Keep this tuple ordered: the first entry is the default shown by the UI.
SUPPORTED_MODELS: tuple[str, ...] = (
    "GH/deepseek-v4.1-flash",
    "GH/gpt-6.2-sol",
    "GH/claude-opus-5.5",
)

DEFAULT_MODEL = SUPPORTED_MODELS[0]

# Streamlit preserves dict insertion order. The labels intentionally equal the
# provider model IDs so the selected value is unambiguous in the interface.
MODEL_OPTIONS: dict[str, tuple[str, str]] = {
    model_id: (LLM_PROVIDER, model_id) for model_id in SUPPORTED_MODELS
}


def resolve_model(requested_model: str | None) -> str:
    """Return a supported model ID, falling back when an old value is present.

    This prevents a stale ``9Router_MODEL`` or ``ACTIVE_LLM_MODEL`` value from
    bypassing the three-model catalog after an update.
    """
    if requested_model in SUPPORTED_MODELS:
        return requested_model
    return DEFAULT_MODEL


__all__ = [
    "DEFAULT_MODEL",
    "LLM_PROVIDER",
    "MODEL_OPTIONS",
    "SUPPORTED_MODELS",
    "resolve_model",
]
