"""Retry policy for transient provider errors (rate limits, overload, timeouts)."""
import os

MAX_CALL_ATTEMPTS = 4
_TRANSIENT_STATUS = {408, 409, 429, 500, 502, 503, 504}
_TRANSIENT_NAMES = {"RateLimitError", "APIConnectionError", "APITimeoutError", "InternalServerError"}
_TRANSIENT_HINTS = ("rate limit", "rate_limit", "too many requests", "429", "503", "overloaded",
                    "temporarily unavailable", "timed out", "timeout", "connection error")


def is_transient(exc: BaseException) -> bool:
    if getattr(exc, "status_code", None) in _TRANSIENT_STATUS:
        return True
    if type(exc).__name__ in _TRANSIENT_NAMES:
        return True
    return any(h in str(exc).lower() for h in _TRANSIENT_HINTS)


def backoff_seconds(attempt: int) -> float:
    """8 s, 16 s, 32 s … (base from RETRY_BASE_DELAY). Gateways such as AvalAI may allow only a few
    requests per ~24 s window, so waiting longer than the SDK's own short back-off matters."""
    return float(os.environ.get("RETRY_BASE_DELAY", "8")) * (2 ** attempt)
