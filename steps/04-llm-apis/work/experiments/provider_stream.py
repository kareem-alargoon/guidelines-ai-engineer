"""Quick check for provider.stream() (Step 04, Task 4): the provider comes from LLM_PROVIDER.

Run from the work folder:  uv run python -m experiments.provider_stream
"""
from providers import get_provider
from streaming import StreamStats

messages = [
    {"role": "system", "content": "You are a pirate. Start every reply with 'Arr!'."},
    {"role": "user", "content": "Write 2 short sentences about the Nile."},
]

provider = get_provider()
print(f"provider: {provider.name}, model: {provider.model}")

stats = StreamStats()
for piece in provider.stream(messages, max_tokens=80, stats=stats):
    print(piece, end="", flush=True)
print(f"\n{stats}")
