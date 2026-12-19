"""Tests for retry.py (Step 04, Task 6). No network and no real waiting.

Every with_retries call gets sleep=delays.append: the "wait" is only recorded in a list.

Run from the work folder:  uv run python test_retry.py
"""
from errors import LLMError
from retry import RetryableError, backoff_delay, classify_response, raise_for_response, with_retries

SPEND_CAP_BODY = {"type": "error",
                  "error": {"type": "rate_limit_error", "message": "spend cap reached",
                            "details": {"error_code": "enforced_spend_limit_reached"}}}


def failing(errors: list[Exception], result: str = "ok"):
    """Return fn: each call raises the next error in the list; once they run out it returns result.

    fn.calls counts how many times it was called.
    """
    def fn():
        fn.calls += 1
        if errors:
            raise errors.pop(0)
        return result

    fn.calls = 0
    return fn


def response_fn(status: int, headers: dict[str, str], body: dict | None):
    """Return fn that always fails like a client would for this response (through raise_for_response)."""
    def fn():
        fn.calls += 1
        raise_for_response(status, headers, body, f"HTTP {status}")
        return "ok"

    fn.calls = 0
    return fn


def raises(fn, delays: list[float]) -> Exception:
    """Run with_retries(fn) and return the error it raised, or fail."""
    try:
        with_retries(fn, sleep=delays.append)
    except LLMError as e:
        return e
    raise AssertionError("expected an error")


# --- backoff_delay and classify_response ---

def test_backoff_delays():
    assert [backoff_delay(n) for n in range(1, 7)] == [0.5, 1, 2, 4, 8, 8]


def test_classify_response_cases():
    assert classify_response(200, {}, None) == "ok"
    assert classify_response(503, {}, None) == "retry"
    assert classify_response(401, {}, None) == "fail"
    assert classify_response(429, {}, {"error": "busy"}) == "retry"  # Ollama's shape: error is a string
    assert classify_response(429, {}, SPEND_CAP_BODY) == "fail"
    assert classify_response(400, {"X-Should-Retry": "true"}, None) == "retry"  # header wins, any case


# --- with_retries ---

def test_success_first_time():
    delays = []
    fn = failing([])
    assert with_retries(fn, sleep=delays.append) == "ok"
    assert fn.calls == 1 and delays == []


def test_success_after_two_failures():
    delays = []
    fn = failing([RetryableError("busy"), RetryableError("busy")])
    assert with_retries(fn, sleep=delays.append) == "ok"
    assert fn.calls == 3 and delays == [0.5, 1.0]


def test_three_failures_raise_the_last_error():
    delays = []
    third = RetryableError("third")
    fn = failing([RetryableError("first"), RetryableError("second"), third])
    assert raises(fn, delays) is third  # the last error itself, not a new one
    assert fn.calls == 3 and delays == [0.5, 1.0]  # no wait after the last attempt


def test_retry_after_is_honoured():
    delays = []
    fn = failing([RetryableError("rate limited", retry_after=3)])
    assert with_retries(fn, sleep=delays.append) == "ok"
    assert delays == [3]  # the server's number, not backoff_delay(1) = 0.5


def test_retry_after_header_is_parsed():
    delays = []
    fn = response_fn(503, {"Retry-After": "2"}, None)
    error = raises(fn, delays)
    assert isinstance(error, RetryableError) and error.retry_after == 2.0
    assert fn.calls == 3 and delays == [2.0, 2.0]


def test_other_errors_go_out_at_once():
    delays = []
    fn = failing([ValueError("a bug in our code")])
    try:
        with_retries(fn, sleep=delays.append)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")
    assert fn.calls == 1 and delays == []


def test_401_not_retried():
    delays = []
    fn = response_fn(401, {}, {"type": "error", "error": {"type": "authentication_error"}})
    error = raises(fn, delays)
    assert not isinstance(error, RetryableError)
    assert fn.calls == 1 and delays == []


def test_spend_cap_not_retried():
    delays = []
    fn = response_fn(429, {}, SPEND_CAP_BODY)
    error = raises(fn, delays)
    assert not isinstance(error, RetryableError)
    assert fn.calls == 1 and delays == []


def test_x_should_retry_false_on_500_not_retried():
    delays = []
    fn = response_fn(500, {"x-should-retry": "false"}, None)
    error = raises(fn, delays)
    assert not isinstance(error, RetryableError)
    assert fn.calls == 1 and delays == []


if __name__ == "__main__":
    tests = [f for name, f in dict(globals()).items() if name.startswith("test_")]
    for test in tests:
        test()
        print(f"OK  {test.__name__}")
    print(f"\n{len(tests)} tests passed")
