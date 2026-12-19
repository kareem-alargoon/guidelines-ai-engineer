"""Calculation: would the receipts get cached on Claude Haiku 5.5 at all, and is it worth it? (Step 04, Task 8)

No API key, no network: reads experiments/results/ollama_cache.json (run experiments.ollama_cache first)
and data/prices.json, and does the math with usage_cost().

Run from the work folder:  uv run python -m experiments.cache_threshold
"""
import json
import math
from pathlib import Path

from cost import Usage, load_prices, usage_cost

CACHE_FILE = Path(__file__).parent / "results" / "ollama_cache.json"
MODEL_NAME = "Claude Haiku 5.5"
MIN_CACHEABLE = 512        # Haiku 5.5's minimum prompt length for caching (note 03 part 7)
SAFETY_MARGIN = 1.2        # aim 20% over the minimum: the Claude count is only estimated
CLAUDE_VS_QWEN = 2.0       # "even if Claude gives twice Qwen's tokens" (the task's question)

RECEIPTS_PER_DAY = 80      # 200 employees x ~2 receipts a week / 5 work days (Step 03 use_case.md)
WORK_DAYS = 22
WORK_MINUTES = 8 * 60      # receipts arrive during an 8-hour work day
TTL_MINUTES = 5            # default cache lifetime; every read or write starts it again


def read_fraction_random(gap_minutes: float) -> float:
    """Share of requests that are cache reads when receipts arrive at random (Poisson) with this average gap.

    A request is a read if the previous one came less than TTL minutes ago: P(gap < TTL) = 1 - e^(-TTL/gap).
    """
    return 1 - math.exp(-TTL_MINUTES / gap_minutes)


def read_fraction_even(gap_minutes: float) -> float:
    """Receipts exactly gap_minutes apart: all reads if the gap is inside the TTL, all writes if not.

    (The first request of the day is always a write; ignored here, it's 1 of 80.)
    """
    return 1.0 if gap_minutes < TTL_MINUTES else 0.0


def main() -> None:
    data = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    rows = data["receipts"]
    system = data["system_prompt_tokens"]
    avg_prompt = sum(r["prompt_eval_count"] for r in rows) / len(rows)
    avg_receipt = avg_prompt - system                            # the part that changes every request
    avg_output = sum(r["output_tokens"] for r in rows) / len(rows)
    price = next(p for p in load_prices() if p.name == MODEL_NAME)

    # ---- 1. does the current system prompt pass the minimum? ----
    print(f"1) System prompt: {system} Qwen tokens (measured on Ollama). {MODEL_NAME} minimum: {MIN_CACHEABLE}")
    print(f"   As is:            {system} -> {'passes' if system >= MIN_CACHEABLE else 'too short, never cached'}")
    doubled = system * CLAUDE_VS_QWEN
    print(f"   Even if Claude x2: {doubled:.0f} -> {'passes' if doubled >= MIN_CACHEABLE else 'still too short'}")

    # ---- 2. how many few-shot examples make the prefix pass safely? ----
    example = avg_receipt + avg_output                           # one receipt + its JSON answer
    target = MIN_CACHEABLE * SAFETY_MARGIN
    # Safe side: assume Claude counts NO more tokens than Qwen (fewer tokens = harder to pass the minimum).
    examples = math.ceil((target - system) / example)
    prefix = system + examples * example
    print(f"\n2) One example = receipt {avg_receipt:.1f} + JSON {avg_output:.1f} = {example:.1f} tokens")
    print(f"   Target {MIN_CACHEABLE} x {SAFETY_MARGIN} = {target:.0f} -> {examples} examples, "
          f"prefix = {prefix:.0f} tokens")

    # ---- 3. monthly cost, 3 cases ----
    monthly = RECEIPTS_PER_DAY * WORK_DAYS
    gap = WORK_MINUTES / RECEIPTS_PER_DAY

    current = usage_cost(price, Usage(input_tokens=avg_prompt, output_tokens=avg_output))
    few_shot = usage_cost(price, Usage(input_tokens=prefix + avg_receipt, output_tokens=avg_output))
    # With cache_control on the system prompt: the prefix is written (1.25x) or read (0.1x),
    # the receipt after the breakpoint is normal input.
    write = usage_cost(price, Usage(input_tokens=avg_receipt, output_tokens=avg_output,
                                    cache_creation_input_tokens=prefix))
    read = usage_cost(price, Usage(input_tokens=avg_receipt, output_tokens=avg_output,
                                   cache_read_input_tokens=prefix))

    def cached(read_share: float) -> float:
        return read_share * read + (1 - read_share) * write

    even, rand = read_fraction_even(gap), read_fraction_random(gap)
    print(f"\n3) {RECEIPTS_PER_DAY}/day x {WORK_DAYS} days = {monthly:,} receipts/month on {MODEL_NAME}. "
          f"Avg {avg_receipt:.1f} receipt + {avg_output:.1f} output tokens")
    print(f"   Receipts over {WORK_MINUTES // 60} h = one every {gap:.1f} min on average; TTL = {TTL_MINUTES} min")
    print(f"   {'case':<52} {'$/receipt':>10} {'$/month':>8}")
    for name, one in [
        ("a) current prompt, no cache", current),
        (f"b) + {examples} examples, no cache", few_shot),
        (f"c) + examples, cache, evenly spaced ({even:.0%} reads)", cached(even)),
        (f"c) + examples, cache, random ({rand:.1%} reads)", cached(rand)),
        ("   (one write request / one read request)", None),
    ]:
        if one is None:
            print(f"   {name:<52} {write:>10.7f} / {read:.7f}")
        else:
            print(f"   {name:<52} {one:>10.7f} {one * monthly:>8.3f}")

    # ---- 4. when does caching start to pay? ----
    # cached(h) = few_shot  ->  h = (write - few_shot) / (write - read)
    vs_few_shot = (write - few_shot) / (write - read)
    vs_current = (write - current) / (write - read)
    print(f"\n4) Caching beats the same prompt without cache from {vs_few_shot:.1%} reads,")
    print(f"   and beats today's short prompt (case a) only from {vs_current:.1%} reads.")
    for label, h in [("same prompt, no cache", vs_few_shot), ("case a", vs_current)]:
        gap_needed = -TTL_MINUTES / math.log(1 - h)              # random arrivals: solve 1 - e^(-TTL/gap) = h
        print(f"   vs {label}: random arrivals need a gap under {gap_needed:.1f} min "
              f"= {WORK_MINUTES / gap_needed:.0f}+ receipts/day; evenly spaced: under {TTL_MINUTES} min "
              f"= {WORK_MINUTES / TTL_MINUTES:.0f}+ receipts/day")

    print("\n[!] Qwen token counts, not Claude's: Claude's tokenizer may give more (note 03 part 13). B1 checks it.")
    print("[!] Haiku 5.5 prices for prompts up to 100K tokens, snapshot in prices.json.")


if __name__ == "__main__":
    main()
