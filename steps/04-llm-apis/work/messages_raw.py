"""The Anthropic Messages API by hand: httpx, no SDK (Step 04, Task 1).

Sends to Ollama's Anthropic-compatible endpoint (/v1/messages).
The same request works on Claude with base_url https://api.anthropic.com and a real key.

Run from the work folder:  uv run python messages_raw.py
"""
import time
import httpx

from llm_client import TIMEOUT_SECONDS, ChatResult, LLMError
from retry import RetryableError, raise_for_response, with_retries

ANTHROPIC_VERSION = "2023-06-01"


def build_messages_body(messages: list[dict[str, str]], model: str, max_tokens: int,
                        system: str | None = None,
                        stop_sequences: list[str] | None = None) -> dict:
    """Build the JSON body for POST /v1/messages. Pure: no network.

    model, max_tokens and messages are always sent: the Messages API requires all three
    (max_tokens is optional in Ollama's /api/chat, but not here).
    The system prompt is a top-level "system" field, not a message.
    """
    # Fail here with a clear message, before anything is sent, instead of a 400 from the API.
    for message in messages:
        if message.get("role") == "system":
            raise LLMError(
                'The Messages API has no {"role": "system"} message. '
                "Pass the system prompt as system=... instead."
            )

    body = {"model": model, "max_tokens": max_tokens, "messages": messages}
    # Optional fields: only sent when given ("" and [] have nothing to send either).
    if system:
        body["system"] = system
    if stop_sequences:
        body["stop_sequences"] = stop_sequences
    return body


def first_text(content: list[dict]) -> str:
    """Return the text of the first block whose type is "text".

    Not content[0]: a thinking block (or a tool_use block, Step 10) can come before the text.
    """
    # Like collect($content)->first(fn ($b) => $b['type'] === 'text'): None when nothing matches.
    block = next((b for b in content if b.get("type") == "text"), None)
    if block is None:
        types = [b.get("type") for b in content]
        raise LLMError(f"No text block in the response content (block types: {types})")
    return block["text"]


def parse_messages_response(data: dict, duration_seconds: float) -> ChatResult:
    """Map a Messages API response to our ChatResult. Pure: no network.

    input_tokens is the whole prompt, like llm_client.chat (Task 8): Anthropic's separate parts
    (new + read from the cache + written to the cache) added up. cached_input_tokens = the part read.
    The response has no timing, so the caller measures duration_seconds; load/eval times stay 0.0.
    """
    usage = data.get("usage") or {}
    cache_read = usage.get("cache_read_input_tokens") or 0
    cache_write = usage.get("cache_creation_input_tokens") or 0
    return ChatResult(
        text=first_text(data.get("content") or []),
        input_tokens=usage.get("input_tokens", 0) + cache_read + cache_write,
        cached_input_tokens=cache_read,
        output_tokens=usage.get("output_tokens", 0),
        duration_seconds=duration_seconds,
        stop_reason=data.get("stop_reason") or "unknown",  # end_turn, max_tokens... passed as is
    )


def messages_create_raw(messages: list[dict[str, str]], model: str = "qwen2.5:3b",
                        max_tokens: int = 512, system: str | None = None,
                        base_url: str = "http://127.0.0.1:11434",
                        api_key: str = "ollama") -> ChatResult:
    """POST /v1/messages with httpx and return a ChatResult.

    Defaults point at local Ollama. For Claude: base_url="https://api.anthropic.com" and
    api_key=os.environ["ANTHROPIC_API_KEY"] (never in code). "ollama" is only a placeholder:
    the local server doesn't check the key.

    Raises LLMError for every expected failure (system role in messages, server not running,
    timeout, any HTTP error), so callers only need to catch one type.
    """
    url = base_url.rstrip("/") + "/v1/messages"
    body = build_messages_body(messages, model, max_tokens, system)  # may raise LLMError: nothing sent yet
    headers = {
        "x-api-key": api_key,  # Anthropic's auth header (not "Authorization: Bearer" like OpenAI)
        "anthropic-version": ANTHROPIC_VERSION,
        "content-type": "application/json",  # httpx adds it for json= anyway; written to match the docs
    }

    def post_once() -> ChatResult:
        """One attempt. The clock starts here, so duration_seconds never includes the waits between attempts."""
        start = time.perf_counter()
        try:
            response = httpx.post(url, headers=headers, json=body, timeout=TIMEOUT_SECONDS)
        except httpx.ConnectError as e:
            raise RetryableError(f"Can't reach {base_url}. Is the server (the Ollama app) running?") from e
        except httpx.TimeoutException as e:
            raise RetryableError(f"No answer from {base_url} within {TIMEOUT_SECONDS}s.") from e
        # No timing in the response, so measure it here. It includes the HTTP round trip.
        duration = time.perf_counter() - start

        if response.status_code >= 400:
            try:
                error_body = response.json()  # {"type": "error", "error": {"type": ..., "message": ...}}
            except ValueError:
                error_body = None
            raise_for_response(response.status_code, response.headers, error_body,
                               f"Messages API returned HTTP {response.status_code}: {response.text.strip()}")

        return parse_messages_response(response.json(), duration)

    return with_retries(post_once)  # connection errors, timeouts, 429/5xx: tried up to 3 times


if __name__ == "__main__":
    # Step 4: one call does it all (body, headers, send, time, parse).
    result = messages_create_raw(
        [{"role": "user", "content": "Hello, how are you?"}],
        max_tokens=100,
        system="You are a pirate. Answer in one short sentence.",
    )
    print(result)

    # Every expected failure comes out as an LLMError.
    hi = [{"role": "user", "content": "Hi"}]
    bad_calls = {
        "system role in messages": dict(messages=[{"role": "system", "content": "Be brief."}] + hi),
        "model not pulled": dict(messages=hi, model="qwen9:1b"),
        "nothing listening on the port": dict(messages=hi, base_url="http://127.0.0.1:1"),
    }
    for name, kwargs in bad_calls.items():
        try:
            messages_create_raw(**kwargs)
        except LLMError as e:
            print(f"\n{name} -> LLMError: {e}")
