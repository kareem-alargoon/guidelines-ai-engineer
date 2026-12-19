"""Quick checks for parse_sse_lines and parse_ndjson_lines. No Ollama needed.

The lines are shaped like the docs examples (note 02 part 2.4, note 05 part 3)
and like what Ollama really sent (experiments/raw_stream.py).
Run from the work folder:  uv run python test_streaming.py
"""
from contextlib import contextmanager
from types import SimpleNamespace

import httpx

import streaming
from llm_client import LLMError
from streaming import (StreamStats, parse_ndjson_lines, parse_sse_lines, stream_messages_sse,
                       stream_ollama_native, stream_with_sdk)

# The basic streaming example from the docs (04-anthropic-streaming.pdf p.6-7), shortened:
# every event is "event:" + "data:", then a blank line. Note the ping in the middle.
DOCS_SSE = [
    "event: message_start",
    'data: {"type": "message_start", "message": {"id": "msg_1nZdL29xx5MUA1yADyHTEsnR8uuvGzszyY", '
    '"type": "message", "role": "assistant", "content": [], "model": "claude-opus-5-5", '
    '"stop_reason": null, "stop_sequence": null, "usage": {"input_tokens": 25, "output_tokens": 1}}}',
    "",
    "event: content_block_start",
    'data: {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}}',
    "",
    "event: ping",
    'data: {"type": "ping"}',
    "",
    "event: content_block_delta",
    'data: {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "Hello"}}',
    "",
    "event: content_block_delta",
    'data: {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "!"}}',
    "",
    "event: content_block_stop",
    'data: {"type": "content_block_stop", "index": 0}',
    "",
    "event: message_delta",
    'data: {"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": null}, '
    '"usage": {"output_tokens": 15}}',
    "",
    "event: message_stop",
    'data: {"type": "message_stop"}',
    "",
]

# /api/chat lines, shaped like Ollama's real answer: text in message.content,
# the numbers only in the last chunk (done: true).
OLLAMA_NDJSON = [
    '{"model":"qwen2.5:3b","message":{"role":"assistant","content":"Hi"},"done":false}',
    '{"model":"qwen2.5:3b","message":{"role":"assistant","content":" there"},"done":false}',
    '{"model":"qwen2.5:3b","message":{"role":"assistant","content":""},"done":true,'
    '"done_reason":"stop","prompt_eval_count":31,"eval_count":2}',
]


def test_sse_docs_example_events_in_order():
    events = list(parse_sse_lines(DOCS_SSE))
    assert [e["type"] for e in events] == [
        "message_start", "content_block_start", "ping", "content_block_delta",
        "content_block_delta", "content_block_stop", "message_delta", "message_stop",
    ]


def test_sse_text_and_usage_can_be_read_from_the_events():
    events = list(parse_sse_lines(DOCS_SSE))
    text = "".join(
        e["delta"]["text"] for e in events
        if e["type"] == "content_block_delta" and e["delta"]["type"] == "text_delta"
    )
    assert text == "Hello!"
    assert events[0]["message"]["usage"]["input_tokens"] == 25  # message_start
    assert events[-2]["usage"]["output_tokens"] == 15  # message_delta (cumulative)
    assert events[-2]["delta"]["stop_reason"] == "end_turn"


def test_sse_unknown_event_type_is_yielded_not_an_error():
    # New event types may be added (versioning policy): the parser must not crash.
    lines = ["event: brand_new_event", 'data: {"type": "brand_new_event", "anything": [1, 2]}', ""]
    assert list(parse_sse_lines(lines)) == [{"type": "brand_new_event", "anything": [1, 2]}]


def test_sse_ping_is_a_normal_event():
    assert list(parse_sse_lines(["event: ping", 'data: {"type": "ping"}', ""])) == [{"type": "ping"}]


def test_sse_extra_blank_lines_make_no_empty_events():
    lines = ["", "", "event: ping", 'data: {"type": "ping"}', "", "", ""]
    assert list(parse_sse_lines(lines)) == [{"type": "ping"}]
    assert list(parse_sse_lines(["", "", ""])) == []


def test_sse_comment_lines_are_skipped():
    lines = [": keep-alive", "event: ping", 'data: {"type": "ping"}', ""]
    assert list(parse_sse_lines(lines)) == [{"type": "ping"}]


def test_sse_last_event_without_a_blank_line_after_it():
    lines = ["event: message_stop", 'data: {"type": "message_stop"}']  # stream ended, no ""
    assert list(parse_sse_lines(lines)) == [{"type": "message_stop"}]


def test_sse_type_comes_from_the_event_line_when_data_has_none():
    lines = ["event: error", 'data: {"error": {"type": "overloaded_error", "message": "Overloaded"}}', ""]
    [event] = parse_sse_lines(lines)
    assert event["type"] == "error"
    assert event["error"]["type"] == "overloaded_error"


def test_ndjson_text_and_numbers_from_the_last_chunk():
    chunks = list(parse_ndjson_lines(OLLAMA_NDJSON))
    assert len(chunks) == 3
    assert "".join(c["message"]["content"] for c in chunks) == "Hi there"
    last = chunks[-1]
    assert last["done"] is True
    assert (last["prompt_eval_count"], last["eval_count"], last["done_reason"]) == (31, 2, "stop")
    assert all(c["done"] is False for c in chunks[:-1])  # no numbers before the end


def test_ndjson_blank_lines_are_skipped():
    lines = ["", OLLAMA_NDJSON[0], "   ", OLLAMA_NDJSON[2], ""]
    assert len(list(parse_ndjson_lines(lines))) == 2


