"""Quick checks for the Task 4 parts of chat_cli: stopped_reply and format_stats. No Ollama needed.

Run from the work folder:  uv run python test_chat_cli.py
"""
from chat_cli import STOPPED_MARK, format_stats, stopped_reply
from streaming import StreamStats


def test_stopped_reply_keeps_the_text_and_adds_the_mark():
    message = stopped_reply(["Python is a", " popular"])
    assert message == {"role": "assistant", "content": "Python is a popular" + STOPPED_MARK}


def test_stopped_before_the_first_token_keeps_nothing():
    assert stopped_reply([]) is None
    assert stopped_reply(["\n", "  "]) is None  # only whitespace came


STATS = StreamStats(ttft_seconds=0.29, total_seconds=1.89, input_tokens=81, output_tokens=46, stop_reason="stop")


def test_format_stats_with_a_known_window():
    # The numbers of the "Say it again in 2 sentences." turn on ollama.
    assert format_stats(STATS, 512) == "[ttft 0.29 s | in: 81 / 512 tokens (16%) | out: 46 tokens | 1.89 s | stop: stop]"


def test_format_stats_when_the_server_decides_the_window():
    assert "in: 81 tokens |" in format_stats(STATS, None)
    assert "%" not in format_stats(STATS, None)


if __name__ == "__main__":
    tests = [f for name, f in dict(globals()).items() if name.startswith("test_")]
    for test in tests:
        test()
        print(f"OK  {test.__name__}")
    print(f"\n{len(tests)} tests passed")
