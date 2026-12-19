"""Checks for cost.py with the numbers from Anthropic's pricing page. No API key needed.

Run from the work folder:  python test_cost.py
"""
from math import isclose

from cost import Price, Usage, load_prices, monthly_cost, request_cost, usage_cost, from_ollama

# Opus 5.5 from the pricing page (snapshot 2026-11-13)
OPUS = Price("Claude Opus 5.5", input_per_mtok=4.0, output_per_mtok=20.0, cache_hit_per_mtok=0.20,
             cache_write_5m_per_mtok=5.0, cache_write_1h_per_mtok=8.0)
# Haiku 5.5 from the prompt caching docs pricing table (note 03 part 3), prompts up to 100K tokens
HAIKU = Price("Claude Haiku 5.5", input_per_mtok=0.10, output_per_mtok=0.50, cache_hit_per_mtok=0.01,
              cache_write_5m_per_mtok=0.125, cache_write_1h_per_mtok=0.20)


def test_anthropic_worked_example():
    # Pricing page p.15: 50,000 input + 15,000 output on Opus 5.5 = $0.20 + $0.30 (without the $0.08 runtime)
    assert isclose(request_cost(OPUS, 50_000, 15_000), 0.50)


def test_anthropic_worked_example_with_cache():
    # Pricing page p.16: 40,000 of the 50,000 input are cache reads = $0.04 + $0.008 + $0.30
    assert isclose(request_cost(OPUS, 50_000, 15_000, cached_tokens=40_000), 0.348)


def test_batch_is_half_price():
    assert isclose(request_cost(OPUS, 50_000, 15_000, batch=True), 0.25)


def test_batch_and_cache_stack():
    assert isclose(request_cost(OPUS, 50_000, 15_000, cached_tokens=40_000, batch=True), 0.174)


def test_cached_bigger_than_input_is_an_error():
    try:
        request_cost(OPUS, 1_000, 100, cached_tokens=2_000)
    except ValueError:
        pass
    else:
        raise AssertionError("cached_tokens > input_tokens should raise ValueError")


def test_monthly_is_one_request_times_volume():
    # 50,000 in / 15,000 out = $0.50, x 10 a day x 30 days = $150; with 80% cached = $0.348 x 300
    assert isclose(monthly_cost(OPUS, 50_000, 15_000, requests_per_day=10), 150.0)
    assert isclose(monthly_cost(OPUS, 50_000, 15_000, 10, cached_ratio=0.8), 0.348 * 300)


def test_total_input_is_the_three_parts_added():
    # Note 03 part 9 (docs "Understanding the token breakdown"): 100,000 read + 0 written + 50 new
    usage = Usage(input_tokens=50, output_tokens=0, cache_read_input_tokens=100_000, cache_creation_input_tokens=0)
    assert usage.total_input_tokens == 100_050


def test_usage_cost_one_hour_cache_example():
    # Note 03 part 12 (docs "1-hour cache duration"): input 2048, read 1800, written 248 (148 x 5m + 100 x 1h),
    # output 503. By hand on Haiku 5.5, per MTok:
    #   2048 x 0.10 = 204.8   1800 x 0.01 = 18.0   148 x 0.125 = 18.5   100 x 0.20 = 20.0   503 x 0.50 = 251.5
    #   total 512.8 / 1,000,000 = $0.0005128
    usage = Usage(input_tokens=2048, output_tokens=503, cache_read_input_tokens=1800,
                  cache_creation_input_tokens=248, cache_creation_1h_input_tokens=100)
    assert usage.total_input_tokens == 4096
    assert isclose(usage_cost(HAIKU, usage), 0.0005128)
    assert isclose(usage_cost(HAIKU, usage, batch=True), 0.0002564)


def test_usage_cost_replaces_the_cache_worked_example():
    # Same $0.348 as request_cost(OPUS, 50_000, 15_000, cached_tokens=40_000), Anthropic's shape:
    # the 40,000 cached are NOT inside input_tokens, so input_tokens = the other 10,000.
    usage = Usage(input_tokens=10_000, output_tokens=15_000, cache_read_input_tokens=40_000)
    assert isclose(usage_cost(OPUS, usage), 0.348)
    assert isclose(usage_cost(OPUS, Usage(input_tokens=50_000, output_tokens=15_000)), 0.50)


def test_cache_write_costs_more_than_plain_input():
    # Note 03 part 3: the first request (the write) pays 1.25x, so it's MORE than no caching at all
    written = usage_cost(HAIKU, Usage(input_tokens=0, output_tokens=0, cache_creation_input_tokens=1000))
    plain = usage_cost(HAIKU, Usage(input_tokens=1000, output_tokens=0))
    assert isclose(written, 0.000125) and isclose(plain, 0.0001)


def test_one_hour_bigger_than_creation_is_an_error():
    try:
        usage_cost(HAIKU, Usage(input_tokens=0, output_tokens=0, cache_creation_input_tokens=10,
                                cache_creation_1h_input_tokens=20))
    except ValueError:
        pass
    else:
        raise AssertionError("cache_creation_1h > cache_creation should raise ValueError")


def test_from_ollama_splits_the_cached_part_out():
    # Note 05 part 2 question 4: Ollama says 330 prompt tokens, 172 of them from the cache
    usage = from_ollama(prompt_eval_count=330, prompt_eval_cached_count=172, eval_count=50)
    assert usage.input_tokens == 158 and usage.cache_read_input_tokens == 172
    assert usage.cache_creation_input_tokens == 0 and usage.output_tokens == 50
    assert usage.total_input_tokens == 330  # nothing lost: same total as Ollama's prompt_eval_count


def test_from_ollama_cached_bigger_than_prompt_is_an_error():
    try:
        from_ollama(prompt_eval_count=100, prompt_eval_cached_count=200, eval_count=5)
    except ValueError:
        pass
    else:
        raise AssertionError("prompt_eval_cached_count > prompt_eval_count should raise ValueError")


def test_prices_file_matches_the_docs():
    prices = {p.name: p for p in load_prices()}
    assert prices["Claude Opus 5.5"] == OPUS
    assert prices["Claude Haiku 5.5"] == HAIKU


if __name__ == "__main__":
    tests = [f for name, f in dict(globals()).items() if name.startswith("test_")]
    for test in tests:
        test()
        print(f"OK  {test.__name__}")
    print(f"\n{len(tests)} tests passed")