class FakeResponse:
    """Just enough of an httpx streaming response: a status code and the lines."""
    status_code = 200

    def __init__(self, lines: list[str]):
        self.lines = lines

    def iter_lines(self):
        return iter(self.lines)


@contextmanager
def fake_server(lines, sent: list[dict] | None = None):
    """Replace httpx.stream inside streaming.py with one that "sends" these lines. No network.

    lines can be any iterable, e.g. a generator that raises in the middle (a server that dies).
    sent, if given, records the keyword arguments of each call (json=body, ...).
    """
    @contextmanager
    def fake_stream(*args, **kwargs):  # same call shape as httpx.stream("POST", url, ...)
        if sent is not None:
            sent.append(kwargs)
        yield FakeResponse(lines)

    real_stream = streaming.httpx.stream
    streaming.httpx.stream = fake_stream
    try:
        yield
    finally:
        streaming.httpx.stream = real_stream  # always put the real one back


HI = [{"role": "user", "content": "Hi"}]


def test_sse_stream_ignores_unknown_events_and_fills_stats():
    lines = DOCS_SSE[:9] + ["event: brand_new_event", 'data: {"type": "brand_new_event"}', ""] + DOCS_SSE[9:]
    stats = StreamStats()
    with fake_server(lines):
        assert "".join(stream_messages_sse(HI, stats=stats)) == "Hello!"
    assert (stats.input_tokens, stats.output_tokens, stats.stop_reason) == (25, 15, "end_turn")


def test_sse_input_tokens_include_the_cache():
    # What Ollama really sent in Task 3: message_start has an estimate (10), message_delta the real
    # numbers, split like Anthropic's (1 new + 37 read from the cache). Task 8: the whole prompt = 38.
    lines = [
        "event: message_start",
        'data: {"type": "message_start", "message": {"content": [], "usage": {"input_tokens": 10, "output_tokens": 0}}}',
        "",
        "event: content_block_delta",
        'data: {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "Hi"}}',
        "",
        "event: message_delta",
        'data: {"type": "message_delta", "delta": {"stop_reason": "end_turn"}, '
        '"usage": {"input_tokens": 1, "cache_read_input_tokens": 37, "output_tokens": 2}}',
        "",
    ]
    stats = StreamStats()
    with fake_server(lines):
        assert "".join(stream_messages_sse(HI, stats=stats)) == "Hi"
    assert (stats.input_tokens, stats.output_tokens) == (38, 2)  # 1 + 37 + 0, not the 10 or the 1


def test_sse_error_event_is_an_llm_error():
    # The docs example (note 02 part 2.2): an error in the middle of a 200 OK stream.
    lines = DOCS_SSE[:12] + [
        "event: error",
        'data: {"type": "error", "error": {"type": "overloaded_error", "message": "Overloaded"}}',
        "",
    ]
    pieces = []
    with fake_server(lines):
        try:
            for piece in stream_messages_sse(HI):
                pieces.append(piece)
        except LLMError as e:
            assert "overloaded_error" in str(e)
        else:
            raise AssertionError("expected LLMError")
    assert pieces == ["Hello"]  # the text before the error still arrived


# --- Task 4: what provider.stream() relies on ---

def test_native_stream_sends_max_tokens_and_context_size_as_options():
    sent = []
    with fake_server(OLLAMA_NDJSON, sent):
        list(stream_ollama_native(HI, max_tokens=150, context_size=512))
    assert sent[0]["json"]["options"] == {"num_predict": 150, "num_ctx": 512}


def test_native_stream_without_options_sends_none():
    sent = []
    with fake_server(OLLAMA_NDJSON, sent):
        list(stream_ollama_native(HI))
    assert "options" not in sent[0]["json"]  # same body as in Task 3


def dies_after_first_chunk():
    """Lines from a server that sends one chunk, then closes the connection (Ollama quit)."""
    yield OLLAMA_NDJSON[0]
    raise httpx.ReadError("[WinError 10054] An existing connection was forcibly closed by the remote host")


def test_native_stream_dropped_mid_reply_is_an_llm_error():
    pieces = []
    with fake_server(dies_after_first_chunk()):
        try:
            for piece in stream_ollama_native(HI):
                pieces.append(piece)
        except LLMError as e:
            assert "dropped in the middle of the reply" in str(e)
        else:
            raise AssertionError("expected LLMError")
    assert len(pieces) == 1  # the first chunk still arrived


def fake_sdk_client(usage: SimpleNamespace) -> SimpleNamespace:
    """Stands in for anthropic.Anthropic: messages.stream(...) "sends" two pieces of text."""
    final = SimpleNamespace(usage=usage, stop_reason="end_turn")

    @contextmanager
    def stream(**kwargs):
        yield SimpleNamespace(text_stream=iter(["Hi", "!"]), get_final_message=lambda: final)

    return SimpleNamespace(messages=SimpleNamespace(stream=stream), base_url="http://fake")


def test_sdk_input_tokens_include_the_cache():
    # What Ollama really sent in Task 3: input 1, the rest read from the cache.
    usage = SimpleNamespace(input_tokens=1, output_tokens=19,
                            cache_read_input_tokens=33, cache_creation_input_tokens=None)
    stats = StreamStats()
    assert "".join(stream_with_sdk(fake_sdk_client(usage), HI, stats=stats)) == "Hi!"
    assert (stats.input_tokens, stats.output_tokens) == (34, 19)  # 1 + 33 + 0: the whole prompt


if __name__ == "__main__":
    tests = [f for name, f in dict(globals()).items() if name.startswith("test_")]
    for test in tests:
        test()
        print(f"OK  {test.__name__}")
    print(f"\n{len(tests)} tests passed")
