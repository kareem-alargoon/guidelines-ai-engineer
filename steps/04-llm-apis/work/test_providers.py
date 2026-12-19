"""Quick checks for parse_openai_response, get_provider and UnsupportedParameterError (Step 03),
and AnthropicProvider with its helpers (Step 04, Task 2). No Ollama needed: nothing goes over the network.

Run from the work folder:  python test_providers.py
"""
import os
from contextlib import contextmanager
from types import SimpleNamespace

from llm_client import LLMError
from providers import (
    AnthropicProvider,
    OllamaProvider,
    OpenAICompatibleProvider,
    UnsupportedParameterError,
    describe_status_error,
    get_provider,
    parse_anthropic_message,
    parse_openai_response,
    split_system,
)


def openai_response(content: str | None, finish_reason: str, usage: dict | None = None) -> dict:
    """A response shaped like Ollama's /v1/chat/completions (captured in Task 5)."""
    data = {
        "id": "chatcmpl-730",
        "object": "chat.completion",
        "model": "qwen2.5:3b",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": finish_reason,
            }
        ],
    }
    if usage is not None:
        data["usage"] = usage
    return data


USAGE = {"prompt_tokens": 35, "prompt_tokens_details": {"cached_tokens": 34}, "completion_tokens": 4, "total_tokens": 39}


# --- parse_openai_response(): pure mapping, no network ---

def test_normal_answer_is_mapped():
    result = parse_openai_response(openai_response("Hi there!", "stop", USAGE), duration_seconds=0.42)
    assert result.text == "Hi there!"
    assert result.input_tokens == 35
    assert result.output_tokens == 4
    assert result.stop_reason == "stop"
    assert result.duration_seconds == 0.42  # the one we measured
    # No timing breakdown in the OpenAI response, so these stay at their defaults.
    assert result.load_seconds == 0.0 and result.eval_seconds == 0.0
    assert result.output_tokens_per_second == 0.0


def test_cut_by_max_tokens():
    # finish_reason "length", even when the text looks complete.
    cut_usage = {"prompt_tokens": 35, "completion_tokens": 3, "total_tokens": 38}
    result = parse_openai_response(openai_response("Hi there!", "length", cut_usage), duration_seconds=0.3)
    assert result.stop_reason == "length"
    assert result.output_tokens == 3


def test_no_usage_block():
    # Tokens fall back to 0 instead of crashing.
    result = parse_openai_response(openai_response("Hi", "stop"), duration_seconds=0.1)
    assert result.input_tokens == 0 and result.output_tokens == 0


def test_null_content_from_a_tool_call():
    result = parse_openai_response(openai_response(None, "tool_calls", USAGE), duration_seconds=0.1)
    assert result.text == ""
    assert result.stop_reason == "tool_calls"


def test_empty_choices_is_an_llm_error():
    # A clear LLMError, not an IndexError.
    try:
        parse_openai_response({"choices": [], "usage": USAGE}, duration_seconds=0.1)
    except LLMError as e:
        assert "No choices" in str(e)
    else:
        raise AssertionError("Empty choices should raise LLMError")


# --- get_provider(): the factory reads env vars ---

ENV_VARS = ("LLM_PROVIDER", "LLM_MODEL", "LLM_BASE_URL", "LLM_API_KEY", "LLM_ALLOW_SAMPLING_PARAMS")


def provider_from_env(context_size: int | None = None, **env: str):
    """Call get_provider() with only these LLM_* vars set, then restore the real environment."""
    saved = {name: os.environ.get(name) for name in ENV_VARS}
    try:
        for name in ENV_VARS:
            os.environ.pop(name, None)
        os.environ.update(env)
        return get_provider(context_size)
    finally:
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def raises_llm_error(**env: str) -> str:
    """Return the LLMError message get_provider() raises for this env, or fail."""
    try:
        provider_from_env(**env)
    except LLMError as e:
        return str(e)
    raise AssertionError(f"Expected LLMError for {env}")


def test_default_is_ollama():
    provider = provider_from_env()
    assert isinstance(provider, OllamaProvider)
    assert provider.model == "qwen2.5:3b"


def test_openai_compat_with_everything_set():
    # No request is sent, only the object is built.
    provider = provider_from_env(LLM_PROVIDER=" OpenAI_Compat ", LLM_MODEL="qwen2.5-3b-8k",
                                 LLM_BASE_URL="http://127.0.0.1:11434/v1/", LLM_API_KEY="ollama")
    assert isinstance(provider, OpenAICompatibleProvider)
    assert provider.model == "qwen2.5-3b-8k"
    assert provider.base_url == "http://127.0.0.1:11434/v1"  # trailing slash removed


