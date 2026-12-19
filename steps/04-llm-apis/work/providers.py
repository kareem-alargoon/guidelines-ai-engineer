"""LLM providers behind one interface, like Laravel drivers (Step 03, Task 5).

App code calls provider.chat(...) and doesn't care who answers.
The provider is picked from environment variables, like MAIL_MAILER or DB_CONNECTION.
"""
import os
import time
from abc import ABC, abstractmethod
from collections.abc import Iterator

import anthropic
import httpx

from llm_client import TIMEOUT_SECONDS, ChatResult, LLMError, chat as ollama_chat
from streaming import StreamStats, stream_ollama_native, stream_with_sdk


class UnsupportedParameterError(LLMError):
    """Raised when a provider can't do what was asked (e.g. context_size over the OpenAI API)."""


class LLMProvider(ABC):
    """The contract every provider follows. Only the parameters all providers share."""

    name: str  # each provider sets it, e.g. "ollama"
    # The num_ctx this provider sends. None = the server decides the window (Task 4: chat_cli reads it).
    context_size: int | None = None

    @abstractmethod
    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        seed: int | None = None,
        stop: list[str] | None = None,
    ) -> ChatResult:
        """Send the messages and return the answer in the same ChatResult shape for every provider."""

    @abstractmethod
    def stream(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int | None = None,
        stats: StreamStats | None = None,
    ) -> Iterator[str]:
        """Yield the answer piece by piece as it is written (Step 04, Task 4).

        stats, if given, is filled when the stream ends. Errors are raised as LLMError.
        """


def split_system(messages: list[dict[str, str]]) -> tuple[str | None, list[dict[str, str]]]:
    """Take the leading {"role": "system"} messages out of the list. Pure: no network.

    Callers keep sending Step 03-shaped messages (system first) to every provider;
    the Messages API wants the system prompt as its own system=... parameter instead.
    Several system messages in a row at the start (chat_cli's prompt + its /summarize summary)
    are joined with a blank line, like Ollama's native API does (Task 4).
    Returns (system text or None, the other messages). The input list is not changed.
    """
    count = 0
    while count < len(messages) and messages[count].get("role") == "system":
        count += 1  # how many system messages the list starts with

    system = "\n\n".join(m["content"] for m in messages[:count]) if count else None
    rest = messages[count:]  # a new list: the caller's list (their chat history) stays as it is

    # A system message later in the list has no place in the Messages API: fail before sending.
    for message in rest:
        if message.get("role") == "system":
            raise LLMError("A system message is only allowed as the first message.")

    return system, rest


def parse_anthropic_message(message, duration_seconds: float) -> ChatResult:
    """Map the SDK's Message object to our ChatResult. Pure: no network.

    Reads attributes (message.content, message.usage), not dict keys, so any object
    shaped like a Message works: the tests use types.SimpleNamespace.
    Text comes from text blocks only: a thinking block (or tool_use, Step 10) can come first.
    No text block at all gives "" (like parse_openai_response on a tool call); stop_reason says why.
    """
    texts = [block.text for block in message.content if block.type == "text"]
    usage = message.usage
    # Anthropic's three input numbers are separate (Task 8). ChatResult.input_tokens is the whole prompt,
    # like Ollama's, so add them up; the cache fields can be None or missing, hence `or 0`.
    cache_read = getattr(usage, "cache_read_input_tokens", None) or 0
    cache_write = getattr(usage, "cache_creation_input_tokens", None) or 0
    return ChatResult(
        text="".join(texts),
        input_tokens=usage.input_tokens + cache_read + cache_write,
        output_tokens=usage.output_tokens,
        duration_seconds=duration_seconds,
        stop_reason=message.stop_reason or "unknown",  # end_turn, max_tokens, stop_sequence... passed as is
        cached_input_tokens=cache_read,
    )


