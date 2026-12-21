"""Semantic playbook retrieval over Qdrant (RETRIEVER=qdrant). It only ranks candidates.

The query is built from the typed, validated alert fields (metric, instance), never from free text, so an injection
cannot steer retrieval. The candidates then go through ContractStore.find(): exact applies_to match and the Ed25519
signature check still decide which contract (if any) is used.
"""

import hashlib
import math
import re
from collections.abc import Callable

import httpx
from qdrant_client import QdrantClient, models

from app.config import get_settings

DIM = 256


def hashing_embed(texts: list[str]) -> list[list[float]]:
    """Offline lexical embedding (feature hashing of word and character trigrams). Used when no embedding API is set."""
    out = []
    for t in texts:
        v = [0.0] * DIM
        words = re.findall(r"[a-z0-9]+", t.lower().replace("_", " "))
        for f in words + [w[i:i + 3] for w in words for i in range(max(1, len(w) - 2))]:
            v[int(hashlib.md5(f.encode()).hexdigest(), 16) % DIM] += 1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        out.append([x / n for x in v])
    return out


def gemini_embed(texts: list[str]) -> list[list[float]]:
    from app.agents.llm import _key
    r = httpx.post("https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-001:batchEmbedContents",
                   headers={"x-goog-api-key": _key()}, timeout=30,
                   json={"requests": [{"model": "models/gemini-embedding-001", "content": {"parts": [{"text": t}]}}
                                      for t in texts]})
    r.raise_for_status()
    return [e["values"] for e in r.json()["embeddings"]]


def _text(doc: dict) -> str:
    a = doc.get("applies_to") or {}
    return f"{doc.get('title', '')}. {doc.get('description', '')} metric {a.get('metric')} on {a.get('instance')}"


class PlaybookIndex:
    def __init__(self, documents: list[dict], client: QdrantClient | None = None,
                 embed: Callable[[list[str]], list[list[float]]] | None = None) -> None:
        s = get_settings()
        self.embed = embed or (gemini_embed if s.llm_provider == "gemini" else hashing_embed)
        self.client = client or QdrantClient(url=s.qdrant_url, api_key=s.qdrant_api_key.get_secret_value() if s.qdrant_api_key else None)
        self.collection = s.qdrant_collection
        vectors = self.embed([_text(d) for d in documents])
        if self.client.collection_exists(self.collection):
            self.client.delete_collection(self.collection)
        self.client.create_collection(self.collection, vectors_config=models.VectorParams(size=len(vectors[0]), distance=models.Distance.COSINE))
        self.client.upsert(self.collection, points=[
            models.PointStruct(id=i, vector=v, payload={"playbook_id": d.get("playbook_id")})
            for i, (d, v) in enumerate(zip(documents, vectors))])

    def search(self, metric: str, instance: str, k: int = 3) -> list[str]:
        hits = self.client.query_points(self.collection, query=self.embed([f"metric {metric} on {instance}"])[0], limit=k).points
        return [h.payload["playbook_id"] for h in hits]
