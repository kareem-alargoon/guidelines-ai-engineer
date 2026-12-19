"""Experiment: does Ollama cache the receipts system prompt by itself? (Step 04, Task 8)

The 15 receipts in order, same system prompt as model_eval, on /api/chat, no cache_control anywhere.
Prints prompt_eval_count and prompt_eval_cached_count for each, then the system prompt's own length,
and saves everything to experiments/results/ollama_cache.json.

Run from the work folder:  uv run python -m experiments.ollama_cache
"""
import json
from datetime import datetime
from pathlib import Path

import httpx

from llm_client import OLLAMA_URL, Role, chat, unload_model
from experiments.model_eval import SYSTEM_PROMPT, extract, load_receipts

MODEL = "qwen2.5:3b"
RESULTS_FILE = Path(__file__).parent / "results" / "ollama_cache.json"


def system_prompt_tokens() -> int:
    """The system prompt alone, in Qwen tokens (with the chat template around it, like in a real request)."""
    result = chat([{"role": Role.SYSTEM.value, "content": SYSTEM_PROMPT}], MODEL, temperature=0, max_tokens=1)
    return result.input_tokens


def main() -> None:
    # Ollama keeps the last prompt inside the loaded model. Unload it so receipt 1 starts with an empty cache.
    unload_model(MODEL)

    rows = []
    print(f"{'#':>3} {'lang':<6} {'prompt_eval':>11} {'cached':>7} {'new':>5}")
    for receipt in load_receipts():
        _, result = extract(receipt["text"], MODEL)  # system + receipt, temperature 0, format = schema
        row = {
            "id": receipt["id"],
            "language": receipt["language"],
            "prompt_eval_count": result.input_tokens,
            "prompt_eval_cached_count": result.cached_input_tokens,
            "new": result.input_tokens - result.cached_input_tokens,
            "output_tokens": result.output_tokens,
        }
        rows.append(row)
        print(f"{row['id']:>3} {row['language']:<6} {row['prompt_eval_count']:>11} "
              f"{row['prompt_eval_cached_count']:>7} {row['new']:>5}")

    system_tokens = system_prompt_tokens()  # last, so it doesn't warm the cache for receipt 1
    print(f"\nSystem prompt alone: {system_tokens} Qwen tokens (prompt_eval_count of a system-only request)")

    RESULTS_FILE.parent.mkdir(exist_ok=True)
    RESULTS_FILE.write_text(json.dumps({
        "date": datetime.now().isoformat(timespec="seconds"),
        "ollama_version": httpx.get(OLLAMA_URL + "/api/version").json()["version"],
        "model": MODEL,
        "system_prompt_tokens": system_tokens,
        "receipts": rows,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved to {RESULTS_FILE}")


if __name__ == "__main__":
    main()
