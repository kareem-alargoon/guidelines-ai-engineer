"""Step 04, Task 7: the Step 03 receipts, async, with N queue workers.

Run from the work/ folder:  uv run python -m experiments.async_eval
"""
import asyncio
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from statistics import mean

import httpx

from experiments.model_eval import FIELDS, MAX_TOKENS, SYSTEM_PROMPT, load_receipts, percent, score
from experiments.structured_three_ways import ExtractionOutcome, Receipt, to_outcome
from llm_client import OLLAMA_URL, ChatResult, convert_from_nanoseconds_to_seconds

MODEL = "qwen2.5:3b"
MACHINE = "company laptop (Intel Core Ultra 7 255H, 32 GB, Intel Arc 140T iGPU)"
WORKER_COUNTS = (1, 2, 4, 8)
# Longer than llm_client's 120 s: with 8 workers a request may wait in Ollama's queue first.
TIMEOUT_SECONDS = 300
RESULTS_DIR = Path(__file__).parent / "results"


def results_file(label: str) -> Path:
    """async_eval.json, or async_eval_<label>.json for an extra run (e.g. after changing OLLAMA_NUM_PARALLEL)."""
    return RESULTS_DIR / (f"async_eval_{label}.json" if label else "async_eval.json")


async def extract_async(client: httpx.AsyncClient, text: str, model: str) -> ExtractionOutcome:
    """One receipt on Ollama's native /api/chat: Step 03's prompt (with the field rules) + the schema as format."""
    body = {
        "model": model,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": text}],
        "stream": False,
        "format": Receipt.model_json_schema(),
        "options": {"temperature": 0, "num_predict": MAX_TOKENS},
    }
    start = time.perf_counter()
    response = await client.post("/api/chat", json=body)
    response.raise_for_status()
    data = response.json()
    result = ChatResult(
        text=data["message"]["content"],
        input_tokens=data.get("prompt_eval_count", 0),
        output_tokens=data.get("eval_count", 0),
        duration_seconds=time.perf_counter() - start,  # wall clock: includes waiting in Ollama's queue
        stop_reason=data.get("done_reason", "unknown"),
        eval_seconds=convert_from_nanoseconds_to_seconds(data.get("eval_duration", 0)),
    )
    return to_outcome(result)


def outcome_row(receipt: dict, outcome: ExtractionOutcome) -> dict:
    """A receipt that got a reply: scored with Step 03's score()."""
    scores = score(outcome.receipt, receipt["expected"])
    r = outcome.result
    return {
        "id": receipt["id"],
        "language": receipt["language"],
        "error": None,
        "valid": outcome.receipt is not None,
        "stop_reason": outcome.stop_reason,
        "scores": scores,
        "all_correct": all(scores.values()),
        "predicted": outcome.receipt.model_dump() if outcome.receipt else None,
        "latency_seconds": round(r.duration_seconds, 2),
        "output_tokens": r.output_tokens,
        "eval_seconds": round(r.eval_seconds, 3),
    }


def failed_row(receipt: dict, error: Exception) -> dict:
    """A receipt whose request raised: recorded as a failure, every field wrong."""
    scores = score(None, receipt["expected"])
    return {
        "id": receipt["id"],
        "language": receipt["language"],
        "error": f"{type(error).__name__}: {error}",
        "valid": False,
        "stop_reason": "error",
        "scores": scores,
        "all_correct": False,
        "predicted": None,
        "latency_seconds": None,
        "output_tokens": 0,
        "eval_seconds": 0.0,
    }


async def evaluate_one(receipt: dict, client: httpx.AsyncClient, model: str) -> dict:
    """Never raises: a failed request becomes a failed row, so one bad receipt can't stop the others."""
    try:
        outcome = await extract_async(client, receipt["text"], model)
    except Exception as e:
        return failed_row(receipt, e)
    return outcome_row(receipt, outcome)


async def producer(queue: asyncio.Queue, receipts: list[dict], workers: int) -> None:
    """Puts (index, receipt) for every receipt, then one None (sentinel) per worker."""
    for index, receipt in enumerate(receipts):
        await queue.put((index, receipt))
    for _ in range(workers):
        await queue.put(None)


async def consumer(queue: asyncio.Queue, results: list, client: httpx.AsyncClient, model: str) -> None:
    """Takes receipts until it gets the sentinel. The index puts each result back in receipt order."""
    while True:
        item = await queue.get()
        if item is None:
            break
        index, receipt = item
        results[index] = await evaluate_one(receipt, client, model)


