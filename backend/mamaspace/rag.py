"""Retrieval from the existing pgvector knowledge base.

Why not LangChain + sentence-transformers any more?
  torch + sentence-transformers need ~1 GB of RAM, more than Render's free 512 MB.
  FastEmbed runs the *same* all-MiniLM-L6-v2 model through ONNX in ~150 MB and
  produces the same 384-dim vectors, so the vectors already in Neon keep working.

We query LangChain's tables directly with SQL (cosine distance, LangChain's default).
"""
from __future__ import annotations

import asyncio
import logging
import os
from dataclasses import dataclass

from . import db
from .config import settings

log = logging.getLogger(__name__)

_model = None
_model_lock = asyncio.Lock()


@dataclass
class Chunk:
    content: str
    source: str


async def _get_model():
    global _model
    if _model is None:
        async with _model_lock:
            if _model is None:
                from fastembed import TextEmbedding  # imported lazily: heavy

                _model = await asyncio.to_thread(TextEmbedding, settings.embedding_model)
    return _model


async def warm_up() -> None:
    """Load the embedding model at startup so the first mother doesn't wait."""
    try:
        await embed("hello")
    except Exception:  # pragma: no cover
        log.exception("Embedding warm-up failed")


async def embed(text: str) -> list[float]:
    model = await _get_model()
    vectors = await asyncio.to_thread(lambda: list(model.embed([text])))
    return [float(x) for x in vectors[0]]


_SEARCH_SQL = """
SELECT e.document, e.cmetadata ->> 'source' AS source
FROM langchain_pg_embedding e
JOIN langchain_pg_collection c ON c.uuid = e.collection_id
WHERE c.name = %s
ORDER BY e.embedding <=> %s::vector
LIMIT %s
"""


def _pretty_source(path: str | None) -> str:
    if not path:
        return "Clinical guideline"
    name = os.path.splitext(os.path.basename(path))[0]
    return name.replace("_", " ").replace("-", " ").strip() or "Clinical guideline"


async def search(query: str, k: int = 4) -> list[Chunk]:
    if not db.available() or not query.strip():
        return []
    try:
        vector = await embed(query)
        literal = "[" + ",".join(f"{x:.7f}" for x in vector) + "]"
        async with db.pool.connection() as conn:
            cur = await conn.execute(_SEARCH_SQL, (settings.collection_name, literal, k))
            rows = await cur.fetchall()
        return [Chunk(content=r[0], source=_pretty_source(r[1])) for r in rows]
    except Exception:
        # Retrieval failing must never block a reply to a mother.
        log.exception("Retrieval failed; answering without context")
        return []
