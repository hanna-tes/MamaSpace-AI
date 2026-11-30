"""Postgres (Neon) access, READ-ONLY use: the clinical knowledge base.

The database holds only the medical guideline chunks (LangChain's `langchain_pg_*`
tables, built by ingest.py). MamaSpace never writes anything about mothers to it:
no messages, no check-ins, no ids.
"""
from __future__ import annotations

import logging

from psycopg_pool import AsyncConnectionPool

from .config import settings

log = logging.getLogger(__name__)

pool: AsyncConnectionPool | None = None


async def open_pool() -> None:
    global pool
    if not settings.database_url:
        log.warning("DATABASE_URL not set: answers will not use the clinical knowledge base.")
        return
    pool = AsyncConnectionPool(
        settings.database_url,
        min_size=1,
        max_size=5,
        open=False,
        # Neon closes idle connections; test each one before handing it out.
        check=AsyncConnectionPool.check_connection,
        kwargs={"autocommit": True},
    )
    await pool.open(wait=True, timeout=30)
    log.info("Knowledge-base connection ready.")


async def close_pool() -> None:
    if pool is not None:
        await pool.close()


def available() -> bool:
    return pool is not None
