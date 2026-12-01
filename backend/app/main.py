from __future__ import annotations

import logging
import re
import secrets
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import sessions, tracing
from .config import DOC_TYPES, settings
from .pipeline import run

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("finalrag.api")


def _warm() -> None:
    try:
        from .sql_path import connection
        connection()
        log.info("DuckDB tables loaded")
    except Exception as e:
        log.warning("DuckDB warm-up failed: %s", e)


@asynccontextmanager
async def lifespan(_: FastAPI):
    threading.Thread(target=_warm, daemon=True).start()
    yield


app = FastAPI(title="Northbeam Sales & Product Intelligence Assistant", version="1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=list(settings.allowed_origins),
                   allow_methods=["GET", "POST", "OPTIONS"], allow_headers=["*"])


def passcode(request: Request) -> None:
    given = request.headers.get("x-demo-passcode") or request.query_params.get("passcode") or ""
    if not secrets.compare_digest(given, settings.demo_passcode):
        raise HTTPException(401, "Wrong or missing passcode")


_hits: dict[str, deque] = defaultdict(deque)
_hits_lock = threading.Lock()


def rate_limit(request: Request) -> None:
    ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "?")).split(",")[0].strip()
    now = time.time()
    with _hits_lock:
        q = _hits[ip]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= settings.rate_limit_per_min:
            raise HTTPException(429, "Too many requests, wait a minute")
        q.append(now)




class ChatIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    session_id: str | None = Field(default=None, max_length=64)
    mode: str = Field(default="auto", pattern="^(auto|docs|sql)$")
    prompt_version: str | None = Field(default=None, pattern=r"^v\d+$")


@app.get("/health")
def health() -> dict:
    return {"status": "ok",
            "configured": {"gemini": bool(settings.gemini_api_key), "groq": bool(settings.groq_api_key),
                           "cohere": bool(settings.cohere_api_key), "qdrant": bool(settings.qdrant_url),
                           "langfuse": bool(settings.langfuse_public_key)}}


@app.post("/chat", dependencies=[Depends(passcode), Depends(rate_limit)])
def chat(body: ChatIn) -> dict:
    hist = sessions.history(body.session_id)
    try:
        res = run(body.question.strip(), session_id=body.session_id, mode=body.mode,
                  history=hist, prompt_version=body.prompt_version)
    except Exception as e:
        log.exception("chat failed")
        raise HTTPException(502, f"The assistant failed: {type(e).__name__}: {str(e)[:300]}") from e
    finally:
        tracing.flush()
    sessions.save_turn(res["session_id"], body.question, res)
    return res


@app.get("/sources", dependencies=[Depends(passcode)])
def sources() -> dict:
    from .vectorstore import list_sources
    try:
        return {"sources": list_sources()}
    except Exception as e:
        raise HTTPException(502, f"Vector store unavailable: {e}") from e


def _safe_pdf(name: str) -> Path:
    if not re.fullmatch(r"[\w .()-]+\.pdf", name):
        raise HTTPException(400, "Bad file name")
    for folder in (settings.docs_dir, settings.uploads_dir):
        p = (folder / name).resolve()
        if p.parent == folder.resolve() and p.exists():
            return p
    raise HTTPException(404, "File not found")


@app.get("/files/{name}", dependencies=[Depends(passcode)])
def files(name: str):
    return FileResponse(_safe_pdf(name), media_type="application/pdf",
                        headers={"Content-Disposition": f'inline; filename="{name}"'})


@app.post("/upload", dependencies=[Depends(passcode), Depends(rate_limit)])
def upload(file: UploadFile = File(...), doc_type: str = Form("rfp_response"),
           tier: str = Form(""), year: str = Form("")) -> dict:
    if doc_type not in DOC_TYPES:
        raise HTTPException(400, f"doc_type must be one of {DOC_TYPES}")
    name = re.sub(r"[^\w .()-]", "_", Path(file.filename or "upload.pdf").name)
    if not name.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are accepted")
    data = file.file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File is larger than {settings.max_upload_mb} MB")
    if not data.startswith(b"%PDF"):
        raise HTTPException(400, "That file is not a PDF")
    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    path = settings.uploads_dir / name
    path.write_bytes(data)
    from .ingest import ingest_file
    try:
        with tracing.span("upload", input={"file": name, "doc_type": doc_type}):
            r = ingest_file(path, {"doc_type": doc_type, "tier": tier.lower(),
                                   "year": int(year) if year.isdigit() else None})
    except Exception as e:
        log.exception("ingest failed")
        raise HTTPException(502, f"Could not index the file: {e}") from e
    finally:
        tracing.flush()
    return r
