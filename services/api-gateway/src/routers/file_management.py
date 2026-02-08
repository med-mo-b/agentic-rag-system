"""File management API for selective ingestion and chunk preview."""
import logging
import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, UploadFile, File
from fastapi.responses import FileResponse
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/files", tags=["file-management"])

NAS_PATH = Path("/data/nas")
UPLOADS_PATH = Path("/data/uploads")

# In-memory registry: file_id -> FileMetadata (for production use a DB)
file_registry: dict[str, dict] = {}


class FileMetadata(BaseModel):
    id: str
    name: str
    path: str
    size: int
    ingested: bool
    chunk_count: int = 0


def _file_id_from_path(path: Path) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, str(path)))


def _scan_files() -> list[dict]:
    """Scan NAS and uploads and return list of file metadata."""
    files = []
    for base in (NAS_PATH, UPLOADS_PATH):
        if not base.exists():
            continue
        try:
            for fp in base.rglob("*"):
                if fp.is_file():
                    file_id = _file_id_from_path(fp)
                    if file_id not in file_registry:
                        file_registry[file_id] = {
                            "id": file_id,
                            "name": fp.name,
                            "path": str(fp),
                            "size": fp.stat().st_size,
                            "ingested": False,
                            "chunk_count": 0,
                        }
                    files.append(file_registry[file_id])
        except OSError as e:
            logger.warning("Scan %s failed: %s", base, e)
    return files


@router.get("/", response_model=list[FileMetadata])
async def list_files():
    """List available files (NAS + uploads)."""
    return [FileMetadata(**f) for f in _scan_files()]


@router.post("/{file_id}/toggle")
async def toggle_ingestion(file_id: str, request: Request):
    """Toggle ingestion: trigger ingest if not ingested (ingest-on only for now)."""
    if file_id not in file_registry:
        raise HTTPException(status_code=404, detail="File not found")
    meta = file_registry[file_id]
    client = request.app.state.http_client
    ingestion_url = request.app.state.ingestion_service_url
    if not meta["ingested"]:
        try:
            response = await client.post(
                f"{ingestion_url}/ingest/",
                json={"file_path": meta["path"]},
            )
            response.raise_for_status()
            data = response.json()
            meta["ingested"] = True
            meta["chunk_count"] = data.get("chunks_created", 0)
        except Exception as e:
            logger.error("Ingest failed for %s: %s", file_id, e)
            raise HTTPException(status_code=500, detail=str(e)) from e
    else:
        meta["ingested"] = False
        meta["chunk_count"] = 0
    return FileMetadata(**meta)


@router.post("/upload", response_model=FileMetadata)
async def upload_file(file: UploadFile = File(...)):
    """Upload a new file to /data/uploads."""
    UPLOADS_PATH.mkdir(parents=True, exist_ok=True)
    dest = UPLOADS_PATH / (file.filename or "upload")
    try:
        with dest.open("wb") as f:
            shutil.copyfileobj(file.file, f)
    except OSError as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
    file_id = str(uuid.uuid4())
    file_registry[file_id] = {
        "id": file_id,
        "name": dest.name,
        "path": str(dest),
        "size": dest.stat().st_size,
        "ingested": False,
        "chunk_count": 0,
    }
    return FileMetadata(**file_registry[file_id])


@router.get("/{file_id}/chunks")
async def get_file_chunks(file_id: str, request: Request):
    """Get chunks for a file (proxy to ingestion-service GET /chunks?source=)."""
    if file_id not in file_registry:
        raise HTTPException(status_code=404, detail="File not found")
    meta = file_registry[file_id]
    if not meta["ingested"]:
        raise HTTPException(status_code=400, detail="File not ingested yet")
    client = request.app.state.http_client
    ingestion_url = request.app.state.ingestion_service_url
    try:
        response = await client.get(
            f"{ingestion_url}/chunks/",
            params={"source": meta["path"]},
        )
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.error("Chunks fetch failed for %s: %s", file_id, e)
        raise HTTPException(status_code=502, detail=str(e)) from e


@router.get("/{file_id}/pdf")
async def get_pdf_file(file_id: str):
    """Serve PDF file for preview."""
    if file_id not in file_registry:
        raise HTTPException(status_code=404, detail="File not found")
    path = Path(file_registry[file_id]["path"])
    if not path.exists():
        raise HTTPException(status_code=404, detail="File not found on disk")
    if path.suffix.lower() != ".pdf":
        raise HTTPException(status_code=400, detail="Not a PDF file")
    return FileResponse(path, media_type="application/pdf")
