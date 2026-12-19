"""Retries by hand for the httpx clients, with the same rules as the Anthropic SDK (Step 04, Task 6).

llm_client.chat and messages_create_raw have no retries of their own; the SDK has (note 04, part 2).
"""
import time
from collections.abc import Callable
from typing import TypeVar

from errors import LLMError

T = TypeVar("T")

# Worth another try: timeout, conflict, rate limit, server errors, overloaded (note 04, parts 1-2).
RETRYABLE_STATUS = {408, 409, 429, 500, 502, 503, 504, 529}


class RetryableError(LLMError):
    """An error that may pass on the next attempt. retry_after: seconds the server asked us to wait."""

    def __init__(self, message: str, retry_after: float | None = None):
        super().__init__(message)  # LLMError (Exception) keeps the message, so str(e) still works
        self.retry_after = retry_after


def backoff_delay(attempt: int, base: float = 0.5, cap: float = 8.0) -> float:
    """Seconds to wait after failed attempt number `attempt` (1, 2, 3...): 0.5, 1, 2, 4, 8, 8...

    Doubles every time and never goes over cap. No jitter, so tests always get the same numbers.
    """
    return min(base * 2 ** (attempt - 1), cap)


SPEND_CAP_CODE = "enforced_spend_limit_reached"


def is_spend_cap(body: dict | None) -> bool:
    """True for the 429 body that means the monthly spend cap is reached (note 04, parts 4 and 10).

    Every level is checked with isinstance: Ollama's native errors are {"error": "text"},
    and an HTML error page gives body=None.
    """
    error = body.get("error") if isinstance(body, dict) else None
    details = error.get("details") if isinstance(error, dict) else None
    return isinstance(details, dict) and details.get("error_code") == SPEND_CAP_CODE


def classify_response(status: int, headers: dict[str, str], body: dict | None) -> str:
    """Decide what to do with a response: "ok", "retry" or "fail". Pure: no network."""
    if status < 400:
        return "ok"

    headers = {key.lower(): value for key, value in headers.items()}  # X-Should-Retry == x-should-retry
    should_retry = headers.get("x-should-retry")
    if should_retry is not None:  # the server's answer wins over our rules
        return "retry" if should_retry.strip().lower() == "true" else "fail"

    if status == 429 and is_spend_cap(body):
        return "fail"
    if status in RETRYABLE_STATUS:
        return "retry"
    return "fail"


def parse_retry_after(headers: dict[str, str]) -> float | None:
    """Seconds from the retry-after header, or None when it's missing or not a number."""
    headers = {key.lower(): value for key, value in headers.items()}
    value = headers.get("retry-after")
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:  # an HTTP date instead of seconds: fall back to backoff
        return None


def raise_for_response(status: int, headers: dict[str, str], body: dict | None, message: str) -> None:
    """Raise RetryableError (with retry_after) or LLMError for an error response; nothing for "ok"."""
    verdict = classify_response(status, headers, body)
    if verdict == "retry":
        raise RetryableError(message, retry_after=parse_retry_after(headers))
    if verdict == "fail":
        raise LLMError(message)


def with_retries(fn: Callable[[], T], max_attempts: int = 3,
                 sleep: Callable[[float], None] = time.sleep) -> T:
    """Call fn(); on RetryableError wait and call it again, up to max_attempts calls in all.

    Waits e.retry_after when the server gave one, else backoff_delay(attempt).
    After the last attempt the last RetryableError is raised. Other errors go out at once.
    sleep is a parameter so tests pass a fake that records the delays instead of waiting.
    Like Laravel's retry($times, $callback, $sleep) helper.
    """
    for attempt in range(1, max_attempts + 1):
        try:
            return fn()
        except RetryableError as e:
            if attempt == max_attempts:
                raise  # give up: the caller gets this last error
            delay = e.retry_after if e.retry_after is not None else backoff_delay(attempt)
            sleep(delay)
    raise LLMError("max_attempts must be at least 1")  # only reached when the loop never ran
