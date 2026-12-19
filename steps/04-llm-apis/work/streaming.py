"""Streaming 3 ways (Step 04, Task 3).

1. Ollama native /api/chat  -> NDJSON (one JSON object per line)
2. Messages API /v1/messages -> SSE, parsed by hand
3. The anthropic SDK         -> client.messages.stream(...)

Run from the work folder:  uv run python streaming.py
"""
import json
import time
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

import anthropic
import httpx

from llm_client import OLLAMA_URL, TIMEOUT_SECONDS, LLMError, get_options
from messages_raw import ANTHROPIC_VERSION, build_messages_body


@dataclass
class StreamStats:
    """Filled by a stream_* generator after it finishes. Defaults allow StreamStats() empty."""
    ttft_seconds: float = 0.0  # from before the request to the first piece of text
    total_seconds: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    stop_reason: str = ""


def parse_ndjson_lines(lines: Iterable[str]) -> Iterator[dict]:
    """NDJSON lines -> one dict per line. Pure: no network. Blank lines are skipped."""
    for line in lines:
        if line.strip():
            yield json.loads(line)


def parse_sse_lines(lines: Iterable[str]) -> Iterator[dict]:
    """SSE lines -> one dict per event (the JSON in its data: line). Pure: no network.

    An event is "event: <type>" + "data: <json>", ended by a blank line.
    Every event is yielded, ping and unknown types too: the caller decides what to ignore.
    """
    event_name = None
    data = None
    for line in lines:
        if line == "":
            # Blank line = the event is complete.
            if data is not None:
                yield _to_event(event_name, data)
            event_name, data = None, None
        elif line.startswith(":"):
            continue  # an SSE comment: nothing to read
        elif line.startswith("event:"):
            event_name = line[len("event:"):].strip()
        elif line.startswith("data:"):
            data = line[len("data:"):].strip()
    # The stream may end without a blank line after the last event.
    if data is not None:
        yield _to_event(event_name, data)


def _to_event(event_name: str | None, data: str) -> dict:
    event = json.loads(data)
    # The JSON normally has "type" (same as the event: line). If not, take it from event:.
    if "type" not in event and event_name:
        event["type"] = event_name
    return event


def stream_ollama_native(messages: list[dict[str, str]], model: str = "qwen2.5:3b",
                         stats: StreamStats | None = None, *, max_tokens: int | None = None,
                         context_size: int | None = None) -> Iterator[str]:
    """Stream /api/chat (NDJSON) and yield each piece of text as it arrives.

    The numbers come from the last chunk (done: true). stats, if given, is filled at the end.
    max_tokens (num_predict) and context_size (num_ctx) go in "options", like llm_client.chat (Task 4).
    Nothing is sent until someone loops over the generator.
    """
    body = {"model": model, "messages": messages, "stream": True}
    options = get_options(max_tokens=max_tokens, context_size=context_size)  # None when both are None
    if options:
        body["options"] = options
    start = time.perf_counter()  # before the request: TTFT counts the whole wait
    ttft = None
    last_chunk = {}
    try:
        with httpx.stream("POST", OLLAMA_URL + "/api/chat", json=body, timeout=TIMEOUT_SECONDS) as response:
            if response.status_code >= 400:
                response.read()  # stream mode: the body must be read before response.text
                if response.status_code == 404:
                    raise LLMError(f"Model not found: {model}. Download it with: ollama pull {model}")
                raise LLMError(f"Ollama returned HTTP {response.status_code}: {response.text}")

            for chunk in parse_ndjson_lines(response.iter_lines()):
                text = chunk.get("message", {}).get("content", "")
                if text:
                    if ttft is None:
                        ttft = time.perf_counter() - start
                    yield text
                if chunk.get("done"):
                    last_chunk = chunk  # only this one has the numbers
    except httpx.ConnectError as e:
        raise LLMError(f"Can't reach Ollama at {OLLAMA_URL}. Make sure the Ollama app is running.") from e
    except httpx.TimeoutException as e:
        raise LLMError(f"Ollama didn't answer within {TIMEOUT_SECONDS}s.") from e
    # Any other network failure, e.g. Ollama closed while it was writing (ReadError,
    # RemoteProtocolError). TransportError is their parent, so it comes after the narrow ones (Task 4).
    except httpx.TransportError as e:
        raise LLMError(f"The connection to {OLLAMA_URL} dropped in the middle of the reply. "
                       "Is the Ollama app still running?") from e

    if stats is not None:
        stats.ttft_seconds = ttft or 0.0
        stats.total_seconds = time.perf_counter() - start
        stats.input_tokens = last_chunk.get("prompt_eval_count", 0)
        stats.output_tokens = last_chunk.get("eval_count", 0)
        stats.stop_reason = last_chunk.get("done_reason", "unknown")


