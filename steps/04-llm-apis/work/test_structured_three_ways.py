"""Quick checks for to_outcome() in experiments/structured_three_ways.py. No Ollama needed.

Run from the work folder:  uv run python test_structured_three_ways.py
"""
import json
from types import SimpleNamespace

from experiments.structured_three_ways import GROUNDING, SYSTEM_PROMPT, Receipt, extract_messages, to_outcome
from llm_client import ChatResult

GOOD = {"vendor": "Green Basket Market", "date": "2026-11-02", "total": 120.5, "currency": "EGP"}


def reply(text: str, stop_reason: str = "stop") -> ChatResult:
    return ChatResult(text=text, input_tokens=100, output_tokens=30, duration_seconds=1.0, stop_reason=stop_reason)


def with_changes(**changes) -> str:
    return json.dumps({**GOOD, **changes})


def error_types(outcome) -> set[tuple]:
    """{(field, error type)}, e.g. {("currency", "literal_error")}. () = the whole reply."""
    return {(e["loc"][0] if e["loc"] else (), e["type"]) for e in outcome.errors}


def test_valid_receipt():
    outcome = to_outcome(reply(json.dumps(GOOD)))
    assert outcome.receipt is not None
    assert outcome.receipt.total == 120.5
    assert outcome.errors is None
    assert outcome.stop_reason == "stop"


def test_truncated_native_and_messages_api():
    for stop_reason in ("length", "max_tokens"):
        outcome = to_outcome(reply('{"vendor": "Gre', stop_reason))
        assert outcome.receipt is None
        assert outcome.errors is None  # not parsed at all
        assert outcome.stop_reason == "max_tokens"


def test_truncated_wins_even_if_text_is_valid():
    # The stop reason is checked first: a cut reply is never trusted.
    assert to_outcome(reply(json.dumps(GOOD), "length")).receipt is None


def test_currency_not_in_literal():
    outcome = to_outcome(reply(with_changes(currency="LE")))
    assert outcome.receipt is None
    assert error_types(outcome) == {("currency", "literal_error")}


def test_currency_lowercase_is_rejected_now():
    # Step 03's score() accepted "egp" with .upper(); the Literal rejects it before score() runs.
    assert error_types(to_outcome(reply(with_changes(currency="egp")))) == {("currency", "literal_error")}


def test_negative_total():
    assert error_types(to_outcome(reply(with_changes(total=-5)))) == {("total", "greater_than_equal")}


def test_extra_key_is_forbidden():
    assert error_types(to_outcome(reply(with_changes(tip=1)))) == {("tip", "extra_forbidden")}


def test_all_errors_at_once():
    outcome = to_outcome(reply(with_changes(total=-5, currency="LE", tip=1)))
    assert len(outcome.errors) == 3


def test_not_json():
    outcome = to_outcome(reply("It seems like you've provided some information about a receipt."))
    assert error_types(outcome) == {((), "json_invalid")}


def test_errors_have_no_docs_url():
    outcome = to_outcome(reply(with_changes(currency="LE")))
    assert "url" not in outcome.errors[0]


class FakeClient:
    """Stands in for anthropic.Anthropic: keeps the request, returns a Message-shaped object."""

    def __init__(self, text: str, stop_reason: str = "end_turn", cache_read: int | None = None):
        self.request = None
        usage = SimpleNamespace(input_tokens=10, output_tokens=30,
                                cache_read_input_tokens=cache_read, cache_creation_input_tokens=None)
        self.reply = SimpleNamespace(content=[SimpleNamespace(type="text", text=text)],
                                     usage=usage, stop_reason=stop_reason)
        self.messages = self  # so client.messages.create(...) lands on create() below

    def create(self, **request):
        self.request = request
        return self.reply


def test_b_sends_the_schema_in_output_config_only():
    client = FakeClient(json.dumps(GOOD))
    outcome = extract_messages(client, "RECEIPT TEXT", "qwen2.5:3b", ground_schema=False)
    assert client.request["output_config"] == {"format": {"type": "json_schema", "schema": Receipt.model_json_schema()}}
    assert client.request["system"] == SYSTEM_PROMPT
    assert client.request["messages"] == [{"role": "user", "content": "RECEIPT TEXT"}]
    assert client.request["extra_body"] == {"temperature": 0}
    assert "temperature" not in client.request  # the SDK would raise TypeError
    assert outcome.receipt is not None


def test_c_adds_the_schema_to_the_system_prompt():
    client = FakeClient(json.dumps(GOOD))
    extract_messages(client, "RECEIPT TEXT", "qwen2.5:3b", ground_schema=True)
    assert client.request["system"].startswith(SYSTEM_PROMPT + GROUNDING)
    assert '"minimum": 0' in client.request["system"]
    assert "output_config" in client.request  # C is B plus the prompt, not instead of it


def test_messages_input_tokens_include_cache_reads():
    client = FakeClient(json.dumps(GOOD), cache_read=300)
    assert extract_messages(client, "x", "m", ground_schema=True).result.input_tokens == 310


def test_messages_max_tokens_outcome():
    outcome = extract_messages(FakeClient('{"store_name": "GRE', "max_tokens"), "x", "m", ground_schema=False)
    assert outcome.stop_reason == "max_tokens"
    assert outcome.receipt is None and outcome.errors is None


if __name__ == "__main__":
    tests = [f for name, f in dict(globals()).items() if name.startswith("test_")]
    for test in tests:
        test()
        print(f"OK  {test.__name__}")
    print(f"\n{len(tests)} tests passed")
