"""Chunk preview endpoint: list chunks by source (for file management UI)."""
from fastapi import APIRouter, Request

router = APIRouter(prefix="/chunks", tags=["chunks"])


@router.get("/")
async def get_chunks(source: str, request: Request):
    """Return chunks for a given source path (from Qdrant), including page and bbox if present."""
    qdrant_client = request.app.state.qdrant_client
    chunks = await qdrant_client.get_chunks_by_source(source)
    return {"source": source, "chunks": chunks}
