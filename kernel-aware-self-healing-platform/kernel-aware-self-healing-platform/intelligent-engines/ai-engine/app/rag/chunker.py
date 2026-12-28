"""Split Markdown runbooks into one chunk per '## ' section."""

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Chunk:
    """One searchable piece of a knowledge base document."""

    chunk_id: str
    text: str
    title: str
    category: str
    source: str


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def chunk_markdown(text: str, source: str, category: str) -> list[Chunk]:
    """
    Split one Markdown document into chunks.

    Text between the '# ' title and the first '## ' heading applies to the
    whole document, so it is repeated in every chunk.
    """

    parts = re.split(r"(?m)^## +", text)

    note = "\n".join(
        line for line in parts[0].splitlines()
        if line.strip() and not line.startswith("# ")
    )

    chunks = []

    for section in parts[1:]:
        title, _, body = section.partition("\n")
        title, body = title.strip(), body.strip()

        if not title or not body:
            continue

        chunks.append(Chunk(
            chunk_id=f"{_slugify(source)}--{_slugify(title)}",
            text="\n".join(part for part in (title, body, note) if part),
            title=title,
            category=category,
            source=source,
        ))

    return chunks


def load_runbooks(directory: Path) -> list[Chunk]:
    """Chunk every runbook. The file name is the category (cpu.md -> cpu)."""

    chunks = []

    for path in sorted(directory.glob("*.md")):
        chunks.extend(chunk_markdown(
            text=path.read_text(encoding="utf-8"),
            source=path.name,
            category=path.stem.lower(),
        ))

    return chunks