def describe_status_error(error) -> str:
    """One line for an SDK APIStatusError: status, error type, message and request_id. Pure: no network.

    The SDK's error.request_id comes from the request-id header. Real Claude sends it;
    Ollama doesn't (Task 2 step 1), but puts request_id in the error body, so look there too.
    """
    request_id = error.request_id
    if request_id is None and isinstance(error.body, dict):
        request_id = error.body.get("request_id")

    text = f"HTTP {error.status_code} {error.type or 'error'}: {error.api_message or error.body}"
    if request_id:
        text += f" (request_id: {request_id})"
    return text


def parse_openai_response(data: dict, duration_seconds: float) -> ChatResult:
    """Map an OpenAI Chat Completions response to our ChatResult. Pure: no network.

    The response has no timing breakdown (no total_duration, load or eval times),
    so the caller measures duration_seconds and the timing fields stay at 0.0.
    """
    choices = data.get("choices") or []
    if not choices:
        raise LLMError(f"No choices in the response: {data}")

    choice = choices[0]
    usage = data.get("usage") or {}
    return ChatResult(
        # content is null when the model asks for a tool call (Step 05)
        text=choice["message"]["content"] or "",
        input_tokens=usage.get("prompt_tokens", 0),
        output_tokens=usage.get("completion_tokens", 0),
        duration_seconds=duration_seconds,
        stop_reason=choice.get("finish_reason") or "unknown",
    )


class OllamaProvider(LLMProvider):
    """Ollama's native API (/api/chat) through llm_client."""

    name = "ollama"

    def __init__(self, model: str, context_size: int | None = None):
        self.model = model
        # A provider setting, not a per-request option: every num_ctx change reloads
        # the model (~1.6-1.9 s, measured in Task 4), so it stays fixed for this provider.
        self.context_size = context_size

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        seed: int | None = None,
        stop: list[str] | None = None,
    ) -> ChatResult:
        return ollama_chat(
            messages,
            self.model,
            temperature=temperature,
            max_tokens=max_tokens,
            seed=seed,
            stop=stop,
            context_size=self.context_size,
        )

    def stream(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int | None = None,
        stats: StreamStats | None = None,
    ) -> Iterator[str]:
        # /api/chat takes the system message inside the list, so messages go as they are.
        return stream_ollama_native(messages, self.model, stats,
                                    max_tokens=max_tokens, context_size=self.context_size)


class OpenAICompatibleProvider(LLMProvider):
    """Any server that speaks the OpenAI Chat Completions API (here: Ollama's /v1).

    Sent with httpx, not the openai library, so the request/response mapping stays visible.
    """

    name = "openai_compat"

    def __init__(self, base_url: str, api_key: str, model: str, context_size: int | None = None):
        if context_size is not None:
            # Fail when the app starts, not on the first request an hour later.
            raise UnsupportedParameterError(
                f"{self.name} can't set context_size: the OpenAI API has no num_ctx. "
                f"Bake it into a model instead: a Modelfile with 'FROM {model}' and "
                f"'PARAMETER num_ctx {context_size}', then 'ollama create <new-name> -f Modelfile' "
                "and use <new-name> as the model."
            )
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        seed: int | None = None,
        stop: list[str] | None = None,
    ) -> ChatResult:
        url = self.base_url + "/chat/completions"
        body = {"model": self.model, "messages": messages, "stream": False}
        # Top-level fields, not inside "options" like the native API. Skip the ones left as None.
        for key, value in {"temperature": temperature, "max_tokens": max_tokens, "seed": seed, "stop": stop}.items():
            if value is not None:
                body[key] = value
        headers = {"Authorization": f"Bearer {self.api_key}"}

        start = time.perf_counter()
        try:
            response = httpx.post(url, json=body, headers=headers, timeout=TIMEOUT_SECONDS)
        except httpx.ConnectError as e:
            raise LLMError(f"Can't reach {self.base_url}. Is the server running?") from e
        except httpx.TimeoutException as e:
            raise LLMError(f"No answer from {self.base_url} within {TIMEOUT_SECONDS}s.") from e
        # No total_duration in the response, so measure it here. It includes the HTTP round trip,
        # not only the model's time like Ollama's total_duration.
        duration = time.perf_counter() - start

        if response.status_code == 401:
            raise LLMError(f"{self.name} rejected the API key (HTTP 401). Check LLM_API_KEY.")
        if response.status_code == 404:
            raise LLMError(f"Model or endpoint not found: {self.model} at {url}")
        if response.status_code >= 400:
            raise LLMError(f"{self.name} returned HTTP {response.status_code}: {response.text}")

        return parse_openai_response(response.json(), duration)

    def stream(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int | None = None,
        stats: StreamStats | None = None,
    ) -> Iterator[str]:
        raise UnsupportedParameterError(
            f"{self.name} has no streaming yet. Use LLM_PROVIDER=ollama or LLM_PROVIDER=anthropic."
        )


