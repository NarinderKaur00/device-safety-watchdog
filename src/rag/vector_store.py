"""
Phase 2 — the RAG search engine.

Turns the raw FDA recall records into something an AI can search *by meaning*.

How it works (plain words):
  - Each recall is turned into a short text ("document").
  - fastembed converts that text into a vector (a list of numbers that captures
    its meaning). This runs locally — no internet, no API.
  - Qdrant stores those vectors in a local database on disk.
  - When we ask a question (e.g. "problems with the hip implant"), we embed the
    question too and ask Qdrant for the closest vectors. That's "semantic search".
"""
from __future__ import annotations

import json
from functools import lru_cache
from typing import Any, Iterable

from fastembed import TextEmbedding
from qdrant_client import QdrantClient, models

import config

COLLECTION = "device_recalls"
# A small, fast, local embedding model (downloaded once by fastembed).
EMBED_MODEL = "BAAI/bge-small-en-v1.5"


@lru_cache(maxsize=1)
def get_embedder() -> TextEmbedding:
    """Load the local embedding model once and reuse it."""
    return TextEmbedding(model_name=EMBED_MODEL)


def embed(texts: Iterable[str]) -> list[list[float]]:
    """Turn a list of texts into a list of vectors (plain Python lists)."""
    return [vec.tolist() for vec in get_embedder().embed(list(texts))]


@lru_cache(maxsize=1)
def get_client() -> QdrantClient:
    """Open the local on-disk Qdrant database once (reused to avoid file locks)."""
    config.VECTOR_DB_DIR.mkdir(parents=True, exist_ok=True)
    return QdrantClient(path=str(config.VECTOR_DB_DIR))


def _recall_to_text(rec: dict[str, Any]) -> str:
    """Build the text we embed — the fields that describe the safety problem."""
    return (
        f"Device: {rec.get('product', '')}. "
        f"Manufacturer: {rec.get('firm', '')}. "
        f"Recall reason: {rec.get('reason', '')}. "
        f"Severity: {rec.get('classification', '')}."
    )


def build_index(batch_size: int = 64, reset: bool = False) -> int:
    """
    Load data/recalls.json and index every recall into Qdrant.

    We embed in small batches and print progress, because embedding runs on the
    CPU and can take a minute or two. This cost happens only ONCE — the index is
    saved to disk, so later runs and all searches are fast.

    The build is RESUMABLE: if it was interrupted, re-running continues from
    where it stopped instead of starting over. Pass reset=True to rebuild fully.
    """
    with open(config.RECALLS_FILE, encoding="utf-8") as f:
        recalls = json.load(f)

    documents = [_recall_to_text(r) for r in recalls]
    total = len(documents)

    client = get_client()
    if reset and client.collection_exists(COLLECTION):
        client.delete_collection(COLLECTION)

    # Create the collection once (we need the vector size, so embed one doc).
    if not client.collection_exists(COLLECTION):
        dim = len(embed([documents[0]])[0])
        client.create_collection(
            collection_name=COLLECTION,
            vectors_config=models.VectorParams(size=dim, distance=models.Distance.COSINE),
        )

    # Resume: how many are already indexed? (ids are 0..N-1, inserted in order.)
    already = client.count(collection_name=COLLECTION).count
    if already >= total:
        print(f"  index already complete: {already}/{total} records", flush=True)
        return total
    if already:
        print(f"  resuming from {already}/{total} records", flush=True)

    for start in range(already, total, batch_size):
        chunk_docs = documents[start : start + batch_size]
        chunk_recalls = recalls[start : start + batch_size]
        vectors = embed(chunk_docs)
        points = [
            models.PointStruct(id=start + j, vector=vectors[j], payload=chunk_recalls[j])
            for j in range(len(vectors))
        ]
        client.upsert(collection_name=COLLECTION, points=points)
        print(f"  indexed {min(start + batch_size, total)}/{total} records", flush=True)

    return total


def search(query: str, limit: int = 5) -> list[dict[str, Any]]:
    """
    Find the recalls most relevant to `query`.

    Returns a list of dicts: the original recall fields plus a `score`
    (higher = more relevant).
    """
    client = get_client()
    qvec = embed([query])[0]
    resp = client.query_points(collection_name=COLLECTION, query=qvec, limit=limit)
    results = []
    for point in resp.points:
        rec = dict(point.payload)
        rec["score"] = round(point.score, 3)
        results.append(rec)
    return results


if __name__ == "__main__":
    print("Building the search index from data/recalls.json ...")
    n = build_index()
    print(f"Indexed {n} recall records.\n")

    for q in ["hip implant loosening", "infusion pump battery failure"]:
        print(f'Search: "{q}"')
        for r in search(q, limit=3):
            print(f"  [score {r['score']}] {r['classification']}  {r['product'][:55]}")
        print()
