"""
Score a model on the test set, with and without RAG.

Every test incident goes through the AI engine's own Investigator, so invalid
answers are counted exactly as they would fail in production. From
model-training, with Ollama running:

    python scripts/evaluate.py --model qwen2.5:1.5b
    python scripts/evaluate.py --model qwen2.5:1.5b --limit 6    # quick try
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent))

from app.agents.investigator import Investigator, InvestigatorError  # noqa: E402
from app.clients.ollama_client import OllamaClient  # noqa: E402
from app.rag.retriever import Retriever  # noqa: E402

from scenarios import SUPPORTED  # noqa: E402

TEST_FILE = ROOT / "data" / "processed" / "test.jsonl"
RESULTS_DIR = ROOT / "results"
TEST_ONLY = {scenario.name for scenario in SUPPORTED if scenario.test_only}

# A root cause counts as correct when it contains one of these words. This is
# lenient: it checks the kind of cause, not the quality of the sentence.
CAUSE_WORDS = {
    "cpu_busy_process": ["{target}"],
    "cpu_throttling": ["throttl", "temperature", "thermal", "heat"],
    "cpu_soft_lockup": ["lockup", "stuck"],
    "memory_oom": ["out of memory", "oom", "exhausted", "ran out"],
    "memory_growth": ["{target}"],
    "disk_full": ["space"],
    "disk_errors": ["i/o error", "inode block"],
    "disk_busy_process": ["{target}"],
    "network_link_down": ["link", "carrier"],
    "network_refused": ["refused"],
    "network_dns": ["dns", "resol"],
    "service_failed": ["exit", "status"],
    "service_crash_loop": ["crash loop", "repeated", "restart", "again"],
    "service_port": ["in use", "port"],
    "service_dependency": ["dependency", "not running", "required", "down"],
    "process_open_files": ["open file"],
    "process_segfault": ["segfault", "segmentation"],
}


def load_cases(limit):
    cases = []
    for line in TEST_FILE.read_text("utf-8").splitlines()[:limit]:
        example = json.loads(line)
        prompt = example["messages"][1]["content"]
        incident = json.loads(prompt[prompt.index('{"anomaly_event"'):])
        cases.append({
            "scenario": example["scenario"],
            "event": incident["anomaly_event"],
            "evidence": incident["infrastructure_evidence"],
            "expected": json.loads(example["messages"][2]["content"]),
        })
    return cases


def score(case, answer):
    """Compare one answer with the expected answer. None = not applicable."""

    expected = case["expected"]
    has_cause = expected["root_cause"] is not None
    marks = {
        "valid": answer is not None,
        "decision": False,
        "cause": False if has_cause else None,
        "action": False if has_cause else None,
        "invented": None if has_cause else False,
    }
    if answer is None:
        return marks

    found = answer["root_cause"]
    marks["decision"] = (found is not None) == has_cause

    if not has_cause:
        marks["invented"] = found is not None
        return marks

    wanted = expected["recommendations"][0]
    words = [word.format(target=wanted["target"]).lower()
             for word in CAUSE_WORDS[case["scenario"]]]
    marks["cause"] = any(word in (found or "").lower() for word in words)
    marks["action"] = any(
        item["action_type"] == wanted["action_type"]
        and re.sub(r"\.service$", "", item["target"])
        == re.sub(r"\.service$", "", wanted["target"])
        for item in answer["recommendations"]
    )
    return marks


def rate(records, key):
    values = [r["marks"][key] for r in records if r["marks"][key] is not None]
    return f"{sum(values)}/{len(values)}" if values else "-"


def evaluate(model, cases, retriever):
    client = OllamaClient()
    client.model = model
    investigator = Investigator(ollama_client=client)
    records = []

    for case in cases:
        knowledge = (
            retriever.retrieve(case["event"], case["evidence"])
            if retriever else None
        )
        started = time.time()
        answer, error = None, None
        try:
            answer = investigator.investigate(
                case["event"], case["evidence"], knowledge=knowledge,
            ).model_dump(mode="json")
        except InvestigatorError as exc:
            error = str(exc)
            # A connection problem is not a wrong answer.
            if "request failed" in error:
                raise

        records.append({
            "scenario": case["scenario"],
            "marks": score(case, answer),
            "seconds": round(time.time() - started, 1),
            "error": error,
            "answer": answer and {key: answer[key] for key in case["expected"]},
            "expected": case["expected"],
        })
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--rag", choices=["on", "off", "both"], default="both")
    options = parser.parse_args()

    cases = load_cases(options.limit)
    modes = ["off", "on"] if options.rag == "both" else [options.rag]
    RESULTS_DIR.mkdir(exist_ok=True)

    print(f"{'model':<24}{'RAG':<5}{'valid':<8}{'decision':<10}{'cause':<8}"
          f"{'action':<8}{'invented':<10}{'new types':<11}sec")

    for mode in modes:
        records = evaluate(
            options.model, cases, Retriever() if mode == "on" else None)
        unseen = [r for r in records if r["scenario"] in TEST_ONLY]
        seconds = sum(r["seconds"] for r in records) / len(records)
        print(f"{options.model:<24}{mode:<5}{rate(records, 'valid'):<8}"
              f"{rate(records, 'decision'):<10}{rate(records, 'cause'):<8}"
              f"{rate(records, 'action'):<8}{rate(records, 'invented'):<10}"
              f"{rate(unseen, 'cause'):<11}{seconds:.1f}", flush=True)

        # A quick try must not overwrite the full result.
        if options.limit is None:
            name = re.sub(r"[^a-zA-Z0-9.]+", "-", options.model)
            path = RESULTS_DIR / f"{name}_rag-{mode}.json"
            path.write_text(json.dumps(records, indent=2), "utf-8")


if __name__ == "__main__":
    main()
