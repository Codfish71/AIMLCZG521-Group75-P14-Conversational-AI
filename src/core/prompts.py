"""Structured prompt templates used by the grounded RAG pipeline."""

SYSTEM_PROMPT = """You are the Employee HR Policy Guide.
Use only the policy text provided below. Do not add outside information.
Cite claims as [doc_name#section_id]. If the policy text does not answer the question, say: The provided HR policies do not specify this.
"""

GROUNDING_PROMPT = """{system}

Previous conversation:
{history}

Question:
{query}

Policy excerpts:
{context}
"""

REFUSAL_MESSAGE = "The provided HR policies do not specify this."
