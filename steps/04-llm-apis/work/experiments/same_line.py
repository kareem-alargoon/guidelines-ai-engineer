"""The same line of code on every provider: only the env vars change (Step 04, Task 2).

Like Laravel's Mail::send(): MAIL_MAILER picks who sends, the app code stays the same.
Run from the work folder:  uv run python -m experiments.same_line
"""
from llm_client import LLMError
from providers import get_provider

MESSAGES = [
    {"role": "system", "content": "Answer in one short sentence."},  # Step 03 shape: system first
    {"role": "user", "content": "What is Laravel?"},
]

if __name__ == "__main__":
    try:
        provider = get_provider()
        result = provider.chat(MESSAGES, max_tokens=60)  # <- the same line for every provider
    except LLMError as e:
        print(f"LLMError: {e}")
    else:
        print(f"{provider.name} ({type(provider).__name__}): {result.text!r}")
        print(f"in: {result.input_tokens} | out: {result.output_tokens} | "
              f"{result.duration_seconds:.2f} s | stop_reason: {result.stop_reason}")
