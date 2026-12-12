"""Print the raw lines of a streamed response: NDJSON (/api/chat) and SSE (/v1/messages).

Step 04, Task 3: see what really arrives on the connection before writing the parsers.
Run from the work folder:  uv run python -m experiments.raw_stream
"""
import httpx

BASE_URL = "http://127.0.0.1:11434"
MESSAGES = [{"role": "user", "content": "Say hi"}]

print("=== NDJSON: /api/chat ===")
# num_predict=5: a short answer is enough to see the shape of the lines.
native_body = {"model": "qwen2.5:3b", "messages": MESSAGES, "stream": True,
               "options": {"num_predict": 5}}
# httpx.stream instead of httpx.post: the body is read line by line as it arrives,
# not all at once at the end. "with" closes the connection when the block ends.
with httpx.stream("POST", BASE_URL + "/api/chat", json=native_body, timeout=60) as response:
    for line in response.iter_lines():
        print(repr(line))  # repr: shows empty lines as '' so you can see them

print("\n=== SSE: /v1/messages ===")
sse_body = {"model": "qwen2.5:3b", "max_tokens": 20, "messages": MESSAGES, "stream": True}
headers = {"x-api-key": "ollama", "anthropic-version": "2023-06-01"}
with httpx.stream("POST", BASE_URL + "/v1/messages", json=sse_body, headers=headers, timeout=60) as response:
    for line in response.iter_lines():
        print(repr(line))
