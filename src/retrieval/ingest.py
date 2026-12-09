"""Load synthetic HR policy Markdown files as section-level chunks."""

import re
from pathlib import Path

from src.models.contracts import PolicyChunk

_SECTION_HEADING = re.compile(r"^##\s+([A-Z]{2}-\d{2})\s+[-—–]\s+(.+?)\s*$")


def _read_policy(path: Path) -> list[PolicyChunk]:
    doc_name = path.stem
    chunks: list[PolicyChunk] = []
    section_id: str | None = None
    section_title: str | None = None
    section_lines: list[str] = []

    def add_section() -> None:
        if section_id is None or section_title is None:
            return
        text = "\n".join(line.strip() for line in section_lines).strip()
        if not text:
            raise ValueError(f"Section {section_id} in {path} has no policy text")
        chunks.append(
            PolicyChunk(
                doc_name=doc_name,
                section_id=section_id,
                section_title=section_title,
                text=text,
            )
        )

    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.startswith("# ") and not chunks and section_id is None:
            doc_name = line[2:].strip()
            continue

        if line.startswith("## "):
            match = _SECTION_HEADING.fullmatch(line)
            if match is None:
                raise ValueError(f"Invalid section heading in {path}:{line_number}: {line}")
            add_section()
            section_id, section_title = match.groups()
            section_lines = []
        elif section_id is not None:
            section_lines.append(line)

    add_section()
    if not chunks:
        raise ValueError(f"No policy sections found in {path}")
    return chunks


def ingest_directory(directory: str | Path) -> list[PolicyChunk]:
    """Parse each Markdown file in a directory into section-level policy chunks."""
    policy_dir = Path(directory)
    if not policy_dir.is_dir():
        raise FileNotFoundError(f"Policy directory does not exist: {policy_dir}")

    policy_files = sorted(policy_dir.glob("*.md"))
    if not policy_files:
        raise ValueError(f"No Markdown policy files found in {policy_dir}")

    return [chunk for path in policy_files for chunk in _read_policy(path)]
