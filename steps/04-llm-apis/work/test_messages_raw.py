"""Quick checks for build_messages_body, first_text and parse_messages_response. No Ollama needed.

The responses are dicts shaped like the docs examples (note 02) and like Ollama's real answer.
Run from the work folder:  uv run python test_messages_raw.py
"""
import httpx

import messages_raw
from llm_client import LLMError
from messages_raw import build_messages_body, first_text, messages_create_raw, parse_messages_response


def message(content: list[dict], stop_reason: str, usage: dict | None = None,
            model: str = "claude-opus-5-5") -> dict:
    """A response shaped like the docs example (04-anthropic-messages-api.pdf p.2)."""
    data = {
        "id": "msg_01XFDUDYJgAACzvnptvVoYEL",
        "type": "message",
        "role": "assistant",
        "content": content,
        "model": model,
        "stop_reason": stop_reason,
        "stop_sequence": None,
    }
    if usage is not None:
        data["usage"] = usage
    return data


# The thinking example from the streaming docs (note 02, part 2.4), with its events put back
# together by hand: the thinking block is index 0, the real answer is index 1.
THINKING_BLOCK = {
    "type": "thinking",
    "thinking": "I need to find the GCD of 1071 and 462 using the Euclidean algorithm.\n\n"
                "1071 = 2 * 462 + 147\n462 = 3 * 147 + 21\n147 = 7 * 21 + 0\n"
                "The remainder is 0, so GCD(1071, 462) = 21.",
    "signature": "EqQBCgIYAhIM1gbcDa9GJwZA2b3hGgxBdjrkzLoky3dl1pkiMOYds...",
}
GCD_TEXT_BLOCK = {"type": "text", "text": "The greatest common divisor of 1071 and 462 is **21**."}


def raises_llm_error(function, *args, **kwargs) -> str:
    """Return the LLMError message this call raises, or fail."""
    try:
        function(*args, **kwargs)
    except LLMError as e:
        return str(e)
    raise AssertionError(f"Expected LLMError from {function.__name__}")


# --- parse_messages_response() and first_text(): pure mapping, no network ---

def test_docs_example_is_mapped():
    data = message([{"type": "text", "text": "Hello!"}], "end_turn", {"input_tokens": 12, "output_tokens": 6})
    result = parse_messages_response(data, duration_seconds=0.42)
    assert result.text == "Hello!"
    assert result.input_tokens == 12
    assert result.output_tokens == 6
    assert result.stop_reason == "end_turn"
    assert result.duration_seconds == 0.42  # the one we measured
    # No timing breakdown in the Messages API response, so these stay at their defaults.
    assert result.load_seconds == 0.0 and result.eval_seconds == 0.0
    assert result.output_tokens_per_second == 0.0


def test_thinking_block_before_text():
    # content[0] is the thinking block: the answer must come from the text block after it.
    data = message([THINKING_BLOCK, GCD_TEXT_BLOCK], "end_turn")
    result = parse_messages_response(data, duration_seconds=1.0)
    assert result.text == "The greatest common divisor of 1071 and 462 is **21**."
    assert "Euclidean" not in result.text
    # This docs example shows no usage, so the tokens fall back to 0 instead of crashing.
    assert result.input_tokens == 0 and result.output_tokens == 0


def test_cut_by_max_tokens():
    # The prefill example (note 02, part 1.3): max_tokens=1, so only "C" and stop_reason "max_tokens".
    data = message([{"type": "text", "text": "C"}], "max_tokens", {"input_tokens": 42, "output_tokens": 1},
                   model="claude-opus-4-5-20251101")
    result = parse_messages_response(data, duration_seconds=0.3)
    assert result.text == "C"
    assert result.stop_reason == "max_tokens"  # passed as is, not turned into Ollama's "length"
    assert result.output_tokens == 1


def test_no_text_block_is_an_llm_error():
    # On Claude: max_tokens ran out while the model was still thinking, so no text block came.
    data = message([THINKING_BLOCK], "max_tokens", {"input_tokens": 20, "output_tokens": 100})
    error = raises_llm_error(parse_messages_response, data, duration_seconds=1.0)
    assert "No text block" in error
    assert "thinking" in error  # the message lists the block types that did come
    # Empty content: an LLMError too, not an IndexError or a StopIteration.
    assert "No text block" in raises_llm_error(first_text, [])


def test_first_text_returns_the_first_text_block():
    # A text block, then a tool_use block (Step 10), then another text block.
    tool_use = {"type": "tool_use", "id": "toolu_01", "name": "get_weather", "input": {"location": "Cairo"}}
    content = [{"type": "text", "text": "Let me check."}, tool_use, {"type": "text", "text": "Done."}]
    assert first_text(content) == "Let me check."