def test_openai_compat_needs_key_and_url():
    assert "LLM_API_KEY" in raises_llm_error(LLM_PROVIDER="openai_compat", LLM_BASE_URL="http://127.0.0.1:11434/v1")
    assert "LLM_BASE_URL" in raises_llm_error(LLM_PROVIDER="openai_compat", LLM_API_KEY="ollama")


def test_unknown_provider_lists_the_allowed_values():
    message = raises_llm_error(LLM_PROVIDER="olama")
    assert "'olama'" in message and "ollama" in message and "openai_compat" in message
    assert "anthropic" in message


def test_anthropic_from_env_on_ollama():
    # No request is sent, only the object (and its SDK client) is built.
    provider = provider_from_env(LLM_PROVIDER="anthropic", LLM_BASE_URL="http://127.0.0.1:11434",
                                 LLM_API_KEY="ollama", LLM_ALLOW_SAMPLING_PARAMS="1")
    assert isinstance(provider, AnthropicProvider)
    assert provider.model == "qwen2.5:3b"
    assert provider.base_url == "http://127.0.0.1:11434"
    assert provider.allow_sampling_params is True


def test_anthropic_from_env_defaults_to_real_claude_without_sampling():
    provider = provider_from_env(LLM_PROVIDER="anthropic", LLM_MODEL="claude-haiku-5-5", LLM_API_KEY="sk-ant-test")
    assert provider.base_url == "https://api.anthropic.com"  # no LLM_BASE_URL
    assert provider.allow_sampling_params is False  # no LLM_ALLOW_SAMPLING_PARAMS


def test_anthropic_needs_a_key():
    assert "LLM_API_KEY" in raises_llm_error(LLM_PROVIDER="anthropic", LLM_BASE_URL="http://127.0.0.1:11434")


def test_context_size_over_openai_api_fails_in_constructor():
    try:
        OpenAICompatibleProvider("http://127.0.0.1:11434/v1", "ollama", "qwen2.5:3b", context_size=8192)
    except UnsupportedParameterError as e:
        assert "Modelfile" in str(e)  # the message gives the fix
        assert isinstance(e, LLMError)  # one except LLMError still catches it
    else:
        raise AssertionError("context_size should raise UnsupportedParameterError")


# --- split_system(): the system prompt comes out of the list (Step 04, Task 2) ---

SYSTEM_MESSAGE = {"role": "system", "content": "Be brief."}
USER_MESSAGE = {"role": "user", "content": "Hi"}


def test_split_system_takes_the_first_system_message_out():
    system, rest = split_system([SYSTEM_MESSAGE, USER_MESSAGE])
    assert system == "Be brief."
    assert rest == [USER_MESSAGE]


def test_split_system_without_a_system_message():
    system, rest = split_system([USER_MESSAGE])
    assert system is None
    assert rest == [USER_MESSAGE]


def test_split_system_empty_list():
    assert split_system([]) == (None, [])


def test_split_system_does_not_change_the_callers_list():
    history = [SYSTEM_MESSAGE, USER_MESSAGE]
    split_system(history)
    assert history == [SYSTEM_MESSAGE, USER_MESSAGE]


def test_split_system_joins_leading_system_messages():
    # chat_cli after /summarize: the prompt, then the summary, then the conversation (Task 4).
    summary = {"role": "system", "content": "Summary: the user is Kareem."}
    system, rest = split_system([SYSTEM_MESSAGE, summary, USER_MESSAGE])
    assert system == "Be brief.\n\nSummary: the user is Kareem."
    assert rest == [USER_MESSAGE]


def test_split_system_in_the_middle_is_an_llm_error():
    try:
        split_system([USER_MESSAGE, SYSTEM_MESSAGE])
    except LLMError as e:
        assert "first message" in str(e)
    else:
        raise AssertionError("A system message after the first should raise LLMError")


# --- parse_anthropic_message(): SDK Message -> ChatResult, no network ---

def fake_message(content: list, stop_reason: str | None = "end_turn",
                 input_tokens: int = 23, output_tokens: int = 25) -> SimpleNamespace:
    """An object shaped like the SDK's Message (seen in the REPL, Task 2 step 1): attributes, not keys."""
    return SimpleNamespace(
        content=content,
        usage=SimpleNamespace(input_tokens=input_tokens, output_tokens=output_tokens),
        stop_reason=stop_reason,
    )


