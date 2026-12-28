"""Find the runbook sections relevant to an anomaly."""

from typing import Any

from app.rag.vector_store import VectorStore

# Added to the score when a chunk has the same category as the anomaly.
# Other categories stay eligible: high CPU load can be caused by a slow disk.
CATEGORY_BONUS = 0.05

# Only the strongest evidence is used, so that long logs do not
# drown out the anomaly itself.
MAX_EVIDENCE_IN_QUERY = 3
MAX_EVIDENCE_CHARS = 200


def build_query(
    event: dict[str, Any],
    evidence: list[dict[str, Any]] | None = None,
) -> str:
    """Describe the anomaly and its log evidence as search text."""

    parts = [f"{event['category']} anomaly: {event['metric']} is abnormal"]

    # Metric evidence only repeats the metric name, so use logs.
    logs = [item for item in evidence or [] if item.get("source") == "loki"]

    for item in logs[:MAX_EVIDENCE_IN_QUERY]:
        parts.append(str(item.get("description", ""))[:MAX_EVIDENCE_CHARS])

    return "\n".join(parts)


class Retriever:
    """Retrieve general knowledge for an investigation."""

    def __init__(self, store: VectorStore | None = None):
        self.store = store or VectorStore()

    def retrieve(
        self,
        event: dict[str, Any],
        evidence: list[dict[str, Any]] | None = None,
        limit: int = 3,
        minimum_similarity: float = 0.6,
    ) -> list[dict[str, Any]]:
        """Return up to `limit` runbook chunks, best match first."""

        candidates = self.store.search(
            build_query(event, evidence),
            limit=limit * 4,
        )

        category = str(event["category"]).lower()

        def score(chunk: dict[str, Any]) -> float:
            bonus = CATEGORY_BONUS if chunk["category"] == category else 0.0
            return chunk["similarity"] + bonus

        relevant = [
            chunk for chunk in candidates
            if chunk["similarity"] >= minimum_similarity
        ]

        return sorted(relevant, key=score, reverse=True)[:limit]
