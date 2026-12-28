"""RAG unit tests. They use a fake embedder, so Ollama is not needed."""

import pytest

from app.agents.investigator import Investigator
from app.orchestration.graph import create_investigation_graph
from app.rag.chunker import chunk_markdown, load_runbooks
from app.rag.ingest import RUNBOOK_DIR
from app.rag.retriever import Retriever, build_query
from app.rag.vector_store import VectorStore, VectorStoreError

DOCUMENT = """# Disk Runbook

Alert only.

## Disk: full
Symptoms: no space.

## Disk: slow
Symptoms: latency.
"""

EVENT = {"category": "disk", "metric": "disk_usage_percent"}


class FakeEmbedder:
    """Turn text into a vector by counting a few known words."""

    WORDS = ["space", "latency", "disk"]

    def embed_query(self, text):
        return [text.lower().count(word) + 0.01 for word in self.WORDS]

    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]


class BrokenEmbedder(FakeEmbedder):
    def embed_documents(self, texts):
        raise VectorStoreError("Ollama is down")


class FakeStore:
    def __init__(self, chunks):
        self.chunks = chunks

    def search(self, query, limit):
        return self.chunks


def disk_chunks():
    return chunk_markdown(DOCUMENT, source="disk.md", category="disk")


def test_chunker_creates_one_chunk_per_section_with_shared_note():
    chunks = disk_chunks()

    assert [chunk.title for chunk in chunks] == ["Disk: full", "Disk: slow"]
    assert all("Alert only." in chunk.text for chunk in chunks)
    assert "latency" not in chunks[0].text


def test_real_runbooks_have_unique_ids_and_all_categories():
    chunks = load_runbooks(RUNBOOK_DIR)

    assert len({chunk.chunk_id for chunk in chunks}) == len(chunks)
    assert {chunk.category for chunk in chunks} == {
        "cpu", "memory", "disk", "network", "process", "service",
    }


def test_store_finds_closest_chunk(tmp_path):
    store = VectorStore(tmp_path, FakeEmbedder())
    store.replace_all(disk_chunks())

    assert store.search("latency", limit=1)[0]["title"] == "Disk: slow"


def test_ingesting_again_removes_deleted_sections(tmp_path):
    store = VectorStore(tmp_path, FakeEmbedder())

    assert store.replace_all(disk_chunks()) == 2
    assert store.replace_all(disk_chunks()) == 2
    assert store.replace_all(disk_chunks()[:1]) == 1


def test_failed_embedding_keeps_existing_data(tmp_path):
    VectorStore(tmp_path, FakeEmbedder()).replace_all(disk_chunks())
    broken = VectorStore(tmp_path, BrokenEmbedder())

    with pytest.raises(VectorStoreError):
        broken.replace_all(disk_chunks()[:1])

    assert len(broken.search("disk", limit=5)) == 2


def test_empty_store_returns_nothing(tmp_path):
    assert VectorStore(tmp_path, FakeEmbedder()).search("disk", 3) == []


def test_retriever_prefers_category_and_drops_weak_matches():
    retriever = Retriever(FakeStore([
        {"title": "cpu", "category": "cpu", "similarity": 0.72},
        {"title": "disk", "category": "disk", "similarity": 0.70},
        {"title": "weak", "category": "disk", "similarity": 0.20},
    ]))

    titles = [chunk["title"] for chunk in retriever.retrieve(EVENT)]

    assert titles == ["disk", "cpu"]


def test_query_uses_logs_but_not_metric_evidence():
    query = build_query(EVENT, [
        {"source": "prometheus", "description": "minimum=1"},
        {"source": "loki", "description": "No space left on device"},
    ])

    assert "No space left" in query
    assert "minimum=1" not in query


KNOWLEDGE = [{"title": "Disk: full", "text": "Disk: full\nSymptoms: no space."}]

GRAPH_EVENT = {
    "event_id": "rag-test-001",
    "event_type": "infrastructure_anomaly",
    "system_id": 3,
    "detected_at": "2026-12-25T10:00:00+00:00",
    "category": "disk",
    "target": "system",
    "metric": "disk_usage_percent",
    "observed_value": 97.0,
    "anomaly_score": 0.9,
    "severity": "high",
}

LLM_ANSWER = (
    '{"status": "needs_more_data", "summary": "Disk is high.", '
    '"root_cause": null, "confidence": 0.0, '
    '"recommendations": [], "limitations": []}'
)


class FakeOllama:
    def chat(self, messages):
        self.prompt = messages[-1]["content"]
        return {"message": {"content": LLM_ANSWER}}


class FakePrometheus:
    def query_metric_range(self, **kwargs):
        return []


class FakeRetriever:
    def retrieve(self, event, evidence):
        return KNOWLEDGE


class BrokenRetriever:
    def retrieve(self, event, evidence):
        raise VectorStoreError("Ollama is down")


def run_graph(retriever):
    ollama = FakeOllama()

    graph = create_investigation_graph(
        investigator=Investigator(ollama_client=ollama),
        prometheus_client=FakePrometheus(),
        log_collector=lambda **kwargs: {"status": "success", "logs": []},
        knowledge_retriever=retriever,
    )

    return graph.invoke({"event": GRAPH_EVENT, "evidence": []}), ollama.prompt


def test_graph_sends_knowledge_to_llm_but_not_into_evidence():
    result, prompt = run_graph(FakeRetriever())

    assert "Symptoms: no space." in prompt
    assert result["retrieved_knowledge"] == KNOWLEDGE
    assert result["result"]["evidence"] == []


def test_graph_without_retriever_has_no_knowledge_in_prompt():
    result, prompt = run_graph(None)

    assert "RUNBOOK" not in prompt
    assert result["retrieved_knowledge"] == []


def test_graph_continues_when_retrieval_fails():
    result, prompt = run_graph(BrokenRetriever())

    assert result["status"] == "needs_more_data"
    assert "RUNBOOK" not in prompt
    assert "Runbook knowledge was not available." in result["limitations"]
    assert any("Ollama is down" in error for error in result["errors"])