def text_block(text: str) -> SimpleNamespace:
    return SimpleNamespace(type="text", text=text)


def test_anthropic_normal_answer_is_mapped():
    result = parse_anthropic_message(fake_message([text_block("Laravel is a PHP framework.")]), duration_seconds=0.8)
    assert result.text == "Laravel is a PHP framework."
    assert result.input_tokens == 23
    assert result.output_tokens == 25
    assert result.stop_reason == "end_turn"
    assert result.duration_seconds == 0.8


def test_anthropic_cache_parts_are_added_up():
    # Task 8: Anthropic's parts are separate. Ollama's /v1/messages sent input 1 + cache_read 33 (Task 3).
    message = fake_message([text_block("Hi")], input_tokens=1)
    message.usage.cache_read_input_tokens = 33
    message.usage.cache_creation_input_tokens = None  # the SDK gives None when the server sends nothing
    result = parse_anthropic_message(message, duration_seconds=0.1)
    assert result.input_tokens == 34  # the whole prompt, like Ollama's prompt_eval_count
    assert result.cached_input_tokens == 33


def test_anthropic_no_cache_fields_means_zero_cached():
    result = parse_anthropic_message(fake_message([text_block("Hi")]), duration_seconds=0.1)
    assert result.cached_input_tokens == 0


def test_anthropic_thinking_block_first_is_skipped():
    # A thinking block has no .text at all: content[0].text would raise AttributeError.
    thinking = SimpleNamespace(type="thinking", thinking="The user asks about Laravel...")
    result = parse_anthropic_message(fake_message([thinking, text_block("A PHP framework.")]), duration_seconds=0.1)
    assert result.text == "A PHP framework."


def test_anthropic_no_text_block_gives_empty_text():
    tool_use = SimpleNamespace(type="tool_use", name="get_weather", input={"city": "Cairo"})
    result = parse_anthropic_message(fake_message([tool_use], stop_reason="tool_use"), duration_seconds=0.1)
    assert result.text == ""
    assert result.stop_reason == "tool_use"


def test_anthropic_missing_stop_reason_is_unknown():
    result = parse_anthropic_message(fake_message([text_block("Hi")], stop_reason=None), duration_seconds=0.1)
    assert result.stop_reason == "unknown"


# --- AnthropicProvider.chat(): checks and mapping, no network ---

# Nothing listens on port 1: if a check ran after the request, we'd get a connection error instead.
NO_SERVER = "http://127.0.0.1:1"


def raises_unsupported(provider: AnthropicProvider, **kwargs) -> str:
    """Return the UnsupportedParameterError message chat() raises for these kwargs, or fail."""
    try:
        provider.chat([USER_MESSAGE], **kwargs)
    except UnsupportedParameterError as e:
        return str(e)
    raise AssertionError(f"Expected UnsupportedParameterError for {kwargs}")


def test_anthropic_seed_is_unsupported():
    provider = AnthropicProvider("qwen2.5:3b", api_key="ollama", base_url=NO_SERVER)
    assert "seed" in raises_unsupported(provider, seed=42)


def test_anthropic_temperature_is_refused_by_default_before_sending():
    provider = AnthropicProvider("qwen2.5:3b", api_key="ollama", base_url=NO_SERVER)
    message = raises_unsupported(provider, temperature=0)
    assert "allow_sampling_params" in message  # the message gives the fix


def fake_client(sent: list[dict]) -> SimpleNamespace:
    """Stands in for anthropic.Anthropic: records each create(**kwargs) and returns a fake Message.

    Like Http::fake() in Laravel: no request goes out, and the test checks what would have been sent.
    """
    def create(**kwargs):
        sent.append(kwargs)
        return fake_message([text_block("Hi!")])

    return SimpleNamespace(messages=SimpleNamespace(create=create))


def test_anthropic_request_mapping():
    sent = []
    provider = AnthropicProvider("qwen2.5:3b", api_key="ollama", base_url=NO_SERVER)
    provider.client = fake_client(sent)

    result = provider.chat([SYSTEM_MESSAGE, USER_MESSAGE], stop=["\n\n"])

    assert result.text == "Hi!"
    request = sent[0]
    assert request["system"] == "Be brief."  # out of the list...
    assert request["messages"] == [USER_MESSAGE]  # ...and only the rest is sent
    assert request["max_tokens"] == 1024  # default_max_tokens, because it's required
    assert request["stop_sequences"] == ["\n\n"]  # stop -> stop_sequences
    assert "temperature" not in request and "stop" not in request


