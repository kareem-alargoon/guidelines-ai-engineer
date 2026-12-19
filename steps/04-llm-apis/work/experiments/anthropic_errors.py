"""AnthropicProvider errors: every SDK exception comes out as an LLMError (Step 04, Task 2).

Run from the work folder twice: once with Ollama running, once after quitting it.
    uv run python -m experiments.anthropic_errors
"""
import time

from llm_client import LLMError
from providers import AnthropicProvider

OLLAMA = "http://127.0.0.1:11434"


def try_chat(name: str, provider: AnthropicProvider) -> None:
    """Send "Hi", then print how long it took and the error (or the answer)."""
    start = time.perf_counter()
    try:
        result = provider.chat([{"role": "user", "content": "Hi"}], max_tokens=20)
        print(f"{name}: {time.perf_counter() - start:.1f} s -> answer: {result.text!r}")
    except LLMError as e:
        print(f"{name}: {time.perf_counter() - start:.1f} s -> LLMError: {e}")
        # `raise ... from e` keeps the SDK exception here: the cause of our LLMError.
        print(f"    caused by: {type(e.__cause__).__name__}")


if __name__ == "__main__":
    try_chat("model not pulled", AnthropicProvider("qwen9:1b", api_key="ollama", base_url=OLLAMA))
    try_chat("qwen2.5:3b", AnthropicProvider("qwen2.5:3b", api_key="ollama", base_url=OLLAMA))
