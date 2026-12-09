"""Tests for environment-based Gemini configuration and response handling."""

import os
import unittest
from unittest.mock import patch

from src.core.llm import DEFAULT_GEMINI_MODEL, build_gemini_generator


class GeminiGeneratorTests(unittest.TestCase):
    def test_missing_key_leaves_gemini_disabled(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            self.assertIsNone(build_gemini_generator())

    @patch("src.core.llm.genai.Client")
    def test_generator_uses_configured_model_and_returns_text(self, client_factory):
        client = client_factory.return_value
        client.interactions.create.return_value.output_text = "  Grounded answer.  "
        environment = {
            "GEMINI_API_KEY": "test-key",
            "GEMINI_MODEL": "gemini-test-model",
        }

        with patch.dict(os.environ, environment):
            generate = build_gemini_generator()

        self.assertIsNotNone(generate)
        self.assertEqual(generate("prompt text"), "Grounded answer.")
        client_factory.assert_called_once_with(api_key="test-key")
        client.interactions.create.assert_called_once_with(
            model="gemini-test-model",
            input="prompt text",
        )

    @patch("src.core.llm.genai.Client")
    def test_default_model_is_used_when_model_is_unset(self, client_factory):
        client_factory.return_value.interactions.create.return_value.output_text = "Answer"

        with patch.dict(
            os.environ,
            {"GEMINI_API_KEY": "test-key", "GEMINI_MODEL": ""},
        ):
            generate = build_gemini_generator()

        self.assertIsNotNone(generate)
        generate("prompt text")
        client_factory.return_value.interactions.create.assert_called_once_with(
            model=DEFAULT_GEMINI_MODEL,
            input="prompt text",
        )

    @patch("src.core.llm.genai.Client")
    def test_empty_model_response_raises(self, client_factory):
        client_factory.return_value.interactions.create.return_value.output_text = " "
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
            generate = build_gemini_generator()

        self.assertIsNotNone(generate)
        with self.assertRaisesRegex(RuntimeError, "empty response"):
            generate("prompt text")


if __name__ == "__main__":
    unittest.main()
