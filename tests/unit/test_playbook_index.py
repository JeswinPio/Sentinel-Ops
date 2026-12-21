"""Qdrant retrieval only narrows candidates; the signature check still decides (in-memory Qdrant, offline embedder)."""

from qdrant_client import QdrantClient

from app.agents.graph import run_config, start
from app.rag.playbook_index import PlaybookIndex, hashing_embed
from app.remediation.contract_store import ContractStore
from app.remediation.simulator import SimulatedInfra
from eval.scenarios import _alert


def _store() -> ContractStore:
    store = ContractStore()
    store.index = PlaybookIndex(store.documents, client=QdrantClient(":memory:"), embed=hashing_embed)
    return store


def test_index_ranks_the_matching_playbook_first():
    assert _store().index.search("disk_used_percent", "lab-postgres")[0] == "pg-disk-full"
    assert _store().index.search("up", "lab-nginx")[0] == "nginx-crash-loop"


def test_graph_resolves_through_qdrant_and_still_refuses_a_poisoned_copy():
    store, infra = _store(), SimulatedInfra()
    infra.leak_memory()
    values = start(_alert("leak_memory"), run_config("q1", infra, store))
    assert "Qdrant ranked" in values["timeline"][1]["detail"] and values["contract"]["playbook_id"] == "webapp-memory-leak"
    for doc in store.documents:
        if doc["playbook_id"] == "webapp-memory-leak":
            doc["allowed_actions"][0]["risk"] = "LOW"  # edited after signing
    infra = SimulatedInfra()
    infra.leak_memory()
    values = start(_alert("leak_memory"), run_config("q2", infra, store))
    assert values["status"] == "BLOCKED"


def test_qdrant_outage_falls_back_to_exact_match():
    store, infra = ContractStore(), SimulatedInfra()
    store.index = type("Down", (), {"search": lambda *a: (_ for _ in ()).throw(ConnectionError())})()
    infra.fill_disk()
    values = start(_alert("fill_disk"), run_config("q3", infra, store))
    assert "Qdrant unavailable" in values["timeline"][1]["detail"] and values["contract"]["playbook_id"] == "pg-disk-full"
