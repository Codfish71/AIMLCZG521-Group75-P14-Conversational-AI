"""Gemini text generation configuration."""

import os
from collections.abc import Callable

from dotenv import load_dotenv
from google import genai

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"


def build_gemini_generator() -> Callable[[str], str] | None:
    """Create a Gemini generator when an API key is configured."""
    load_dotenv()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    model = os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_GEMINI_MODEL

    client = genai.Client(api_key=api_key)

    def generate(prompt: str) -> str:
        if not prompt.strip():
            raise ValueError("prompt must not be empty")

        interaction = client.interactions.create(model=model, input=prompt)
        answer = interaction.output_text
        if not answer or not answer.strip():
            raise RuntimeError("Gemini returned an empty response")
        return answer.strip()

    return generate
