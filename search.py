"""Semantic search across video insights using Gemini embeddings."""

from __future__ import annotations

import struct
from typing import Any

import numpy as np

import config
import db
from logutil import get_logger

logger = get_logger(__name__)


def _embed_texts(texts: list[str]) -> list[list[float]]:
    if not config.GEMINI_API_KEY or not texts:
        return []
    from google import genai

    client = genai.Client(api_key=config.GEMINI_API_KEY)
    response = client.models.embed_content(
        model=config.EMBEDDING_MODEL,
        contents=texts,
    )
    embeddings = getattr(response, "embeddings", None) or []
    out: list[list[float]] = []
    for item in embeddings:
        values = getattr(item, "values", None)
        if values is not None:
            out.append(list(values))
    return out


def generate_embeddings_for_video(video_id: str, structured_insights: dict) -> list[dict]:
    """Generate and store embeddings for each insight chunk (non-fatal)."""
    if not config.GEMINI_API_KEY:
        return []

    insights = structured_insights.get("insights", [])
    if not insights:
        return []

    db.delete_embeddings(video_id)
    chunks: list[dict[str, Any]] = []
    for i, ins in enumerate(insights):
        topic = ins.get("topic") or ins.get("title") or ""
        points = ins.get("points") or []
        content = ins.get("content") or ""
        body = content if content else " ".join(str(p) for p in points)
        text = f"{topic}: {body}".strip(": ")
        chunks.append({
            "video_id": video_id,
            "chunk_index": i,
            "chunk_text": text,
            "chunk_title": topic,
            "timestamp_seconds": ins.get("timestamp_seconds"),
        })

    texts = [c["chunk_text"] for c in chunks]
    try:
        vectors = _embed_texts(texts)
        if len(vectors) != len(chunks):
            logger.warning("[search] Embedding count mismatch for %s", video_id)
            return []
        for chunk, emb in zip(chunks, vectors):
            chunk["embedding"] = struct.pack(f"{len(emb)}f", *emb)
        db.store_embeddings(video_id, chunks)
        logger.info("[search] Stored %d embeddings for %s", len(chunks), video_id)
        return chunks
    except Exception as exc:
        logger.warning("[search] Embedding generation failed: %s", exc)
        return []


def search_insights(query: str, top_k: int = 10) -> list[dict]:
    """Search across all video insights. Returns ranked results."""
    if not config.GEMINI_API_KEY or not query.strip():
        return []

    try:
        vectors = _embed_texts([query.strip()])
        if not vectors:
            return []
        query_emb = np.array(vectors[0], dtype=np.float32)
    except Exception as exc:
        logger.warning("[search] Query embedding failed: %s", exc)
        return []

    all_rows = db.get_all_embeddings()
    if not all_rows:
        return []

    results: list[dict] = []
    q_norm = np.linalg.norm(query_emb) + 1e-8
    for row in all_rows:
        emb_bytes = row["embedding"]
        n_floats = len(emb_bytes) // 4
        stored_emb = np.array(struct.unpack(f"{n_floats}f", emb_bytes), dtype=np.float32)
        s_norm = np.linalg.norm(stored_emb) + 1e-8
        similarity = float(np.dot(query_emb, stored_emb) / (q_norm * s_norm))
        results.append({
            "video_id": row["video_id"],
            "chunk_title": row.get("chunk_title", ""),
            "chunk_text": row.get("chunk_text", ""),
            "timestamp_seconds": row.get("timestamp_seconds"),
            "score": similarity,
        })

    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:top_k]
