import os
import re
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from groq import APIConnectionError, APIStatusError, APITimeoutError, RateLimitError
from langchain_groq import ChatGroq
from pydantic import BaseModel


# Find project root directory
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Locate .env file
ENV_FILE = PROJECT_ROOT / ".env"

# Load environment variables
load_dotenv(dotenv_path=ENV_FILE)

# Get Groq API key
api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("GROQ_API_KEY not found in .env file")


# Ordered list of active Groq chat models available on the account.
# On 429 rate-limit or transient errors, calls automatically fall back.
MODEL_CANDIDATES: tuple[str, ...] = (
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
    "qwen/qwen3.8-27b",
)

# Models confirmed by langchain-groq to support strict constrained JSON Schema.
STRICT_JSON_SCHEMA_MODELS = frozenset({
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
})

MAX_FALLBACK_ROUNDS = 2
MAX_RETRY_WAIT_SECONDS = 12.0
DEFAULT_RETRY_WAIT_SECONDS = 5.0


def _build_chat_model(model_name: str, *, max_retries: int = 0) -> ChatGroq:
    """Construct a ChatGroq client for a specific model."""
    return ChatGroq(
        model=model_name,
        api_key=api_key,
        temperature=0,
        max_retries=max_retries,
        timeout=30,
    )


# Primary Groq LLM kept exported for backwards compatibility.
llm = _build_chat_model(MODEL_CANDIDATES[0], max_retries=0)

# Pre-initialized fallback model pool (max_retries=0 so 429s fail over fast).
FALLBACK_LLMS: list[tuple[str, ChatGroq]] = [
    (MODEL_CANDIDATES[0], llm),
    *[(name, _build_chat_model(name, max_retries=0)) for name in MODEL_CANDIDATES[1:]],
]


def is_rate_limit_error(error: Exception) -> bool:
    """Return True when an exception indicates a 429 rate-limit error."""
    if isinstance(error, RateLimitError):
        return True
    status_code = getattr(error, "status_code", None)
    if status_code == 429:
        return True
    message = str(error).lower()
    return (
        "rate_limit_exceeded" in message
        or "rate limit reached" in message
        or "error code: 429" in message
    )


def is_fallback_worthy_error(error: Exception) -> bool:
    """Return True for errors where trying another Groq model may succeed."""
    if is_rate_limit_error(error):
        return True
    if isinstance(error, (APITimeoutError, APIConnectionError, TimeoutError)):
        return True
    if isinstance(error, APIStatusError):
        status_code = getattr(error, "status_code", None)
        if status_code in {408, 429, 500, 502, 503, 504}:
            return True
    message = str(error).lower()
    return any(
        hint in message
        for hint in (
            "over capacity",
            "service unavailable",
            "model_decommissioned",
            "timed out",
        )
    )


def _extract_retry_wait_seconds(error_messages: list[str]) -> float:
    """Parse 'try again in Xs' hints from Groq 429 responses (bounded)."""
    waits: list[float] = []
    for text in error_messages:
        match = re.search(r"try again in\s+(\d+(?:\.\d+)?)\s*(ms|s)", text, re.I)
        if not match:
            continue
        amount = float(match.group(1))
        unit = match.group(2).lower()
        seconds = amount / 1000.0 if unit == "ms" else amount
        waits.append(seconds)

    if not waits:
        return DEFAULT_RETRY_WAIT_SECONDS

    return min(MAX_RETRY_WAIT_SECONDS, max(1.0, min(waits) + 0.5))


def _as_dict(value: Any) -> dict:
    """Convert Pydantic or dictionary output to a plain Python dict."""
    if isinstance(value, dict):
        return value
    if hasattr(value, "model_dump"):
        return value.model_dump()
    raise TypeError(f"Unexpected structured output type: {type(value).__name__}")


