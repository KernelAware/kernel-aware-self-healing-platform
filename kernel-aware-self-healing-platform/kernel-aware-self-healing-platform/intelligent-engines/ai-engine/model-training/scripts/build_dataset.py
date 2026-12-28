"""
Build the fine-tuning dataset (train, val and test JSONL files).

Every example runs through the real LangGraph workflow of the AI engine, with
synthetic metrics and logs. The training prompts are therefore identical to
the prompts used at runtime, including evidence selection and RAG.

Needs Ollama (for RAG) and an up-to-date vector database. From model-training:
    python scripts/build_dataset.py

The test set is kept as it is, so results stay comparable with the baseline.
Use --rebuild-test to replace it, then run every evaluation again.
"""

import json
import random
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent))

from app.agents.investigator import Investigator  # noqa: E402
from app.orchestration.graph import create_investigation_graph  # noqa: E402
from app.rag.retriever import Retriever  # noqa: E402

from scenarios import (  # noqa: E402
    HARMLESS_LOGS, IDLE_PROCESS, METRICS, MISSING_EVIDENCE, NAMES, SUPPORTED,
)

SEED = 42
OUTPUT_DIR = ROOT / "data" / "processed"

TRAIN_PER_SCENARIO = 40
# The same incident types and metrics, but without the proof. The model must
# read the evidence, because the metric name does not reveal the answer.
TRAIN_CONTRAST_PER_SCENARIO = 28
TRAIN_UNSUPPORTED = 168
TEST_PER_SCENARIO = 2
TEST_UNSUPPORTED = 26
VALIDATION_SHARE = 0.1
RAG_SHARE = 0.85

# Used for logs with and without a cause. If severity differed between them,
# the model could learn to read the severity instead of the message.
SEVERITIES = ["error", "critical", "warning", "info", "unknown"]


class EvidenceDropped(Exception):
    """The evidence selector removed the evidence that proves the cause."""


class CapturingOllama:
    """Return the prepared answer and remember the prompt."""

    def __init__(self, answer):
        self.answer = answer

    def chat(self, messages):
        self.messages = messages
        return {"message": {"content": self.answer}}


class SeriesPrometheus:
    """Return prepared metric values."""

    def __init__(self, values):
        self.values = values

    def query_metric_range(self, start, **kwargs):
        return [{"values": [
            [start + i * 15, str(value)] for i, value in enumerate(self.values)
        ]}]


def pick_fields(rng, split):
    """Choose names and numbers for one incident."""

    fields = {key: rng.choice(names) for key, names in NAMES[split].items()}
    fields.update(
        pid=rng.randint(800, 48000), n=rng.randint(0, 15),
        small=rng.randint(2, 60), big=rng.randint(100000, 9999999),
        big2=rng.randint(100000, 9999999),
        port=rng.choice([80, 443, 3306, 5432, 6379, 8080, 9200]),
    )
    return fields


def is_count(metric):
    """Counters and states only have whole numbers."""

    return metric.endswith("_total") or metric in {
        "network_interface_up", "network_active_connections",
        "process_open_files", "process_threads", "process_uptime_seconds",
    }


def pick_value(rng, metric, values):
    value = rng.uniform(*values)
    return float(round(value)) if is_count(metric) else round(value, 1)


def make_series(rng, peak, metric, brief=False):
    """Create 40 samples that end near the peak, or spike only once."""

    if brief:
        values = [round(peak * rng.uniform(0.25, 0.4), 1) for _ in range(40)]
        values[rng.randint(15, 25)] = peak
    else:
        values = [round(peak * rng.uniform(0.9, 1.0), 1) for _ in range(40)]
        values[-1] = peak
    return [float(round(v)) for v in values] if is_count(metric) else values


def process_evidence(event, fields, usage, metric, low, high):
    """Describe one process measurement in the evidence format."""

    # The metric is in bytes, while the description uses MB for readability.
    scale = 1_000_000 if "bytes" in metric else 1
    return {
        "source": "process",
        "description": (
            f"Process {fields['proc']} (pid {fields['pid']}) {usage}: "
            f"first={low}, maximum={high}, samples=40."
        ),
        "metric_name": metric,
        "observed_value": high * scale,
        "timestamp": event["detected_at"],
    }


