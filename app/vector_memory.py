"""
Local semantic memory index.
- SentenceTransformer creates multilingual embeddings on this computer.
- ChromaDB persists vectors locally.
- If optional packages/model are unavailable, caller can fall back to lexical search.
"""
from pathlib import Path
import hashlib
from threading import Lock

from app.config import settings

_lock = Lock()
_model = None
_client = None
_collection = None
_last_error = None


def _load():
    global _model, _client, _collection, _last_error
    if not settings.VECTOR_MEMORY_ENABLED:
        raise RuntimeError("Vector memory VECTOR_MEMORY_ENABLED=false holatida.")
    with _lock:
        if _model is None or _collection is None:
            try:
                from sentence_transformers import SentenceTransformer
                import chromadb

                # Model is downloaded once, then reused from the local Hugging Face cache.
                _model = SentenceTransformer(settings.VECTOR_MODEL)
                Path(settings.VECTOR_DB_PATH).mkdir(parents=True, exist_ok=True)
                _client = chromadb.PersistentClient(path=settings.VECTOR_DB_PATH)
                _collection = _client.get_or_create_collection(
                    name="companion_memories",
                    metadata={"hnsw:space": "cosine"},
                )
                _last_error = None
            except Exception as exc:
                _last_error = f"{type(exc).__name__}: {exc}"
                _model = _client = _collection = None
                raise RuntimeError(f"Semantik xotira ishga tushmadi: {_last_error}") from exc
    return _model, _collection


def status():
    return {
        "enabled": bool(settings.VECTOR_MEMORY_ENABLED),
        "ready": _collection is not None and _model is not None,
        "model": settings.VECTOR_MODEL,
        "database_path": settings.VECTOR_DB_PATH,
        "last_error": _last_error,
    }


def _encode(model, texts):
    vectors = model.encode(
        texts,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )
    return vectors.tolist()


def search_vector_memories(user_id, query, limit=8, memory_type=None):
    model, collection = _load()
    where = {"user_id": user_id}
    if memory_type:
        where = {"$and": [{"user_id": user_id}, {"memory_type": memory_type}]}

    count = collection.count()
    if count == 0:
        return []

    query_vector = _encode(model, [query])[0]
    result = collection.query(
        query_embeddings=[query_vector],
        n_results=min(max(1, int(limit)), count),
        where=where,
        include=["metadatas", "distances"],
    )
    ids = (result.get("ids") or [[]])[0]
    distances = (result.get("distances") or [[]])[0]
    output = []
    for memory_id, distance in zip(ids, distances):
        # Chroma cosine distance: 0 means identical; 2 means opposite.
        score = max(0.0, min(1.0, 1.0 - float(distance)))
        output.append({"id": int(memory_id), "vector_score": score})
    return output


def sync_user_memories(user_id, rows):
    """Upsert changed active memories and remove deleted/archived records for this user."""
    model, collection = _load()
    existing = collection.get(
        where={"user_id": user_id},
        include=["metadatas"],
    )
    existing_ids = set(existing.get("ids") or [])
    existing_meta = dict(zip(
        existing.get("ids") or [],
        existing.get("metadatas") or [],
    ))

    current = {str(row["id"]): row for row in rows}
    stale = list(existing_ids - set(current))
    if stale:
        collection.delete(ids=stale)

    changed = []
    for key, row in current.items():
        meta = existing_meta.get(key) or {}
        content_hash = hashlib.sha256(row["content"].encode("utf-8")).hexdigest()
        if key not in existing_ids or meta.get("content_hash") != content_hash:
            changed.append((key, row))

    if changed:
        ids = [key for key, _ in changed]
        docs = [row["content"] for _, row in changed]
        vectors = _encode(model, docs)
        metadatas = [{
            "user_id": user_id,
            "updated_at": row["updated_at"] or "",
            "content_hash": hashlib.sha256(row["content"].encode("utf-8")).hexdigest(),
            "memory_type": row["memory_type"] or "semantic",
            "importance": int(row["importance"] or 3),
        } for _, row in changed]
        collection.upsert(ids=ids, documents=docs, embeddings=vectors, metadatas=metadatas)
    return len(current)


def reset_index_for_user(user_id):
    """Remove a user's vectors; the next semantic search rebuilds from SQLite."""
    try:
        _, collection = _load()
        result = collection.get(where={"user_id": user_id}, include=[])
        ids = result.get("ids") or []
        if ids:
            collection.delete(ids=ids)
        return len(ids)
    except Exception:
        return 0
