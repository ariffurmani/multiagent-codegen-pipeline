"""Shared helpers for the agent modules."""

import os
import re
import sys

from openai import OpenAI

# ---------------------------------------------------------------------------
# Environment / dotenv loading (#4)
# ---------------------------------------------------------------------------
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv is optional; fall back to real env vars


def require_api_key() -> None:
    """Exit with a clear message if OPENAI_API_KEY is not set.

    Call this once at the start of each entry point (orchestrator.__main__
    and app.py) so users get a helpful error instead of a buried
    AuthenticationError mid-request.
    """
    if not os.getenv("OPENAI_API_KEY"):
        sys.exit(
            "ERROR: OPENAI_API_KEY is not set.\n"
            "Either export it in your shell or add it to a .env file in the project root."
        )


# ---------------------------------------------------------------------------
# Shared OpenAI client (#2 — single source of truth, no more duplication)
# ---------------------------------------------------------------------------
MODEL = "gpt-4o-mini"  # swap for whichever model your API key has access to

_client: OpenAI | None = None


def get_openai_client() -> OpenAI:
    """Lazily create the OpenAI client so importing this module never
    requires OPENAI_API_KEY to already be set — only calling it does."""
    global _client
    if _client is None:
        _client = OpenAI()
    return _client


# ---------------------------------------------------------------------------
# Code-fence stripping (#6 — robustly extracts the fenced block)
# ---------------------------------------------------------------------------
def strip_code_fences(text: str) -> str:
    """Extract code from inside ```...``` fences if the model adds them.

    Searches for the *first* fenced block anywhere in the text (handles
    the case where the model adds explanation before the fence).  Falls
    back to returning the whole text if no fence is found.
    """
    text = text.strip()
    match = re.search(r"```[a-zA-Z]*\n(.*?)```", text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return text