def make_event(rng, number, category, metric, target, value):
    detected = datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(
        seconds=rng.randint(0, 340 * 86400)
    )
    return {
        "event_id": f"evt-{number:05d}",
        "event_type": "infrastructure_anomaly",
        "system_id": rng.randint(1, 30),
        "detected_at": detected.isoformat(),
        "category": category,
        "target": target,
        "metric": metric,
        "observed_value": value,
        "anomaly_score": round(rng.uniform(0.6, 0.99), 2),
        "severity": rng.choice(["medium", "high", "critical"]),
        "metadata": {},
    }


def make_log(rng, event, message, severity):
    when = datetime.fromisoformat(event["detected_at"]) + timedelta(
        seconds=rng.randint(-200, 60)
    )
    return {"timestamp": when.isoformat(), "severity": severity, "message": message}


def pick_variant(rng, variants, split):
    """The last variant is only for the test set."""

    if split == "test" or len(variants) == 1:
        return variants[-1]
    return rng.choice(variants[:-1])


def supported_case(rng, scenario, split, number):
    """An incident with a cause that the evidence proves."""

    fields = pick_fields(rng, split)
    value = pick_value(rng, scenario.metric, scenario.values)
    fields["val"] = value

    event = make_event(
        rng, number, scenario.category, scenario.metric,
        scenario.target.format(**fields), value,
    )
    logs, evidence = [], []

    if scenario.process_usage:
        high = round(rng.uniform(*scenario.process_range), 1)
        low = round(high * rng.uniform(0.3, 0.6), 1)
        fields.update(pmin=low, pmax=high)
        decisive = f"Process {fields['proc']} (pid {fields['pid']})"
        evidence.append(process_evidence(
            event, fields, scenario.process_usage, scenario.process_metric,
            low, high,
        ))
    else:
        decisive = pick_variant(rng, scenario.logs, split).format(**fields)
        logs.append(make_log(rng, event, decisive, rng.choice(SEVERITIES)))

    # Real logs are noisy, so sometimes add a log that explains nothing.
    if rng.random() < 0.5:
        noise = pick_variant(rng, HARMLESS_LOGS[scenario.category], split)
        logs.append(make_log(rng, event, noise.format(**fields), rng.choice(SEVERITIES)))

    def text(template):
        return template.format(**fields)

    answer = {
        "status": "completed",
        "summary": text(scenario.summary),
        "root_cause": text(scenario.root_cause),
        "confidence": round(rng.uniform(*scenario.confidence), 2),
        "recommendations": [{
            "title": text(scenario.title),
            "description": text(scenario.advice),
            "action_type": scenario.action,
            "target": text(scenario.action_target),
            "risk_level": scenario.risk,
        }],
        "limitations": [text(scenario.limitation)] if scenario.limitation else [],
    }
    return event, make_series(rng, value, scenario.metric), logs, evidence, answer, decisive


def unsupported_case(rng, category, split, number, scenario=None):
    """
    An incident where the honest answer is needs_more_data.

    With a scenario, use its metric and target but leave out its proof.
    """

    fields = pick_fields(rng, split)
    if scenario:
        metric, values, target = scenario.metric, scenario.values, scenario.target
    else:
        metric, values, target = rng.choice(METRICS[category])
    value = pick_value(rng, metric, values)
    event = make_event(
        rng, number, category, metric, target.format(**fields), value,
    )

    if scenario:
        kinds = ["metric_only", "harmless_log", "harmless_log"]
    else:
        kinds = ["metric_only", "harmless_log", "brief_spike"]
    if category in IDLE_PROCESS:
        kinds.append("idle_process")
    kind = rng.choice(kinds)
    logs, evidence = [], []
    limitations = [MISSING_EVIDENCE[category]]

    if kind == "harmless_log":
        # Often two logs, so the number of logs does not reveal the answer.
        if split == "train" and rng.random() < 0.6:
            messages = rng.sample(HARMLESS_LOGS[category][:-1], 2)
        else:
            messages = [pick_variant(rng, HARMLESS_LOGS[category], split)]
        for message in messages:
            logs.append(make_log(
                rng, event, message.format(**fields), rng.choice(SEVERITIES)))
        summary = f"{metric} reached {value}, but the supplied logs do not explain it."
    elif kind == "idle_process":
        usage, process_metric = IDLE_PROCESS[category]
        low = round(rng.uniform(0.5, 2.0), 1)
        high = round(low + rng.uniform(0.1, 1.0), 1)
        evidence.append(process_evidence(
            event, fields, usage, process_metric, low, high))
        summary = (f"{metric} reached {value}, but {fields['proc']} used only "
                   f"{high}% and does not explain it.")
    elif kind == "brief_spike":
        summary = f"{metric} reached {value} only briefly and was much lower on average."
        limitations.insert(0, "The high value was not sustained during the window.")
    else:
        summary = f"{metric} reached {value}, but no evidence shows the cause."

    answer = {
        "status": "needs_more_data", "summary": summary, "root_cause": None,
        "confidence": 0.0, "recommendations": [], "limitations": limitations,
    }
    series = make_series(rng, value, metric, brief=kind == "brief_spike")
    return event, series, logs, evidence, answer, None


