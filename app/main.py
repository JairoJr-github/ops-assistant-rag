import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import rag

KNOWLEDGE = os.getenv("KNOWLEDGE_DIR", "knowledge")
app = FastAPI(title="ops-assistant-rag")
store = rag.Store()


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=2000)


@app.on_event("startup")
def startup():
    store.init()
    if store.count() == 0:
        rag.ingest(store, KNOWLEDGE)


@app.get("/")
def ui():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok", "chunks": store.count(), "chat_model": rag.CHAT_MODEL, "embed": rag.EMBED_BACKEND}


@app.post("/ingest")
def ingest():
    return {"chunks": rag.ingest(store, KNOWLEDGE)}


@app.post("/ask")
def ask(q: Question):
    try:
        return rag.answer(store, q.question)
    except OSError as exc:  # model server down or timed out
        raise HTTPException(503, f"model unavailable: {exc}") from exc
