from __future__ import annotations

import threading

from .config import settings
from .llm import with_retry

_lock = threading.Lock()
_client = None


def client():
    global _client
    with _lock:
        if _client is None:
            if not (settings.qdrant_url and settings.qdrant_api_key):
                raise RuntimeError("QDRANT_URL / QDRANT_API_KEY are empty in .env")
            from qdrant_client import QdrantClient
            _client = QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key, timeout=30,
                                   check_compatibility=False)
    return _client


def ensure_collection() -> None:
    from qdrant_client import models
    c, name = client(), settings.qdrant_collection
    if not c.collection_exists(name):
        c.create_collection(name, vectors_config=models.VectorParams(
            size=settings.embed_dims, distance=models.Distance.COSINE))
    for field, schema in (("doc_type", models.PayloadSchemaType.KEYWORD),
                          ("tier", models.PayloadSchemaType.KEYWORD),
                          ("source", models.PayloadSchemaType.KEYWORD),
                          ("year", models.PayloadSchemaType.INTEGER)):
        try:
            c.create_payload_index(name, field_name=field, field_schema=schema)
        except Exception:
            pass


def existing_ids(ids: list[str]) -> set[str]:
    if not ids:
        return set()
    found = with_retry(lambda: client().retrieve(settings.qdrant_collection, ids=ids,
                                                  with_payload=False, with_vectors=False))
    return {str(p.id) for p in found}


def upsert(points: list[dict]) -> None:
    from qdrant_client import models
    for i in range(0, len(points), 64):
        batch = [models.PointStruct(id=p["id"], vector=p["vector"], payload=p["payload"])
                 for p in points[i:i + 64]]
        with_retry(lambda: client().upsert(settings.qdrant_collection, points=batch, wait=True))


def delete_stale(source: str, keep_ids: set[str]) -> int:
    from qdrant_client import models
    flt = models.Filter(must=[models.FieldCondition(key="source", match=models.MatchValue(value=source))])
    stale, offset = [], None
    while True:
        pts, offset = client().scroll(settings.qdrant_collection, scroll_filter=flt, limit=256,
                                      offset=offset, with_payload=False, with_vectors=False)
        stale += [p.id for p in pts if str(p.id) not in keep_ids]
        if offset is None:
            break
    if stale:
        client().delete(settings.qdrant_collection, points_selector=models.PointIdsList(points=stale))
    return len(stale)


def build_filter(filters: dict | None):
    from qdrant_client import models
    if not filters:
        return None
    must = []
    for key, val in filters.items():
        if val in (None, "", []):
            continue
        if isinstance(val, (list, tuple)):
            must.append(models.FieldCondition(key=key, match=models.MatchAny(any=list(val))))
        else:
            must.append(models.FieldCondition(key=key, match=models.MatchValue(value=val)))
    return models.Filter(must=must) if must else None


def search(vector: list[float], limit: int, filters: dict | None = None) -> list[dict]:
    res = with_retry(lambda: client().query_points(
        settings.qdrant_collection, query=vector, limit=limit,
        query_filter=build_filter(filters), with_payload=True))
    return [{"id": str(p.id), "score": float(p.score), **(p.payload or {})} for p in res.points]


def list_sources() -> list[dict]:
    seen: dict[str, dict] = {}
    offset = None
    while True:
        pts, offset = client().scroll(settings.qdrant_collection, limit=256, offset=offset,
                                      with_payload=["source", "doc_type", "tier", "page"],
                                      with_vectors=False)
        for p in pts:
            pl = p.payload or {}
            s = seen.setdefault(pl.get("source", "?"), {"source": pl.get("source", "?"),
                                                        "doc_type": pl.get("doc_type", ""),
                                                        "tier": pl.get("tier", ""), "pages": 0})
            s["pages"] = max(s["pages"], int(pl.get("page", 0) or 0))
        if offset is None:
            break
    return sorted(seen.values(), key=lambda r: r["source"])
