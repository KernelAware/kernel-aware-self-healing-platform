"""
Check the dataset before training. Exits with an error if a check fails.

From model-training:
    python scripts/validate_dataset.py
"""

import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent))

from app.agents.prompts import SYSTEM_PROMPT  # noqa: E402
from app.schemas.investigation import InvestigationResult  # noqa: E402

DATA_DIR = ROOT / "data" / "processed"

# Actions that the healing and decision engines understand.
ACTIONS = {"send-notification", "restart-service", "start-service"}

FIELDS = ["status", "summary", "root_cause", "confidence",
          "recommendations", "limitations"]


def check_example(example):
    """Return the problems found in one example."""

    system, user, assistant = example["messages"]
    answer = json.loads(assistant["content"])
    problems = []

    if system["content"] != SYSTEM_PROMPT:
        problems.append("system prompt differs from the AI engine")
    if list(answer) != FIELDS:
        problems.append(f"unexpected fields {list(answer)}")

    InvestigationResult.model_validate({
        **answer, "investigation_id": "x", "event_id": "x", "system_id": 1,
        "investigated_at": datetime.now(timezone.utc),
    })

    # The incident data follows the instructions and any runbook text.
    incident = user["content"][user["content"].index('{"anomaly_event"'):]

    if answer["root_cause"] is None:
        if answer["recommendations"] or answer["confidence"]:
            problems.append("null root cause with confidence or recommendations")
    elif not answer["recommendations"]:
        problems.append("root cause without a recommendation")

    # Every number in the answer must come from the incident, not the runbook.
    claims = " ".join([answer["summary"], answer["root_cause"] or ""] + [
        item["title"] + " " + item["description"]
        for item in answer["recommendations"]
    ])
    for number in re.findall(r"\d+(?:\.\d+)?", claims):
        # Match whole numbers: 5 must not match 58. IP addresses may contain it.
        if not re.search(rf"(?<!\d){re.escape(number)}(?!\d)", incident):
            problems.append(f"number {number} is not in the incident data")

    for item in answer["recommendations"]:
        if item["action_type"] not in ACTIONS:
            problems.append(f"unknown action {item['action_type']}")
        if item["target"] not in incident:
            problems.append(f"target {item['target']} is not in the incident data")

    return problems


def main():
    splits = {
        name: [json.loads(line) for line in
               (DATA_DIR / f"{name}.jsonl").read_text("utf-8").splitlines()]
        for name in ("train", "val", "test")
    }
    failures = 0
    seen = {}

    for name, examples in splits.items():
        for number, example in enumerate(examples, start=1):
            problems = check_example(example)
            # Ignore the event ID, which is unique for every example.
            prompt = re.sub(r"evt-\d+", "", example["messages"][1]["content"])
            if prompt in seen:
                problems.append(f"duplicate of {seen[prompt]}")
            seen[prompt] = f"{name}:{number}"
            for problem in problems:
                failures += 1
                print(f"FAIL {name}:{number} {example['scenario']}: {problem}")

        answers = [json.loads(e["messages"][2]["content"]) for e in examples]
        print(f"\n{name}: {len(examples)} examples")
        print("  status: ", dict(Counter(a["status"] for a in answers)))
        print("  actions:", dict(Counter(
            r["action_type"] for a in answers for r in a["recommendations"])))
        # Both groups need similar severities and sources, otherwise the model
        # can guess the answer without reading the evidence.
        for cause in (True, False):
            group = [e for e, a in zip(examples, answers)
                     if (a["root_cause"] is not None) == cause]
            text = " ".join(e["messages"][1]["content"] for e in group)
            severities = Counter(re.findall(r"Log severity: (\w+)", text))
            print(f"  cause={cause}: severities {dict(severities)}, "
                  f"process evidence {text.count('"source":"process"')}")
        print("  with RAG:", sum(e["rag"] for e in examples))
        print("  longest prompt / answer (characters):",
              max(len(e["messages"][0]["content"]) + len(e["messages"][1]["content"])
                  for e in examples),
              "/", max(len(e["messages"][2]["content"]) for e in examples))

    if failures:
        sys.exit(f"\n{failures} problems found")
    print("\nAll checks passed")


if __name__ == "__main__":
    main()
