"""Experiment: how long until the first word? Non-streaming vs 3 streaming ways (Step 04, Task 3).

Same long-answer prompt, warm model, 5 runs per way. Prints a table of averages
and saves every run to experiments/results/ttft.json.

Run from the work folder:  uv run python -m experiments.ttft
"""
import json
import time
from datetime import datetime
from pathlib import Path

import anthropic

from llm_client import OLLAMA_URL, TIMEOUT_SECONDS, chat, load_model
from streaming import StreamStats, stream_messages_sse, stream_ollama_native, stream_with_sdk

MODEL = "qwen2.5:3b"
PROMPT = "Write about 300 words about the history of the Nile."
MESSAGES = [{"role": "user", "content": PROMPT}]
RUNS = 5
RESULTS_FILE = Path(__file__).parent / "results" / "ttft.json"

client = anthropic.Anthropic(base_url=OLLAMA_URL, api_key="ollama", timeout=TIMEOUT_SECONDS)


def run_non_streaming() -> dict:
    start = time.perf_counter()
    result = chat(MESSAGES, MODEL)
    total = time.perf_counter() - start
    # Nothing arrives before the whole answer, so the first word comes at the very end.
    return {"ttft": total, "total": total, "output_tokens": result.output_tokens}


def run_stream(stream_function, *args) -> dict:
    stats = StreamStats()
    for _ in stream_function(*args, stats=stats):
        pass  # read the whole stream; stats is filled when it ends
    return {"ttft": stats.ttft_seconds, "total": stats.total_seconds, "output_tokens": stats.output_tokens}


WAYS = {
    "non_streaming": lambda: run_non_streaming(),
    "ollama_native": lambda: run_stream(stream_ollama_native, MESSAGES, MODEL),
    "messages_sse": lambda: run_stream(stream_messages_sse, MESSAGES, MODEL),
    "sdk": lambda: run_stream(stream_with_sdk, client, MESSAGES, MODEL),
}


def average(runs: list[dict], key: str) -> float:
    return sum(run[key] for run in runs) / len(runs)


if __name__ == "__main__":
    print(f"Loading {MODEL} (warm-up)...")
    load_model(MODEL)  # otherwise the first run pays for loading the model from disk

    results = {}
    for name, run_once in WAYS.items():
        runs = []
        for i in range(1, RUNS + 1):
            run = run_once()
            runs.append(run)
            print(f"{name:14} run {i}: ttft {run['ttft']:6.2f} s | total {run['total']:6.2f} s | "
                  f"{run['output_tokens']} tokens")
        results[name] = runs

    print(f"\nAverages over {RUNS} runs:")
    print(f"{'way':14} | {'ttft (s)':>8} | {'total (s)':>9} | {'out tokens':>10}")
    print("-" * 52)
    averages = {}
    for name, runs in results.items():
        averages[name] = {key: round(average(runs, key), 3) for key in ("ttft", "total", "output_tokens")}
        a = averages[name]
        print(f"{name:14} | {a['ttft']:8.2f} | {a['total']:9.2f} | {a['output_tokens']:10.0f}")

    RESULTS_FILE.parent.mkdir(exist_ok=True)
    RESULTS_FILE.write_text(json.dumps({
        "date": datetime.now().isoformat(timespec="seconds"),
        "model": MODEL,
        "prompt": PROMPT,
        "runs_per_way": RUNS,
        "averages": averages,
        "runs": results,
    }, indent=2), encoding="utf-8")
    print(f"\nSaved to {RESULTS_FILE}")
