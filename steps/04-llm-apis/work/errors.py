"""The error types every client shares (Step 04, Task 6).

Its own module so retry.py and llm_client.py can both import LLMError
without importing each other (a circular import).
"""


class LLMError(Exception):
    """Base class for all LLM-related errors."""
