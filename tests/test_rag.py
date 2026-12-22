import os
from pathlib import Path

import pytest

os.environ.setdefault("EMBED_BACKEND", "hash")
from app import rag  # noqa: E402
from app.masking import mask  # noqa: E402

KNOWLEDGE = Path(__file__).resolve().parent.parent / "knowledge"


@pytest.mark.parametrize("text,kind", [
    ("password: Sup3rS3cret!2026", "SECRET"),
    ("api_key=demo_7f3a9c1e5b2d8a40", "SECRET"),
    ("postgresql://dba_admin:Br3akGl4ss@10.20.0.15:5432/orders", "CONN_STRING"),
    ("mail payments-oncall@northwind.example", "EMAIL"),
    ("call +55 11 98765-4321", "PHONE"),
    ("card 4111 1111 1111 1111", "CARD"),
    ("cpf 123.456.789-09", "CPF"),
    ("key AKIAIOSFODNN7EXAMPLE", "AWS_KEY"),
    ("Authorization: Bearer abcdefghijklmnopqrstuvwx", "BEARER"),
])
def test_masks_sensitive_data(text, kind):
    out, found = mask(text)
    assert kind in found, (out, found)
    for secret in ("Sup3rS3cret", "demo_7f3a", "Br3akGl4ss", "northwind.example", "98765", "4111 1111", "456.789", "AKIAIOSF", "abcdefghijkl"):
        assert secret not in out


def test_keeps_normal_text_and_non_card_numbers():
    text = "Raise DB_POOL_SIZE=40, max_connections=200, order 1234567890123 failed"
    assert mask(text)[0] == text


def test_chunking_by_section():
    chunks = rag.chunk_markdown("payments-api.md", (KNOWLEDGE / "payments-api.md").read_text(encoding="utf-8"))
    assert [c["section"] for c in chunks][:2] == ["Symptoms: checkout timeouts or 5xx on /charge", "Database connection pool exhausted"]
    assert all(c["title"] == "Payments API runbook" for c in chunks)


class MemoryStore:
    def __init__(self):
        self.rows = []

    def replace_all(self, chunks, vectors):
        self.rows = list(zip(chunks, vectors))

    def search(self, v, k=4):
        scored = [{**c, "score": sum(a * b for a, b in zip(v, w))} for c, w in self.rows]
        return sorted(scored, key=lambda r: -r["score"])[:k]


@pytest.fixture
def store(monkeypatch):
    monkeypatch.setattr(rag, "MIN_SCORE", 0.1)
    s = MemoryStore()
    rag.ingest(s, KNOWLEDGE)
    return s


def test_ingest_never_stores_secrets(store):
    blob = " ".join(c["content"] for c, _ in store.rows)
    assert "Sup3rS3cret" not in blob and "Br3akGl4ss" not in blob and "[SECRET]" in blob


def test_answer_cites_sources_and_masks_model_output(store):
    def fake_llm(question, hits):
        assert "Br3akGl4ss" not in rag.build_prompt(question, hits)
        return "Run patronictl failover [1]. Ping dba@northwind.example"
    out = rag.answer(store, "how do I fail over the orders-db postgres primary with patronictl", llm=fake_llm)
    assert out["sources"][0]["doc"] == "database-failover.md"
    assert out["sources"][0]["cited"] and out["grounded"]
    assert "EMAIL" in out["masked"] and "northwind.example" not in out["answer"]


def test_unknown_topic_does_not_call_model(store, monkeypatch):
    monkeypatch.setattr(rag, "MIN_SCORE", 0.99)
    out = rag.answer(store, "zzz qqq unrelated", llm=lambda *a: pytest.fail("model must not be called"))
    assert out["answer"] == "I could not find this in the runbooks." and out["sources"] == []