def test_real_ollama_response():
    # Ollama's real answer from Step 1 of this task: no "stop_sequence" key at all,
    # and a cache_read_input_tokens field the docs example doesn't show.
    data = {
        "id": "msg_3a9f2884f67b1cfd49008698",
        "type": "message",
        "role": "assistant",
        "model": "qwen2.5:3b",
        "content": [{"type": "text", "text": "Hello! I'm here to assist you."}],
        "stop_reason": "end_turn",
        "usage": {"input_tokens": 1, "cache_read_input_tokens": 34, "output_tokens": 42},
    }
    result = parse_messages_response(data, duration_seconds=0.5)
    assert result.text == "Hello! I'm here to assist you."
    # Task 8: input_tokens = the whole prompt (1 new + 34 read), cached_input_tokens = the 34 read.
    assert result.input_tokens == 35
    assert result.cached_input_tokens == 34
    assert result.output_tokens == 42


# --- build_messages_body(): the JSON we send ---

def test_body_has_the_required_fields_and_a_top_level_system():
    messages = [{"role": "user", "content": "Hi"}]
    body = build_messages_body(messages, "qwen2.5:3b", 100, system="You are a pirate.", stop_sequences=["4."])
    assert body["model"] == "qwen2.5:3b"
    assert body["max_tokens"] == 100
    assert body["messages"] == messages
    assert body["system"] == "You are a pirate."  # next to model, not a message
    assert all(m["role"] != "system" for m in body["messages"])
    assert body["stop_sequences"] == ["4."]


def test_optional_fields_are_left_out():
    messages = [{"role": "user", "content": "Hi"}]
    assert build_messages_body(messages, "qwen2.5:3b", 100) == {
        "model": "qwen2.5:3b", "max_tokens": 100, "messages": messages,
    }
    # "" and [] have nothing to send either.
    body = build_messages_body(messages, "qwen2.5:3b", 100, system="", stop_sequences=[])
    assert "system" not in body and "stop_sequences" not in body


def test_system_role_in_messages_is_an_llm_error():
    first = [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "Hi"}]
    assert "system=" in raises_llm_error(build_messages_body, first, "qwen2.5:3b", 100)  # the fix is in the message
    # Mid-conversation too: new Claude models accept it after a user turn, but we reject it on purpose.
    later = [{"role": "user", "content": "Hi"}, {"role": "system", "content": "Be brief."}]
    raises_llm_error(build_messages_body, later, "qwen2.5:3b", 100)


# --- messages_create_raw goes through with_retries (Task 6), no network ---

def test_503_is_retried_then_the_answer_is_returned():
    """httpx.post is replaced for this test: a 503 with retry-after: 0 first (so no real wait), then a 200."""
    request = httpx.Request("POST", "http://test/v1/messages")
    answers = [
        httpx.Response(503, headers={"retry-after": "0"},
                       json={"type": "error", "error": {"type": "api_error", "message": "busy"}}, request=request),
        httpx.Response(200, json=message([{"type": "text", "text": "Hi!"}], "end_turn"), request=request),
    ]
    calls = []

    def fake_post(*args, **kwargs):
        calls.append(kwargs["json"])
        return answers.pop(0)

    real_post = messages_raw.httpx.post
    messages_raw.httpx.post = fake_post
    try:
        result = messages_create_raw([{"role": "user", "content": "Hi"}])
    finally:
        messages_raw.httpx.post = real_post  # put the real one back even when the test fails

    assert result.text == "Hi!"
    assert len(calls) == 2  # the 503, then the 200


def test_400_is_not_retried():
    request = httpx.Request("POST", "http://test/v1/messages")
    calls = []

    def fake_post(*args, **kwargs):
        calls.append(kwargs["json"])
        return httpx.Response(400, json={"type": "error", "error": {"type": "invalid_request_error",
                                                                    "message": "bad"}}, request=request)

    real_post = messages_raw.httpx.post
    messages_raw.httpx.post = fake_post
    try:
        message_text = raises_llm_error(messages_create_raw, [{"role": "user", "content": "Hi"}])
    finally:
        messages_raw.httpx.post = real_post

    assert "HTTP 400" in message_text
    assert len(calls) == 1


if __name__ == "__main__":
    tests = [f for name, f in dict(globals()).items() if name.startswith("test_")]
    for test in tests:
        test()
        print(f"OK  {test.__name__}")
    print(f"\n{len(tests)} tests passed")
