"""
Model Manager Service - GPU memory management coordination.
Exposes load/unload/status API; actual model loading can be delegated to vLLM/Docling.
"""
import logging
import os
from enum import Enum
from typing import Any, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)


class ModelType(str, Enum):
    DOCLING = "docling"
    EMBEDDING = "embedding"
    RERANKER = "reranker"
    LLM = "llm"


class ModelStatus(BaseModel):
    loaded: bool = False
    vram_mb: Optional[int] = None
    last_used: Optional[float] = None


class ModelManager:
    """Tracks model status and coordinates load/unload (delegates to external services)."""

    def __init__(self) -> None:
        self.status: dict[ModelType, ModelStatus] = {
            t: ModelStatus(loaded=False) for t in ModelType
        }
        self.max_vram_mb = int(os.getenv("MAX_VRAM_MB", "12288"))
        self.llm_persistent = os.getenv("LLM_PERSISTENT", "true").lower() == "true"

    def get_available_vram(self) -> int:
        """Return reported available VRAM in MB (0 if no GPU in this container)."""
        try:
            import torch
            if torch.cuda.is_available():
                device = torch.cuda.current_device()
                total = torch.cuda.get_device_properties(device).total_memory / (1024**2)
                allocated = torch.cuda.memory_allocated(device) / (1024**2)
                return int(total - allocated)
        except ImportError:
            pass
        return 0

    async def load_model(self, model_type: ModelType) -> bool:
        """Mark model as loaded (coordination only; actual load is in vLLM/Docling)."""
        if self.status[model_type].loaded:
            logger.info("%s already loaded", model_type.value)
            return True
        self.status[model_type].loaded = True
        self.status[model_type].vram_mb = self._get_required_vram(model_type)
        logger.info("Coordinated load for %s", model_type.value)
        return True

    async def unload_model(self, model_type: ModelType) -> None:
        """Mark model as unloaded (LLM is persistent if configured)."""
        if model_type == ModelType.LLM and self.llm_persistent:
            logger.warning("Cannot unload persistent LLM")
            return
        self.status[model_type].loaded = False
        self.status[model_type].vram_mb = None
        logger.info("Coordinated unload for %s", model_type.value)

    def _get_required_vram(self, model_type: ModelType) -> int:
        vram = {
            ModelType.DOCLING: 1500,
            ModelType.EMBEDDING: 500,
            ModelType.RERANKER: 1000,
            ModelType.LLM: 5000,
        }
        return vram.get(model_type, 1000)


app = FastAPI(title="Model Manager Service", version="0.1.0")
manager = ModelManager()


@app.post("/models/{model_type}/load")
async def load_model(model_type: ModelType) -> dict[str, Any]:
    success = await manager.load_model(model_type)
    if not success:
        raise HTTPException(status_code=503, detail="Failed to load model")
    return {"status": "loaded", "model": model_type.value}


@app.post("/models/{model_type}/unload")
async def unload_model(model_type: ModelType) -> dict[str, Any]:
    await manager.unload_model(model_type)
    return {"status": "unloaded", "model": model_type.value}


@app.get("/status")
async def get_status() -> dict[str, Any]:
    return {
        "models": {k.value: v.model_dump() for k, v in manager.status.items()},
        "vram_available_mb": manager.get_available_vram(),
        "vram_total_mb": manager.max_vram_mb,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