async def run_with_queue(receipts: list[dict], workers: int, client: httpx.AsyncClient, model: str) -> list[dict]:
    """At most `workers` requests at the same time, however many receipts there are."""
    queue = asyncio.Queue()
    results = [None] * len(receipts)
    await asyncio.gather(
        producer(queue, receipts, workers),
        *(consumer(queue, results, client, model) for _ in range(workers)),
    )
    return results


def summarize(results: list[dict], workers: int, total_seconds: float) -> dict:
    """One run in numbers. Failed requests (error) count in accuracy but not in the timings."""
    answered = [r for r in results if r["error"] is None]
    output_tokens = sum(r["output_tokens"] for r in answered)
    eval_seconds = sum(r["eval_seconds"] for r in answered)
    return {
        "workers": workers,
        "total_seconds": round(total_seconds, 2),
        # Wall clock of the whole run / receipts: what one receipt "costs" when they share the machine.
        "seconds_per_receipt": round(total_seconds / len(results), 2),
        # Wall clock of each request, waiting in Ollama's queue included.
        "avg_latency_seconds": round(mean(r["latency_seconds"] for r in answered), 2) if answered else None,
        # Generation speed of one request (Ollama's eval_duration): how fast each reply was written.
        "tokens_per_second_per_request": round(output_tokens / eval_seconds, 1) if eval_seconds else 0.0,
        # All output tokens / wall clock: how much the machine produced in total.
        "tokens_per_second_total": round(output_tokens / total_seconds, 1),
        "accuracy": {field: percent([r["scores"][field] for r in results]) for field in FIELDS},
        "all_correct": percent([r["all_correct"] for r in results]),
        "errors": len(results) - len(answered),
    }


def print_table(summaries: list[dict]) -> None:
    header = (f"{'WORKERS':>7}{'TOTAL s':>9}{'s/RECEIPT':>11}{'LAT s':>8}{'TOK/S REQ':>11}{'TOK/S ALL':>11}"
              f"{'DATE':>7}{'TOTAL':>7}{'ALL':>7}{'ERR':>5}")
    print(header)
    print("-" * len(header))
    for s in summaries:
        latency = f"{s['avg_latency_seconds']:.2f}" if s["avg_latency_seconds"] is not None else "-"
        print(f"{s['workers']:>7}{s['total_seconds']:>9.2f}{s['seconds_per_receipt']:>11.2f}{latency:>8}"
              f"{s['tokens_per_second_per_request']:>11.1f}{s['tokens_per_second_total']:>11.1f}"
              f"{s['accuracy']['date']:>6.1f}%{s['accuracy']['total']:>6.1f}%{s['all_correct']:>6.1f}%{s['errors']:>5}")


async def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Arabic in error messages would crash a cp1252 console
    # Optional label from the command line: the server's settings (like OLLAMA_NUM_PARALLEL) are not visible
    # from the client, so the label records them and keeps the run in its own file.
    label = sys.argv[1] if len(sys.argv) > 1 else ""
    receipts = load_receipts()
    async with httpx.AsyncClient(base_url=OLLAMA_URL, timeout=TIMEOUT_SECONDS) as client:  # one client for all runs
        try:
            version = (await client.get("/api/version")).json()["version"]
        except httpx.HTTPError as e:
            print(f"Ollama is not reachable at {OLLAMA_URL}: {e!r}. Start it and run again.")
            return

        # Warm-up, not counted: the first request loads the model (~6.7 s on this laptop).
        await extract_async(client, receipts[0]["text"], MODEL)

        runs = []
        for workers in WORKER_COUNTS:
            if workers == 4:
                print(">>> workers=4 is starting: run `ollama ps` in a second terminal now.")
            start = time.perf_counter()
            results = await run_with_queue(receipts, workers, client, MODEL)
            summary = summarize(results, workers, time.perf_counter() - start)
            print(f"workers={workers}: {summary['total_seconds']:.2f} s, all correct {summary['all_correct']:.1f}%, "
                  f"errors {summary['errors']}")
            runs.append({"summary": summary, "results": results})

    print(f"\n{MODEL}, temperature 0, {len(receipts)} receipts, Ollama {version}, machine: {MACHINE}")
    print("LAT = wall clock per request (queue wait included). TOK/S REQ = generation speed of one request.")
    print("TOK/S ALL = all output tokens / total time.\n")
    print_table([run["summary"] for run in runs])

    output = {
        "date": datetime.now().isoformat(timespec="seconds"),
        "machine": MACHINE,
        "ollama_version": version,
        "label": label or None,
        "model": MODEL,
        "receipts": len(receipts),
        "temperature": 0,
        "max_tokens": MAX_TOKENS,
        "runs": runs,
    }
    path = results_file(label)
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved: {path}")


if __name__ == "__main__":
    asyncio.run(main())
