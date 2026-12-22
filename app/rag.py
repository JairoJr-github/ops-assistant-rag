"""Chunking, embeddings, pgvector store and the grounded answer."""
import hashlib
import json
import math
import os
import re
import urllib.request
from pathlib import Path

import psycopg

from .masking import mask

OLLAMA = os.getenv("OLLAMA_URL", "http://localhost:11434")
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")
CHAT_MODEL = os.getenv("CHAT_MODEL", "qwen2.5:3b")
EMBED_BACKEND = os.getenv("EMBED_BACKEND", "ollama")  # "hash" = offline, deterministic (tests/CI)
DIM = 768
MIN_SCORE = float(os.getenv("MIN_SCORE", "0.35"))


def chunk_markdown(doc: str, text: str, max_chars: int = 1500) -> list[dict]:
    """One chunk per ## section, title kept for citations. Long sections split on paragraphs."""
    title = (re.search(r"^# (.+)$", text, re.M) or [None, doc])[1].strip()
    parts = re.split(r"^## ", text, flags=re.M)
    chunks = []
    for part in parts[1:] or parts:
        section, _, body = part.partition("\n")
        section = section.strip() if parts[1:] else title
        buf = ""
        for para in body.strip().split("\n\n"):
            if buf and len(buf) + len(para) > max_chars:
                chunks.append({"doc": doc, "title": title, "section": section, "content": buf.strip()})
                buf = ""
            buf += para + "\n\n"
        if buf.strip():
            chunks.append({"doc": doc, "title": title, "section": section, "content": buf.strip()})
    return chunks


def _post(path, payload, timeout=600):
    req = urllib.request.Request(f"{OLLAMA}{path}", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def _hash_embed(text: str) -> list[float]:
    vec = [0.0] * DIM
    for word in re.findall(r"\w+", text.lower()):
        h = int(hashlib.md5(word.encode()).hexdigest(), 16)
        vec[h % DIM] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def embed(texts: list[str], kind: str = "document") -> list[list[float]]:
    if EMBED_BACKEND == "hash":
        return [_hash_embed(t) for t in texts]
    prefix = "search_query: " if kind == "query" else "search_document: "  # nomic-embed-text task prefixes
    return _post("/api/embed", {"model": EMBED_MODEL, "input": [prefix + t for t in texts]})["embeddings"]


def _vec(v):
    return "[" + ",".join(f"{x:.6f}" for x in v) + "]"


class Store:
    def __init__(self, dsn=None):
        self.dsn = dsn or os.environ["DATABASE_URL"]

    def conn(self):
        return psycopg.connect(self.dsn, autocommit=True)

    def init(self):
        with self.conn() as c:
            c.execute("CREATE EXTENSION IF NOT EXISTS vector")
            c.execute(f"""CREATE TABLE IF NOT EXISTS chunks (
                id serial PRIMARY KEY, doc text, title text, section text, content text, embedding vector({DIM}))""")

    def replace_all(self, chunks, vectors):
        with self.conn() as c, c.transaction():
            c.execute("DELETE FROM chunks")
            for ch, v in zip(chunks, vectors):
                c.execute("INSERT INTO chunks (doc, title, section, content, embedding) VALUES (%s,%s,%s,%s,%s::vector)",
                          (ch["doc"], ch["title"], ch["section"], ch["content"], _vec(v)))

    def search(self, vector, k=4):
        with self.conn() as c:
            rows = c.execute("""SELECT doc, title, section, content, 1 - (embedding <=> %s::vector) AS score
                                FROM chunks ORDER BY embedding <=> %s::vector LIMIT %s""", (_vec(vector), _vec(vector), k)).fetchall()
        return [dict(zip(("doc", "title", "section", "content", "score"), r)) for r in rows]

    def count(self):
        with self.conn() as c:
            return c.execute("SELECT count(*) FROM chunks").fetchone()[0]


def ingest(store: Store, folder: str) -> int:
    chunks = []
    for path in sorted(Path(folder).glob("**/*.md")):
        text, _ = mask(path.read_text(encoding="utf-8"))  # secrets never get stored
        chunks += chunk_markdown(path.relative_to(folder).as_posix(), text)
    store.replace_all(chunks, embed([f"{c['title']} - {c['section']}\n{c['content']}" for c in chunks]))
    return len(chunks)


SYSTEM = """You are an on-call assistant for an operations team.
Answer ONLY with information from the numbered sources the user gives you.
Format: a numbered list of short steps, each with the exact command from the source when there is one,
and each step ending with the source number in brackets. Example:
1. Confirm the problem with `some command` [2]
2. Restart the service with `other command` [1]
If the sources do not answer the question, reply exactly: I could not find this in the runbooks.
Never invent hosts, commands, credentials or numbers."""


def build_prompt(question, hits):
    ctx = "\n\n".join(f"[{i}] {h['title']} > {h['section']}\n{h['content']}" for i, h in enumerate(hits, 1))
    return f"Sources:\n{ctx}\n\nQuestion: {question}\n\nAnswer with numbered steps and source numbers:"


def generate(question, hits):
    out = _post("/api/chat", {"model": CHAT_MODEL, "stream": False, "think": False,
                              "options": {"temperature": 0.1, "num_ctx": 8192},
                              "messages": [{"role": "system", "content": SYSTEM},
                                           {"role": "user", "content": build_prompt(question, hits)}]})
    return re.sub(r"<think>.*?</think>", "", out["message"]["content"], flags=re.S).strip()


def answer(store: Store, question: str, k: int = 4, llm=generate) -> dict:
    q_masked, q_found = mask(question)
    hits = [h for h in store.search(embed([q_masked], "query")[0], k) if h["score"] >= MIN_SCORE]
    if not hits:
        return {"answer": "I could not find this in the runbooks.", "sources": [], "masked": q_found}
    text, a_found = mask(llm(q_masked, hits))
    cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", text) if 0 < int(n) <= len(hits)})
    sources = [{"n": i, "doc": h["doc"], "title": h["title"], "section": h["section"],
                "score": round(float(h["score"]), 3), "cited": i in cited, "excerpt": h["content"][:400]}
               for i, h in enumerate(hits, 1)]
    return {"answer": text, "sources": sources, "masked": sorted(set(q_found + a_found)),
            "grounded": bool(cited) or text.startswith("I could not find")}