def build_example(case, scenario_name, retriever):
    """Run one case through the AI engine and return a chat example."""

    event, series, logs, evidence, answer, decisive = case
    ollama = CapturingOllama(json.dumps(answer))

    result = create_investigation_graph(
        investigator=Investigator(ollama_client=ollama),
        prometheus_client=SeriesPrometheus(series),
        log_collector=lambda **kwargs: {"status": "success", "logs": logs},
        knowledge_retriever=retriever,
    ).invoke({"event": event, "evidence": evidence})

    if result["errors"] or result["status"] != answer["status"]:
        raise RuntimeError(f"{scenario_name}: {result['status']} {result['errors']}")

    # Without the proof in the prompt, this answer would teach guessing.
    if decisive and not any(
        decisive in item["description"] for item in result["selected_evidence"]
    ):
        raise EvidenceDropped(scenario_name)

    return {
        "messages": ollama.messages + [
            {"role": "assistant", "content": ollama.answer},
        ],
        "scenario": scenario_name,
        "rag": bool(result["retrieved_knowledge"]),
    }


def build_split(rng, split, per_scenario, contrast, unsupported, retriever, dropped):
    jobs = [
        (scenario.name, lambda n, s=scenario: supported_case(rng, s, split, n))
        for scenario in SUPPORTED
        if split == "test" or not scenario.test_only
        for _ in range(per_scenario)
    ]
    jobs += [
        (f"contrast_{scenario.name}",
         lambda n, s=scenario: unsupported_case(rng, s.category, split, n, s))
        for scenario in SUPPORTED
        if split == "test" or not scenario.test_only
        for _ in range(contrast)
    ]
    categories = sorted(METRICS)
    jobs += [
        (f"unsupported_{category}",
         lambda n, c=category: unsupported_case(rng, c, split, n))
        for category in (categories[i % len(categories)] for i in range(unsupported))
    ]

    examples = []
    for number, (name, make_case) in enumerate(jobs, start=1):
        selected = retriever if rng.random() < RAG_SHARE else None
        try:
            examples.append(build_example(
                make_case(number if split == "train" else 90000 + number),
                name, selected,
            ))
        except EvidenceDropped:
            dropped[name] += 1

    rng.shuffle(examples)
    return examples


def write(name, examples):
    path = OUTPUT_DIR / f"{name}.jsonl"
    with path.open("w", encoding="utf-8") as file:
        for example in examples:
            file.write(json.dumps(example) + "\n")
    print(f"{name}: {len(examples)} examples -> {path}")


def main():
    rng = random.Random(SEED)
    retriever = Retriever()
    dropped = Counter()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    train = build_split(
        rng, "train", TRAIN_PER_SCENARIO, TRAIN_CONTRAST_PER_SCENARIO,
        TRAIN_UNSUPPORTED, retriever, dropped)

    validation_size = round(len(train) * VALIDATION_SHARE)
    write("val", train[:validation_size])
    write("train", train[validation_size:])

    if "--rebuild-test" in sys.argv or not (OUTPUT_DIR / "test.jsonl").exists():
        write("test", build_split(
            rng, "test", TEST_PER_SCENARIO, 0, TEST_UNSUPPORTED,
            retriever, dropped))

    if dropped:
        print("Skipped, evidence selector removed the proof:", dict(dropped))


if __name__ == "__main__":
    main()