def test_anthropic_without_system_and_with_max_tokens():
    sent = []
    provider = AnthropicProvider("qwen2.5:3b", api_key="ollama", base_url=NO_SERVER)
    provider.client = fake_client(sent)

    provider.chat([USER_MESSAGE], max_tokens=0)

    assert "system" not in sent[0] and "stop_sequences" not in sent[0]
    assert sent[0]["max_tokens"] == 0  # 0 is kept, not replaced by the default


def test_anthropic_temperature_sent_when_allowed():
    sent = []
    provider = AnthropicProvider("qwen2.5:3b", api_key="ollama", base_url=NO_SERVER, allow_sampling_params=True)
    provider.client = fake_client(sent)

    provider.chat([USER_MESSAGE], temperature=0)

    assert "temperature" not in sent[0]  # create() has no temperature kwarg in anthropic 2.20 (TypeError)
    assert sent[0]["extra_body"] == {"temperature": 0}


def test_anthropic_max_retries_goes_to_the_sdk_client():
    assert AnthropicProvider("qwen2.5:3b", api_key="ollama", base_url=NO_SERVER).client.max_retries == 2
    assert AnthropicProvider("qwen2.5:3b", api_key="ollama", base_url=NO_SERVER, max_retries=0).client.max_retries == 0


# --- describe_status_error(): one line for an SDK error, no network ---

def fake_status_error(request_id: str | None, body: object) -> SimpleNamespace:
    """Shaped like anthropic.APIStatusError (the attributes describe_status_error reads)."""
    return SimpleNamespace(status_code=404, type="not_found_error", api_message="model 'qwen9:1b' not found",
                           request_id=request_id, body=body)


# The 404 body Ollama sent in Task 1: request_id is in the body, not in a header.
OLLAMA_404_BODY = {"type": "error", "error": {"type": "not_found_error", "message": "model 'qwen9:1b' not found"},
                   "request_id": "req_from_body"}


def test_status_error_line():
    text = describe_status_error(fake_status_error("req_from_header", OLLAMA_404_BODY))
    assert text == "HTTP 404 not_found_error: model 'qwen9:1b' not found (request_id: req_from_header)"


def test_status_error_request_id_from_the_body():
    # Ollama: no request-id header, so error.request_id is None.
    text = describe_status_error(fake_status_error(None, OLLAMA_404_BODY))
    assert text.endswith("(request_id: req_from_body)")


def test_status_error_without_request_id():
    # A body that isn't JSON (e.g. an HTML page from a proxy) comes as a plain string.
    text = describe_status_error(fake_status_error(None, "<html>Not Found</html>"))
    assert "request_id" not in text


# --- stream() (Step 04, Task 4) ---

def test_context_size_goes_to_ollama_only():
    assert provider_from_env(context_size=512).context_size == 512
    claude = provider_from_env(context_size=512, LLM_PROVIDER="anthropic", LLM_API_KEY="ollama")
    assert claude.context_size is None  # the server decides the window


def test_openai_compat_stream_is_unsupported():
    provider = OpenAICompatibleProvider("http://127.0.0.1:11434/v1", "ollama", "qwen2.5:3b")
    try:
        provider.stream([USER_MESSAGE])
    except UnsupportedParameterError as e:
        assert "streaming" in str(e)
    else:
        raise AssertionError("expected UnsupportedParameterError")


def test_anthropic_stream_sends_the_system_prompt_apart():
    sent = []

    @contextmanager
    def stream(**kwargs):
        sent.append(kwargs)
        final = SimpleNamespace(usage=SimpleNamespace(input_tokens=5, output_tokens=2), stop_reason="end_turn")
        yield SimpleNamespace(text_stream=iter(["Hi", "!"]), get_final_message=lambda: final)

    provider = AnthropicProvider("qwen2.5:3b", api_key="ollama", base_url=NO_SERVER)
    provider.client = SimpleNamespace(messages=SimpleNamespace(stream=stream), base_url=NO_SERVER)

    assert "".join(provider.stream([SYSTEM_MESSAGE, USER_MESSAGE], max_tokens=150)) == "Hi!"
    assert sent[0]["system"] == "Be brief."  # split_system, like chat()
    assert sent[0]["messages"] == [USER_MESSAGE]
    assert sent[0]["max_tokens"] == 150


if __name__ == "__main__":
    tests = [f for name, f in dict(globals()).items() if name.startswith("test_")]
    for test in tests:
        test()
        print(f"OK  {test.__name__}")
    print(f"\n{len(tests)} tests passed")
