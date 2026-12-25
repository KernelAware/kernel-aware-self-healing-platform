
import re
from datetime import datetime, timezone
from typing import Any


# Keywords associated with infrastructure anomaly categories.
CATEGORY_KEYWORDS = {
    "cpu": {
        "cpu", "processor", "load", "scheduling",
        "scheduler", "throttling", "utilization",
    },
    "memory": {
        "memory", "ram", "oom", "out of memory",
        "allocation", "swap", "paging", "killed process",
    },
    "disk": {
        "disk", "filesystem", "storage", "i/o",
        "read", "write", "space", "inode",
    },
    "network": {
        "network", "interface", "packet", "connection",
        "latency", "bandwidth", "timeout", "dns",
    },
}


def normalize_text(value: Any) -> str:
    """Normalize text for case-insensitive relevance matching."""

    if value is None:
        return ""

    return str(value).lower()


def tokenize(value: str) -> set[str]:
    """Extract searchable tokens from text."""

    return set(re.findall(r"[a-z0-9_./-]+", value.lower()))


def get_category_keywords(category: str) -> set[str]:
    """Return keywords associated with an anomaly category."""

    normalized_category = normalize_text(category).strip()

    for category_name, keywords in CATEGORY_KEYWORDS.items():
        if category_name in normalized_category:
            return keywords | {category_name}

    return {normalized_category} if normalized_category else set()


def calculate_time_relevance(
    event_timestamp: datetime,
    evidence_timestamp: datetime | None,
) -> int:
    """
    Score evidence based on temporal proximity to anomaly detection.

    Evidence within five minutes receives the highest score.
    """

    if evidence_timestamp is None:
        return 0

    if evidence_timestamp.tzinfo is None:
        evidence_timestamp = evidence_timestamp.replace(
            tzinfo=timezone.utc
        )

    difference = abs(
        (event_timestamp - evidence_timestamp).total_seconds()
    )

    if difference <= 60:
        return 20

    if difference <= 180:
        return 15

    if difference <= 300:
        return 10

    if difference <= 600:
        return 5

    return 0



def score_evidence(
    event: dict[str, Any],
    evidence: dict[str, Any],
) -> dict[str, Any]:
    """
    Calculate evidence relevance.

    Temporal proximity and severity cannot independently
    establish relevance.
    """

    score = 0
    reasons = []

    category = normalize_text(event.get("category"))
    metric = normalize_text(event.get("metric"))
    target = normalize_text(event.get("target"))

    description = normalize_text(
        evidence.get("description")
    )

    metric_name = normalize_text(
        evidence.get("metric_name")
    )

    source = evidence.get("source")

    evidence_text = f"{description} {metric_name}"
    evidence_tokens = tokenize(evidence_text)

    # Exact metric match.
    if metric and metric_name == metric:
        score += 60
        reasons.append("Exact anomaly metric match")

    elif metric and metric in evidence_text:
        score += 40
        reasons.append("Anomaly metric mentioned")

    # Category relevance.
    category_keywords = get_category_keywords(category)

    matching_keywords = (
        category_keywords & evidence_tokens
    )

    if matching_keywords:
        score += min(len(matching_keywords) * 10, 30)
        reasons.append(
            "Category-related terms: "
            + ", ".join(sorted(matching_keywords))
        )

    # Target relevance.
    # Generic targets such as "system" are not useful
    # for establishing evidence relevance.
    generic_targets = {
        "system",
        "host",
        "machine",
        "infrastructure",
    }

    if (
            target
            and target not in generic_targets
            and target in evidence_text
    ):
        score += 20
        reasons.append("Specific anomaly target mentioned")

    # Require at least one content-based relevance signal.
    has_content_relevance = score > 0

    # Temporal relevance is supplementary.
    if has_content_relevance:

        event_timestamp = datetime.fromisoformat(
            str(event["detected_at"]).replace("Z", "+00:00")
        )

        evidence_timestamp = None

        if evidence.get("timestamp"):
            evidence_timestamp = datetime.fromisoformat(
                str(evidence["timestamp"]).replace("Z", "+00:00")
            )

        time_score = calculate_time_relevance(
            event_timestamp,
            evidence_timestamp,
        )

        if time_score:
            score += time_score
            reasons.append("Temporally close to anomaly")

    # Severity is supplementary, not an independent relevance signal.
    if has_content_relevance and source == "loki":

        if "severity: critical" in description:
            score += 10
            reasons.append("Critical log severity")

        elif "severity: error" in description:
            score += 8
            reasons.append("Error log severity")

        elif "severity: warning" in description:
            score += 5
            reasons.append("Warning log severity")

    return {
        "score": min(score, 100),
        "reasons": reasons,
    }



def select_evidence(
    event: dict[str, Any],
    evidence: list[dict[str, Any]],
    minimum_score: int = 20,
) -> dict[str, Any]:
    """
    Select evidence relevant to an infrastructure anomaly.

    Original evidence is not modified or deleted.
    """

    selected = []
    excluded = []

    for item in evidence:
        result = score_evidence(event, item)

        selection_record = {
            "evidence": item,
            "score": result["score"],
            "reasons": result["reasons"],
        }

        if result["score"] >= minimum_score:
            selected.append(selection_record)
        else:
            excluded.append(selection_record)

    selected.sort(
        key=lambda item: item["score"],
        reverse=True,
    )

    return {
        "selected_evidence": [
            item["evidence"] for item in selected
        ],
        "selection_summary": {
            "total_evidence": len(evidence),
            "selected_count": len(selected),
            "excluded_count": len(excluded),
            "minimum_score": minimum_score,
            "selected_details": [
                {
                    "score": item["score"],
                    "reasons": item["reasons"],
                    "source": item["evidence"].get("source"),
                }
                for item in selected
            ],
            "excluded_details": [
                {
                    "score": item["score"],
                    "reasons": item["reasons"],
                    "source": item["evidence"].get("source"),
                }
                for item in excluded
            ],
        },
    }