class AnthropicProvider(LLMProvider):
    """The Messages API through the official anthropic SDK (Step 04, Task 2).

    Local Ollama now (base_url="http://127.0.0.1:11434", api_key="ollama"),
    real Claude later (base_url=None, a real key): same code, only the settings change.
    """

    name = "anthropic"

    def __init__(self, model: str, api_key: str, base_url: str | None = None,
                 default_max_tokens: int = 1024, allow_sampling_params: bool = False,
                 max_retries: int = 2):
        self.model = model
        self.base_url = base_url or "https://api.anthropic.com"  # only for error messages
        self.default_max_tokens = default_max_tokens
        # Claude 4.7+ answers 400 to temperature (Ollama accepts it), so it's off unless asked for.
        self.allow_sampling_params = allow_sampling_params
        # One client per provider, built once: it keeps a connection pool, so every chat()
        # reuses the open connection instead of a new TCP (and TLS) handshake.
        # base_url=None means the SDK's default: the real Anthropic API.
        # The SDK retries by itself (connection errors, 408/409/429/5xx, x-should-retry, retry-after).
        # 2 = the SDK's default; 0 = no retries. We don't wrap chat() in with_retries: that would be 3 x 3.
        self.client = anthropic.Anthropic(base_url=base_url, api_key=api_key, timeout=TIMEOUT_SECONDS,
                                          max_retries=max_retries)

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        seed: int | None = None,
        stop: list[str] | None = None,
    ) -> ChatResult:
        # Checks first: nothing is sent when one fails.
        if seed is not None:
            raise UnsupportedParameterError(f"{self.name} can't use seed: the Messages API has no seed parameter.")
        if temperature is not None and not self.allow_sampling_params:
            raise UnsupportedParameterError(
                f"{self.name} doesn't send temperature by default: Claude 4.7 and newer answer HTTP 400. "
                "Steer the model with the prompt instead, or pass allow_sampling_params=True "
                "for a server that accepts it (local Ollama)."
            )

        system, rest = split_system(messages)
        request = {
            "model": self.model,
            # Required in the Messages API. `is None`, not `or`: max_tokens=0 is a real value.
            "max_tokens": self.default_max_tokens if max_tokens is None else max_tokens,
            "messages": rest,
        }
        # Optional fields: only sent when given.
        if system:
            request["system"] = system
        if stop:
            request["stop_sequences"] = stop  # same idea, Anthropic's name
        if temperature is not None:
            # Only reached with allow_sampling_params=True. Not request["temperature"]: create() in
            # anthropic 2.20 has no such kwarg and raises a raw TypeError (Task 5). extra_body puts it
            # in the JSON as is, without the SDK checking it.
            request["extra_body"] = {"temperature": temperature}

        start = time.perf_counter()
        # Turn the SDK's exceptions into LLMError, so callers only catch one type and never see the SDK.
        # Narrower classes first: APITimeoutError is an APIConnectionError, and
        # AuthenticationError / NotFoundError are APIStatusErrors.
        try:
            message = self.client.messages.create(**request)
        except anthropic.APITimeoutError as e:
            raise LLMError(f"No answer from {self.base_url} within {TIMEOUT_SECONDS}s.") from e
        except anthropic.APIConnectionError as e:
            raise LLMError(f"Can't reach {self.base_url}. Is the server (the Ollama app) running?") from e
        except anthropic.AuthenticationError as e:
            raise LLMError(f"{self.name} rejected the API key. Check LLM_API_KEY. {describe_status_error(e)}") from e
        except anthropic.NotFoundError as e:
            raise LLMError(
                f"Model or endpoint not found: {self.model} at {self.base_url}. "
                f"On Ollama: ollama pull {self.model}. {describe_status_error(e)}"
            ) from e
        except anthropic.APIStatusError as e:
            raise LLMError(f"{self.name} request failed: {describe_status_error(e)}") from e
        # No timing in the response, so measure it here (includes the HTTP round trip).
        duration = time.perf_counter() - start
        return parse_anthropic_message(message, duration)

    def stream(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int | None = None,
        stats: StreamStats | None = None,
    ) -> Iterator[str]:
        # Same as chat(): the system message leaves the list and goes as system=...
        system, rest = split_system(messages)
        return stream_with_sdk(
            self.client,  # the one client from __init__: its connection is reused every turn
            rest,
            self.model,
            self.default_max_tokens if max_tokens is None else max_tokens,
            system,
            stats,
        )