def invoke_llm(messages: Any, label: str = "LLM call") -> Any:
    """Invoke Groq chat models with automatic fallback across MODEL_CANDIDATES."""
    all_errors: list[str] = []

    for round_num in range(1, MAX_FALLBACK_ROUNDS + 1):
        round_rate_limited: list[str] = []

        for model_name, client in FALLBACK_LLMS:
            try:
                response = client.invoke(messages)
                if round_num > 1 or model_name != MODEL_CANDIDATES[0]:
                    print(f"[LLM] {label}: succeeded using fallback model '{model_name}' (round {round_num}).")
                return response

            except Exception as error:
                detail = f"{model_name}: {type(error).__name__}: {str(error)[:400]}"
                all_errors.append(detail)

                if is_rate_limit_error(error):
                    round_rate_limited.append(str(error))
                    print(f"[LLM] {label}: '{model_name}' hit 429 rate limit; trying next model...")
                    continue

                if is_fallback_worthy_error(error):
                    print(f"[LLM] {label}: '{model_name}' failed ({type(error).__name__}); trying next model...")
                    continue

                # Non-transient error (e.g., invalid input/auth) — don't mask it.
                raise

        if round_num < MAX_FALLBACK_ROUNDS and round_rate_limited:
            wait_seconds = _extract_retry_wait_seconds(round_rate_limited)
            print(
                f"[LLM] {label}: all models hit rate limit in round {round_num}; "
                f"waiting {wait_seconds:.1f}s before retrying..."
            )
            time.sleep(wait_seconds)
        else:
            break

    raise RuntimeError(
        f"{label} failed across all Groq models. " + " | ".join(all_errors[-len(FALLBACK_LLMS):])
    )


def _methods_for_model(model_name: str) -> list[tuple[str, dict[str, Any]]]:
    """Select structured-output method order based on model capability."""
    if model_name in STRICT_JSON_SCHEMA_MODELS:
        return [
            ("json_schema", {"strict": True}),
            ("function_calling", {}),
        ]
    return [
        ("function_calling", {}),
        ("json_schema", {}),
    ]


def invoke_structured_llm(
    schema: type[BaseModel],
    messages: list,
    label: str = "Structured call",
) -> dict:
    """Run structured output with method fallback and multi-model Groq 429 fallback.

    If a model returns a 429 rate limit, skip its remaining structured-output
    methods and fail over immediately to the next model.
    """
    all_errors: list[str] = []

    for round_num in range(1, MAX_FALLBACK_ROUNDS + 1):
        round_rate_limited: list[str] = []

        for model_name, client in FALLBACK_LLMS:
            for method, options in _methods_for_model(model_name):
                try:
                    structured_llm = client.with_structured_output(
                        schema,
                        method=method,
                        **options,
                    )
                    result = structured_llm.invoke(messages)
                    print(
                        f"[LLM] {label}: succeeded using '{model_name}' "
                        f"({method}, round {round_num})."
                    )
                    return _as_dict(result)

                except Exception as error:
                    detail = f"{model_name}/{method}: {type(error).__name__}: {str(error)[:400]}"
                    all_errors.append(detail)

                    if is_rate_limit_error(error):
                        round_rate_limited.append(str(error))
                        print(
                            f"[LLM] {label}: '{model_name}' hit 429 rate limit; "
                            "skipping to next model..."
                        )
                        break

                    print(f"[LLM] {label}: {model_name}/{method} failed: {type(error).__name__}: {str(error)[:240]}")

        if round_num < MAX_FALLBACK_ROUNDS and round_rate_limited:
            wait_seconds = _extract_retry_wait_seconds(round_rate_limited)
            print(
                f"[LLM] {label}: all models rate-limited in round {round_num}; "
                f"waiting {wait_seconds:.1f}s before retrying..."
            )
            time.sleep(wait_seconds)
        else:
            break

    raise RuntimeError(
        f"{label} failed with all Groq models and structured-output methods. "
        + " | ".join(all_errors[-6:])
    )
