"""Grounded context builder and citation validator (Owner: Saiprasad Mundhe).

format_context(): turns retrieved PolicyChunks into a numbered, source-tagged
context block for the LLM prompt.
validate_answer(): checks that every citation in an answer points to a chunk
that was actually retrieved, so the system cannot cite sections it never saw.
"""
from __future__ import annotations

import re
from collections.abc import Sequence

from src.models.contracts import PolicyChunk

DEFAULT_MAX_CHARS = 6000
# Matches the orchestrator's fallback style: [leave_policy.md#Section 1.4]
DOC_CITATION = re.compile(r"\[([^\[\]#]+?)#([^\[\]]+?)\]")
# Matches numbered style: [1], [2]
NUM_CITATION = re.compile(r"\[(\d+)\]")


def source_label(chunk: PolicyChunk) -> str:
    return f"{chunk.doc_name} — {chunk.section_id}: {chunk.section_title}"


class CitationFormatter:
    def __init__(self, max_chars: int = DEFAULT_MAX_CHARS, min_score: float | None = None):
        self.max_chars = max_chars
        self.min_score = min_score

    def clean_chunks(self, chunks: Sequence[PolicyChunk]) -> list[PolicyChunk]:
        """Drop empty/duplicate/low-score chunks; keep retrieval order."""
        seen: set[tuple[str, str, str]] = set()
        kept: list[PolicyChunk] = []
        for chunk in chunks:
            text = chunk.text.strip()
            if not text or not chunk.doc_name or not chunk.section_id:
                continue
            if self.min_score is not None and chunk.score < self.min_score:
                continue
            key = (chunk.doc_name, chunk.section_id, text)
            if key in seen:
                continue
            seen.add(key)
            kept.append(chunk)
        return kept

    def format_context(self, chunks: Sequence[PolicyChunk]) -> str:
        """Method called by the orchestrator."""
        blocks: list[str] = []
        used = 0
        for i, chunk in enumerate(self.clean_chunks(chunks), start=1):
            block = (
                f"[{i}] Source: {source_label(chunk)}\n"
                f"Cite as: [{chunk.doc_name}#{chunk.section_id}]\n"
                f"{chunk.text.strip()}"
            )
            if blocks and used + len(block) > self.max_chars:
                break  # always keep at least the top chunk
            blocks.append(block)
            used += len(block)
        return "\n\n".join(blocks)

    def format_sources(self, chunks: Sequence[PolicyChunk]) -> str:
        """Readable source list for the UI / transcripts."""
        lines, seen = [], set()
        for chunk in self.clean_chunks(chunks):
            key = (chunk.doc_name, chunk.section_id)
            if key not in seen:
                seen.add(key)
                lines.append(f"- {source_label(chunk)}")
        return "Sources:\n" + "\n".join(lines) if lines else ""

    def validate_answer(self, answer: str, chunks: Sequence[PolicyChunk]) -> dict:
        """Check answer citations against the retrieved chunks."""
        cleaned = self.clean_chunks(chunks)
        allowed = {(c.doc_name.strip(), c.section_id.strip()) for c in cleaned}
        cited = [(d.strip(), s.strip()) for d, s in DOC_CITATION.findall(answer)]
        numbers = [int(n) for n in NUM_CITATION.findall(answer)]

        invalid = [f"{d}#{s}" for d, s in cited if (d, s) not in allowed]
        invalid += [f"[{n}]" for n in numbers if not 1 <= n <= len(cleaned)]
        has_citation = bool(cited or numbers)
        return {
            "has_citation": has_citation,
            "invalid_citations": invalid,
            "is_valid": has_citation and not invalid,
        }


def format_grounded_context(chunks: Sequence[PolicyChunk]) -> str:
    """Function form kept for the original task description."""
    return CitationFormatter().format_context(chunks)
