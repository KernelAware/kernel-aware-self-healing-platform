"""
Load the runbooks into the vector database.

Run from the ai-engine folder after every runbook change:
    python -m app.rag.ingest
"""

from app.config import AI_ENGINE_DIR
from app.rag.chunker import load_runbooks
from app.rag.vector_store import VectorStore

RUNBOOK_DIR = AI_ENGINE_DIR / "knowledge_base" / "runbooks"


def main() -> None:
    chunks = load_runbooks(RUNBOOK_DIR)
    stored = VectorStore().replace_all(chunks)
    print(f"Stored {stored} chunks from {RUNBOOK_DIR}")


if __name__ == "__main__":
    main()