def stream_messages_sse(messages: list[dict[str, str]], model: str = "qwen2.5:3b", max_tokens: int = 512,
                        system: str | None = None, stats: StreamStats | None = None) -> Iterator[str]:
    """Stream /v1/messages (SSE, parsed by hand) and yield each piece of text as it arrives.

    input_tokens from message_start, output_tokens and stop_reason from message_delta.
    stats.input_tokens is the whole prompt (Task 8): new + read from the cache + written to it.
    Unknown event types (and ping) are ignored; an "error" event raises LLMError.
    """
    body = build_messages_body(messages, model, max_tokens, system)  # may raise LLMError: nothing sent yet
    body["stream"] = True
    headers = {"x-api-key": "ollama", "anthropic-version": ANTHROPIC_VERSION}  # local Ollama doesn't check the key
    start = time.perf_counter()
    ttft = None
    # Anthropic's input parts, kept apart while the events arrive and added up at the end (Task 8).
    input_parts = {"input_tokens": 0, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
    output_tokens = 0
    stop_reason = "unknown"
    try:
        with httpx.stream("POST", OLLAMA_URL + "/v1/messages", json=body, headers=headers,
                          timeout=TIMEOUT_SECONDS) as response:
            if response.status_code >= 400:
                response.read()  # stream mode: the body must be read before response.text
                raise LLMError(f"Messages API returned HTTP {response.status_code}: {response.text.strip()}")

            for event in parse_sse_lines(response.iter_lines()):
                kind = event.get("type")
                if kind == "message_start":
                    update_input_parts(input_parts, event.get("message", {}).get("usage", {}))
                elif kind == "content_block_delta":
                    delta = event.get("delta", {})
                    if delta.get("type") == "text_delta":  # thinking_delta, input_json_delta: not text
                        if ttft is None:
                            ttft = time.perf_counter() - start
                        yield delta["text"]
                elif kind == "message_delta":
                    usage = event.get("usage", {})
                    output_tokens = usage.get("output_tokens", output_tokens)  # cumulative: last one wins
                    # If message_delta also has input numbers, they overwrite message_start's (PR question).
                    # Ollama sends the real ones only here: input 1 + cache_read 37 (Task 3).
                    update_input_parts(input_parts, usage)
                    stop_reason = event.get("delta", {}).get("stop_reason") or stop_reason
                elif kind == "error":
                    error = event.get("error", {})
                    raise LLMError(f"Error in the stream: {error.get('type')}: {error.get('message')}")
                # Anything else (ping, content_block_start/stop, message_stop, new types): ignored.
    except httpx.ConnectError as e:
        raise LLMError(f"Can't reach {OLLAMA_URL}. Is the server (the Ollama app) running?") from e
    except httpx.TimeoutException as e:
        raise LLMError(f"No answer from {OLLAMA_URL} within {TIMEOUT_SECONDS}s.") from e
    # Any other network failure, e.g. Ollama closed while it was writing (ReadError,
    # RemoteProtocolError). TransportError is their parent, so it comes after the narrow ones (Task 4).
    except httpx.TransportError as e:
        raise LLMError(f"The connection to {OLLAMA_URL} dropped in the middle of the reply. "
                       "Is the Ollama app still running?") from e

    if stats is not None:
        stats.ttft_seconds = ttft or 0.0
        stats.total_seconds = time.perf_counter() - start
        stats.input_tokens = sum(input_parts.values())  # the whole prompt, like stream_with_sdk
        stats.output_tokens = output_tokens
        stats.stop_reason = stop_reason


def update_input_parts(parts: dict[str, int], usage: dict) -> None:
    """Copy the input numbers a usage block has into parts; the ones it doesn't have stay. Pure: no network.

    `or 0`: a field can be there with null (None) instead of a number.
    """
    for key in parts:
        if key in usage:
            parts[key] = usage[key] or 0


def stream_with_sdk(client: anthropic.Anthropic, messages: list[dict[str, str]], model: str = "qwen2.5:3b",
                    max_tokens: int = 512, system: str | None = None,
                    stats: StreamStats | None = None) -> Iterator[str]:
    """Stream with the anthropic SDK: client.messages.stream(...) + text_stream.

    The SDK parses the SSE, filters text_delta and skips ping by itself.
    The numbers come from get_final_message(). SDK errors become LLMError.
    """
    request = {"model": model, "max_tokens": max_tokens, "messages": messages}
    if system:
        request["system"] = system
    start = time.perf_counter()
    ttft = None
    try:
        with client.messages.stream(**request) as stream:
            for text in stream.text_stream:  # text only: no event types to check
                if ttft is None:
                    ttft = time.perf_counter() - start
                yield text
            final = stream.get_final_message()  # a full Message, like messages.create() returns
    # Narrow first: APIConnectionError and APIStatusError are both APIErrors.
    except anthropic.APIConnectionError as e:
        # The SDK raises this both before the first byte and when the server dies mid-reply (Task 4).
        where = "dropped in the middle of the reply" if ttft is not None else "couldn't be made"
        raise LLMError(f"The connection to {client.base_url} {where}. Is the server (the Ollama app) running?") from e
    except anthropic.APIStatusError as e:
        raise LLMError(f"Messages API returned HTTP {e.status_code}: {e.message}") from e
    except anthropic.APIError as e:  # e.g. an error event in the middle of the stream
        raise LLMError(f"Error in the stream: {e.message}") from e

    if stats is not None:
        stats.ttft_seconds = ttft or 0.0
        stats.total_seconds = time.perf_counter() - start
        # The whole prompt = new + read from the cache + written to the cache (Anthropic's "total input").
        # On Ollama input_tokens alone is ~1 and the rest is cache_read (Task 3), so add them up:
        # this is what fills the context window. The cache fields can be None, hence `or 0`.
        usage = final.usage
        stats.input_tokens = (usage.input_tokens
                              + (getattr(usage, "cache_read_input_tokens", None) or 0)
                              + (getattr(usage, "cache_creation_input_tokens", None) or 0))
        stats.output_tokens = usage.output_tokens
        stats.stop_reason = final.stop_reason or "unknown"


def print_sse_usages(messages: list[dict[str, str]], model: str = "qwen2.5:3b", max_tokens: int = 512) -> None:
    """Print the raw usage of message_start and message_delta side by side (for the PR question)."""
    body = build_messages_body(messages, model, max_tokens) | {"stream": True}
    headers = {"x-api-key": "ollama", "anthropic-version": ANTHROPIC_VERSION}
    with httpx.stream("POST", OLLAMA_URL + "/v1/messages", json=body, headers=headers,
                      timeout=TIMEOUT_SECONDS) as response:
        for event in parse_sse_lines(response.iter_lines()):
            if event.get("type") == "message_start":
                print(f"message_start usage: {event['message'].get('usage')}")
            elif event.get("type") == "message_delta":
                print(f"message_delta usage: {event.get('usage')}")


if __name__ == "__main__":
    question = [{"role": "user", "content": "Write 3 short sentences about the Nile."}]

    print("=== 1. Ollama native (NDJSON) ===")
    stats = StreamStats()
    for piece in stream_ollama_native(question, stats=stats):
        print(piece, end="", flush=True)  # same line, right away
    print(f"\n{stats}")

    print("\n=== 2. Messages API (SSE by hand) ===")
    stats = StreamStats()
    for piece in stream_messages_sse(question, stats=stats):
        print(piece, end="", flush=True)
    print(f"\n{stats}")

    print("\n--- usage: message_start vs message_delta (same question, 2 runs) ---")
    print_sse_usages(question)
    print_sse_usages(question)

    print("\n=== 3. The anthropic SDK ===")
    # Local Ollama: any api_key works. For Claude: base_url=None and a real key from the env.
    client = anthropic.Anthropic(base_url=OLLAMA_URL, api_key="ollama", timeout=TIMEOUT_SECONDS)
    stats = StreamStats()
    for piece in stream_with_sdk(client, question, stats=stats):
        print(piece, end="", flush=True)
    print(f"\n{stats}")
