"""Model client factory — everything comes from environment variables (no secrets in code)."""
import os

from autogen_ext.models.openai import OpenAIChatCompletionClient

from .config import DEFAULT_BASE_URL, DEFAULT_MODEL


def build_model_client() -> OpenAIChatCompletionClient:
    api_key = os.environ.get("AVALAI_API_KEY")
    if not api_key:
        raise RuntimeError("AVALAI_API_KEY is not set. Export it (or put it in .env) before running.")
    extra = {}
    if os.environ.get("REASONING_EFFORT"):          # optional, reasoning-style models only
        extra["reasoning_effort"] = os.environ["REASONING_EFFORT"]
    return OpenAIChatCompletionClient(
        model=os.environ.get("MODEL_NAME") or os.environ.get("AVALAI_MODEL") or DEFAULT_MODEL,
        api_key=api_key,
        base_url=os.environ.get("AVALAI_BASE_URL", DEFAULT_BASE_URL),
        temperature=float(os.environ.get("TEMPERATURE", "0.8")),
        max_retries=5,
        timeout=float(os.environ.get("LLM_TIMEOUT", "180")),
        # Required for non-OpenAI model names behind an OpenAI-compatible endpoint; harmless otherwise.
        model_info={"vision": False, "function_calling": False, "json_output": False,
                    "structured_output": False, "family": "unknown"},
        **extra,
    )
