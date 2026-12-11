"""Step 04, Task 1: a prefill on Ollama's /v1/messages.

A prefill = an assistant message put last in messages: the model continues that text,
and the reply holds only the continuation. The docs example (04-anthropic-messages-api.pdf
p.4-5) runs on Claude Opus 4.5: max_tokens=1, and the reply is only "C" with
stop_reason "max_tokens". Does Ollama do the same?

Run from the work/ folder:  uv run python -m experiments.prefill
"""
from llm_client import LLMError
from messages_raw import messages_create_raw

QUESTION = "What is Latin for ant? (A) Apoidea, (B) Rhopalocera, (C) Formicidae"
PREFILL = "The answer is ("  # no space at the end: on Claude 4.5 a trailing space is a 400 error

RUNS = [
    # (label, messages, max_tokens)
    ("prefill, max_tokens=1 (the docs example)",
     [{"role": "user", "content": QUESTION}, {"role": "assistant", "content": PREFILL}], 1),
    ("prefill, max_tokens=30",
     [{"role": "user", "content": QUESTION}, {"role": "assistant", "content": PREFILL}], 30),
    # Control: the same question without a prefill, so the last message is the user's.
    ("no prefill, max_tokens=30",
     [{"role": "user", "content": QUESTION}], 30),
]


def main() -> None:
    for label, messages, max_tokens in RUNS:
        print(f"--- {label}")
        try:
            result = messages_create_raw(messages, max_tokens=max_tokens)
        except LLMError as e:
            print(f"LLMError: {e}\n")
            continue
        print(f"reply:       {result.text!r}")
        if messages[-1]["role"] == "assistant":
            # The reply holds only the continuation: join it to the prefill yourself.
            print(f"full answer: {messages[-1]['content'] + result.text!r}")
        print(f"stop_reason: {result.stop_reason} | output_tokens: {result.output_tokens}\n")


if __name__ == "__main__":
    main()
