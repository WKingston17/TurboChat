"""Routes /research : documents, questions, configuration."""
import logging
import os
import threading
from typing import Optional

import requests
from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from config import DATA_DIR
from .engine import Engine, IngestError
from .web import UnsafeURL

router = APIRouter(prefix="/research", tags=["research"])
log = logging.getLogger("turbochat.research")

MAX_UPLOAD_BYTES = int(os.environ.get("MAX_UPLOAD_MB", "20")) * 1024 * 1024
_engine: Optional[Engine] = None
_lock = threading.Lock()


def get_engine() -> Engine:
    global _engine
    with _lock:
        if _engine is None:
            _engine = Engine.from_env(DATA_DIR)
        return _engine


def set_engine(engine: Optional[Engine]):
    """Utilisé par les tests pour injecter un moteur."""
    global _engine
    _engine = engine


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=10)
    rerank: bool = True
    hybrid: bool = True


class UrlRequest(BaseModel):
    url: str = Field(min_length=8, max_length=2000)


@router.get("/config")
def config():
    e = get_engine()
    return {"provider": e.provider.name, "embedder": e.embedder.name, "max_upload_mb": MAX_UPLOAD_BYTES // (1024 * 1024)}


@router.get("/documents")
def list_documents():
    return {"documents": get_engine().store.documents()}


@router.post("/documents", status_code=201)
async def upload(file: UploadFile = File(...)):
    name = os.path.basename((file.filename or "").replace("\\", "/")) or "document"
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, f"Fichier trop volumineux (maximum {MAX_UPLOAD_BYTES // (1024 * 1024)} Mo)")
    try:
        return get_engine().ingest_bytes(name, data)
    except IngestError as e:
        raise HTTPException(415 if "pris en charge" in str(e) else 422, str(e))


@router.post("/documents/url", status_code=201)
def add_url(req: UrlRequest):
    try:
        return get_engine().ingest_url(req.url)
    except UnsafeURL as e:
        raise HTTPException(400, str(e))
    except IngestError as e:
        raise HTTPException(422, str(e))
    except requests.RequestException as e:
        raise HTTPException(502, f"Téléchargement impossible ({type(e).__name__})")


@router.delete("/documents/{doc_id}")
def delete_document(doc_id: str):
    if not get_engine().store.delete_document(doc_id):
        raise HTTPException(404, "Document introuvable")
    return {"deleted": doc_id}


@router.post("/ask")
def ask(req: AskRequest):
    try:
        return get_engine().ask(req.question, k=req.top_k, rerank=req.rerank, hybrid=req.hybrid)
    except requests.RequestException as e:
        # Le message d'une exception requests peut contenir l'URL : on ne renvoie que le type
        log.warning("Échec du fournisseur LLM : %s", type(e).__name__)
        raise HTTPException(502, f"Le fournisseur de modèle ne répond pas ({type(e).__name__})")
