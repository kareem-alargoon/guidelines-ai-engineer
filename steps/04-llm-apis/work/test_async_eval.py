"""Quick checks for run_with_queue() in experiments/async_eval.py. No Ollama needed.

A fake Ollama lives inside the client itself (httpx.MockTransport): every request goes to
fake_ollama() below instead of the network.

Run from the work folder:  uv run python test_async_eval.py
"""
import asyncio
import json

import httpx

from experiments.async_eval import run_with_queue, summarize

EXPECTED = {"vendor": "Shop", "vendor_aliases": [], "date": "2026-11-02", "total": 10.0, "currency": "EGP"}
REPLY = {"vendor": "Shop", "date": "2026-11-02", "total": 10.0, "currency": "EGP"}


def make_receipts(count: int) -> list[dict]:
    """Receipt i has the text "receipt i", so the fake server knows which one it got."""
    return [{"id": i, "language": "en", "text": f"receipt {i}", "expected": EXPECTED} for i in range(1, count + 1)]


class FakeOllama:
    """Answers /api/chat like Ollama. Earlier receipts are slower, so they finish out of order.

    It also counts the requests in flight, to check the workers limit.
    """

    def __init__(self, fail_ids: set[int] = frozenset(), wrong_ids: set[int] = frozenset()):
        self.fail_ids = fail_ids
        self.wrong_ids = wrong_ids
        self.in_flight = 0
        self.max_in_flight = 0
        self.finished: list[int] = []

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        receipt_id = int(body["messages"][1]["content"].split()[1])
        self.in_flight += 1
        self.max_in_flight = max(self.max_in_flight, self.in_flight)
        try:
            await asyncio.sleep(0.01 * (10 - receipt_id))  # receipt 1 = slowest
            if receipt_id in self.fail_ids:
                return httpx.Response(500, json={"error": "boom"})
            reply = {**REPLY, "total": 99.0} if receipt_id in self.wrong_ids else REPLY
            self.finished.append(receipt_id)
            return httpx.Response(200, json={
                "message": {"role": "assistant", "content": json.dumps(reply)},
                "done_reason": "stop",
                "prompt_eval_count": 300,
                "eval_count": 50,
                "eval_duration": 2_000_000_000,  # 2 s in nanoseconds
            })
        finally:
            self.in_flight -= 1


def run(receipts: list[dict], workers: int, fake: FakeOllama) -> list[dict]:
    async def go() -> list[dict]:
        transport = httpx.MockTransport(fake)
        async with httpx.AsyncClient(transport=transport, base_url="http://fake") as client:
            return await run_with_queue(receipts, workers, client, "m")
    return asyncio.run(go())


def test_results_in_receipt_order():
    fake = FakeOllama()
    results = run(make_receipts(8), workers=4, fake=fake)
    assert [r["id"] for r in results] == [1, 2, 3, 4, 5, 6, 7, 8]
    assert fake.finished != sorted(fake.finished)  # they really finished out of order
    assert all(r["all_correct"] for r in results)


def test_never_more_than_workers_in_flight():
    for workers in (1, 2, 4):
        fake = FakeOllama()
        run(make_receipts(9), workers=workers, fake=fake)
        assert fake.max_in_flight == workers, (workers, fake.max_in_flight)


def test_more_workers_than_receipts():
    fake = FakeOllama()
    results = run(make_receipts(3), workers=8, fake=fake)
    assert [r["id"] for r in results] == [1, 2, 3]
    assert fake.max_in_flight == 3


def test_failed_receipt_does_not_stop_the_others():
    fake = FakeOllama(fail_ids={2, 5})
    results = run(make_receipts(6), workers=2, fake=fake)
    assert len(results) == 6 and None not in results
    failed = [r["id"] for r in results if r["error"]]
    assert failed == [2, 5]
    assert results[1]["error"].startswith("HTTPStatusError")
    assert results[1]["stop_reason"] == "error" and not any(results[1]["scores"].values())
    assert all(r["all_correct"] for r in results if r["id"] not in (2, 5))


def test_wrong_value_is_scored_not_failed():
    results = run(make_receipts(3), workers=2, fake=FakeOllama(wrong_ids={3}))
    third = results[2]
    assert third["error"] is None and third["valid"]
    assert third["scores"]["total"] is False and third["scores"]["vendor"] is True
    assert third["eval_seconds"] == 2.0 and third["output_tokens"] == 50


def test_summarize_skips_failed_requests_in_timings():
    results = run(make_receipts(4), workers=2, fake=FakeOllama(fail_ids={4}))
    s = summarize(results, workers=2, total_seconds=10.0)
    assert s["errors"] == 1
    assert s["seconds_per_receipt"] == 2.5  # 10 s / 4 receipts
    assert s["tokens_per_second_per_request"] == 25.0  # 150 tokens / 6 s eval (3 answered x 50, x 2 s)
    assert s["tokens_per_second_total"] == 15.0  # 150 tokens / 10 s wall clock
    assert s["all_correct"] == 75.0 and s["accuracy"]["date"] == 75.0  # the failed one counts as wrong


if __name__ == "__main__":
    tests = [f for name, f in dict(globals()).items() if name.startswith("test_")]
    for test in tests:
        test()
        print(f"OK  {test.__name__}")
    print(f"\n{len(tests)} tests passed")
