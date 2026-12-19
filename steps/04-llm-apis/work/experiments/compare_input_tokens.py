"""Step 04, Task 1: the same prompt through /api/chat and /v1/messages. Same input tokens?

Ollama's prompt cache changes what /v1/messages reports as input_tokens (only the part
NOT read from the cache, like Anthropic), so this script controls the cache:
unload the model first (empty cache), then run A, B and C in this order.

Run from the work/ folder:  uv run python -m experiments.compare_input_tokens
"""
from llm_client import ChatResult, chat, unload_model
from messages_raw import messages_create_raw

MODEL = "qwen2.5:3b"
SYSTEM = "You are a helpful assistant. Answer in one short sentence."
QUESTION = "What is the capital of Egypt?"
MAX_TOKENS = 30


def ask_messages_api() -> ChatResult:
    """/v1/messages: the system prompt is a top-level field."""
    return messages_create_raw([{"role": "user", "content": QUESTION}],
                               model=MODEL, max_tokens=MAX_TOKENS, system=SYSTEM)


def ask_native_chat() -> ChatResult:
    """/api/chat: the system prompt is the first message."""
    return chat([{"role": "system", "content": SYSTEM}, {"role": "user", "content": QUESTION}],
                MODEL, max_tokens=MAX_TOKENS)


def main() -> None:
    # keep_alive=0: the model leaves memory, and its prompt cache goes with it.
    unload_model(MODEL)
    print(f"Unloaded {MODEL}: the prompt cache is empty.\n")

    runs = [
        ("A", "/v1/messages", "empty", ask_messages_api()),
        ("B", "/api/chat", "filled by A", ask_native_chat()),
        ("C", "/v1/messages", "filled by A and B", ask_messages_api()),
    ]

    print(f"{'run':<4} {'endpoint':<13} {'cache before':<18} {'input_tokens':>12} {'output_tokens':>13} "
          f"{'seconds':>8}  stop_reason")
    for name, endpoint, cache, result in runs:
        print(f"{name:<4} {endpoint:<13} {cache:<18} {result.input_tokens:>12} {result.output_tokens:>13} "
              f"{result.duration_seconds:>8.2f}  {result.stop_reason}")

    print("\nAnswers:")
    for name, _, _, result in runs:
        print(f"  {name}: {result.text!r}")
    # Only /api/chat reports the load time. If it is ~0 here, A already loaded the model.
    print(f"\nB load_seconds (from /api/chat): {runs[1][3].load_seconds:.2f}")


if __name__ == "__main__":
    main()