DEFAULT_MODEL = "qwen2.5:3b"
SUPPORTED_PROVIDERS = ("ollama", "openai_compat", "anthropic")


def get_provider(context_size: int | None = None) -> LLMProvider:
    """Build the provider chosen by env vars, like Laravel's DB_CONNECTION / MAIL_MAILER.

    context_size: the app's num_ctx (e.g. chat_cli's 512). Only Ollama's native API can set it;
    the other providers use the server's own window (Ollama's default, or Claude's), so it's ignored there.

    LLM_PROVIDER  ollama (default) | openai_compat | anthropic
    LLM_MODEL     model name (default qwen2.5:3b)
    LLM_BASE_URL  openai_compat: required, e.g. http://127.0.0.1:11434/v1
                  anthropic: optional, e.g. http://127.0.0.1:11434 (unset = the real Anthropic API)
    LLM_API_KEY   openai_compat and anthropic. Never in code. Any value works for local Ollama.
    LLM_ALLOW_SAMPLING_PARAMS  anthropic only: "1" sends temperature (Ollama accepts it,
                  Claude 4.7+ answers 400). Off unless set.
    """
    provider = os.environ.get("LLM_PROVIDER", "ollama").strip().lower()
    model = os.environ.get("LLM_MODEL", DEFAULT_MODEL)

    if provider == "ollama":
        # The URL comes from OLLAMA_URL in llm_client (default http://127.0.0.1:11434).
        return OllamaProvider(model, context_size)

    if provider == "openai_compat":
        base_url = os.environ.get("LLM_BASE_URL")
        api_key = os.environ.get("LLM_API_KEY")
        if not base_url:
            raise LLMError(
                "LLM_PROVIDER=openai_compat needs LLM_BASE_URL, "
                'e.g. $env:LLM_BASE_URL="http://127.0.0.1:11434/v1"'
            )
        if not api_key:
            raise LLMError(
                "LLM_PROVIDER=openai_compat needs LLM_API_KEY in the environment (never in code). "
                'For local Ollama any value works: $env:LLM_API_KEY="ollama"'
            )
        return OpenAICompatibleProvider(base_url, api_key, model)

    if provider == "anthropic":
        api_key = os.environ.get("LLM_API_KEY")
        if not api_key:
            raise LLMError(
                "LLM_PROVIDER=anthropic needs LLM_API_KEY in the environment (never in code). "
                'For local Ollama any value works: $env:LLM_API_KEY="ollama"'
            )
        # Optional: None (unset or empty) makes the SDK use the real Anthropic API.
        base_url = os.environ.get("LLM_BASE_URL") or None
        # Off unless asked for: forgetting it on Ollama gives a clear error on your machine,
        # forgetting to turn it off on Claude would give HTTP 400 in production.
        allow_sampling = os.environ.get("LLM_ALLOW_SAMPLING_PARAMS", "").strip().lower() in ("1", "true", "yes")
        return AnthropicProvider(model, api_key, base_url, allow_sampling_params=allow_sampling)

    raise LLMError(f"Unknown LLM_PROVIDER={provider!r}. Use one of: {', '.join(SUPPORTED_PROVIDERS)}")
