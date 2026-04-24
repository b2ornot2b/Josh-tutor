"""RAG service — ChromaDB per-subject collections, sentence-transformers embeddings."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

import chromadb
from chromadb.api import ClientAPI
from chromadb.api.models.Collection import Collection
from chromadb.config import Settings as ChromaSettings

from backend.app.config import settings
from backend.app.services.pdf_parser import Chunk

_DB_DIR = Path(settings.VECTOR_DB_PATH).resolve()
_MODEL_NAME = settings.EMBEDDING_MODEL

_client_lock = threading.Lock()
_client: ClientAPI | None = None
_embedder = None


def _get_client() -> ClientAPI:
    global _client
    if _client is None:
        with _client_lock:
            if _client is None:
                _DB_DIR.mkdir(parents=True, exist_ok=True)
                _client = chromadb.PersistentClient(
                    path=str(_DB_DIR),
                    settings=ChromaSettings(anonymized_telemetry=False),
                )
    return _client


def _get_embedder():
    global _embedder
    if _embedder is None:
        with _client_lock:
            if _embedder is None:
                from sentence_transformers import SentenceTransformer

                _embedder = SentenceTransformer(_MODEL_NAME)
    return _embedder


def embed(texts: list[str]):
    """Public wrapper so other services can reuse the loaded sentence-transformer.

    Returns a numpy array of shape (len(texts), dim). Lazy-loads the model.
    """
    model = _get_embedder()
    return model.encode(list(texts), show_progress_bar=False)


def _collection_name(subject: str) -> str:
    slug = subject.lower().replace(" ", "-")
    return f"subj-{slug}"


def _get_or_create(subject: str) -> Collection:
    client = _get_client()
    return client.get_or_create_collection(
        name=_collection_name(subject),
        metadata={"subject": subject},
    )


@dataclass(slots=True)
class Passage:
    text: str
    subject: str
    book: str
    chapter: int | None
    page: int
    score: float  # lower is closer (Chroma returns distances)


def ingest_chunks(chunks: list[Chunk], *, batch_size: int = 128) -> int:
    if not chunks:
        return 0
    embedder = _get_embedder()
    by_subject: dict[str, list[Chunk]] = {}
    for c in chunks:
        by_subject.setdefault(c.subject, []).append(c)
    total = 0
    for subject, subj_chunks in by_subject.items():
        coll = _get_or_create(subject)
        for start in range(0, len(subj_chunks), batch_size):
            batch = subj_chunks[start : start + batch_size]
            ids = [c.id for c in batch]
            docs = [c.text for c in batch]
            metas = [c.meta for c in batch]
            embeds = embedder.encode(docs, show_progress_bar=False).tolist()
            coll.upsert(ids=ids, documents=docs, metadatas=metas, embeddings=embeds)
            total += len(batch)
    return total


def retrieve(
    query: str,
    *,
    subject: str,
    chapter: int | None = None,
    book: str | None = None,
    k: int = 5,
) -> list[Passage]:
    if not query.strip():
        return []
    coll = _get_or_create(subject)
    embedder = _get_embedder()
    q_vec = embedder.encode([query], show_progress_bar=False).tolist()

    where_clauses: list[dict] = []
    if chapter is not None:
        where_clauses.append({"chapter": chapter})
    if book is not None:
        where_clauses.append({"book": book})
    if len(where_clauses) == 0:
        where_filter = None
    elif len(where_clauses) == 1:
        where_filter = where_clauses[0]
    else:
        where_filter = {"$and": where_clauses}

    res = coll.query(
        query_embeddings=q_vec,
        n_results=k,
        where=where_filter,
    )
    if not res["ids"] or not res["ids"][0]:
        return []

    docs = res["documents"][0]
    metas = res["metadatas"][0]
    dists = res["distances"][0]
    out: list[Passage] = []
    for doc, meta, dist in zip(docs, metas, dists, strict=False):
        out.append(
            Passage(
                text=doc,
                subject=meta.get("subject", subject),
                book=meta.get("book", ""),
                chapter=(
                    meta["chapter"] if meta.get("chapter", -1) != -1 else None
                ),
                page=int(meta.get("page", 0) or 0),
                score=float(dist),
            )
        )
    return out


def subject_stats() -> dict[str, int]:
    client = _get_client()
    out: dict[str, int] = {}
    for coll_info in client.list_collections():
        # Chroma v0.6+ returns bare names from list_collections; older releases
        # return objects. Handle both.
        name = coll_info if isinstance(coll_info, str) else coll_info.name
        coll = client.get_collection(name)
        meta = getattr(coll, "metadata", None) or {}
        subject = meta.get("subject") or name.removeprefix("subj-")
        out[subject] = coll.count()
    return out


def reset_subject(subject: str) -> None:
    client = _get_client()
    try:
        client.delete_collection(_collection_name(subject))
    except Exception:  # noqa: BLE001
        pass


def reset_all() -> None:
    client = _get_client()
    for coll_info in list(client.list_collections()):
        name = coll_info if isinstance(coll_info, str) else coll_info.name
        try:
            client.delete_collection(name)
        except Exception:  # noqa: BLE001
            pass
