# ops-assistant-rag

[![ci](https://github.com/JairoJr-github/ops-assistant-rag/actions/workflows/ci.yml/badge.svg)](https://github.com/JairoJr-github/ops-assistant-rag/actions/workflows/ci.yml)
![license](https://img.shields.io/badge/license-MIT-black)

An on-call assistant that answers from **your** runbooks. Ask in plain words during an incident, get the steps with the source of every step. It masks secrets and personal data, runs on your own server with local models, and costs nothing per question.

![demo](docs/img/demo.gif)

*Real questions to the assistant running in Docker on a 4-core server without a GPU.*

## The problem

At 2 a.m. the runbook exists, but nobody finds the right page fast enough. Wikis are long, search is keyword-only, and pasting logs full of hostnames and passwords into a public chatbot is not an option for most companies.

## What it does

- **Answers only from the sources.** Every step ends with the number of the runbook section it came from. When the runbooks do not cover the question it says *"I could not find this in the runbooks."* and does not call the model at all if nothing relevant was retrieved.
- **Masks sensitive data three times:** before storing (secrets never reach the database), before the model (the question) and in the answer. Passwords, API keys, tokens, private keys, connection strings, e-mails, IPs, phones, card numbers (Luhn-checked) and CPF.
- **Cites real headings.** Runbooks are split by `##` section, so a citation points to a place a human can open.
- **Runs locally.** Ollama for embeddings (`nomic-embed-text`) and chat (`qwen2.5:3b` by default, any Ollama model via `CHAT_MODEL`). PostgreSQL + pgvector for search. No paid API, no data leaves the server.

## Architecture

```mermaid
flowchart LR
  K[Runbooks<br/>Markdown] --> M1[mask secrets] --> C[split by section] --> E[embed<br/>nomic-embed-text] --> V[(PostgreSQL<br/>pgvector)]
  Q[Question] --> M2[mask] --> QE[embed] --> V
  V -->|top sections + score| P[prompt: answer only<br/>from sources, cite each step]
  P --> L[Local LLM<br/>Ollama] --> M3[mask answer] --> A[Answer + cited sources]
```

## Run it

Requirements: Docker with Compose v2. About 4 GB of RAM free; a GPU is optional.

```bash
git clone https://github.com/JairoJr-github/ops-assistant-rag && cd ops-assistant-rag
docker compose up -d        # first run downloads the models (~2.2 GB)
open http://localhost:8088
```

API:

```bash
curl -s localhost:8088/ask -H 'Content-Type: application/json' \
  -d '{"question": "orders-db primary is down, how do I fail over?"}'
```

```json
{
  "answer": "1. Announce in #incidents ... [2]\n2. Check replica lag: `patronictl -c /etc/patroni.yml list` [2]\n...",
  "sources": [{"n": 2, "doc": "database-failover.md", "section": "Failover steps", "score": 0.748, "cited": true}],
  "masked": [],
  "grounded": true
}
```

**Use your own runbooks:** put Markdown files in `knowledge/` and call `POST /ingest`. The sample runbooks of a fictional shop are there to show the format (one `#` title, one `##` per procedure).

**Bigger model with a GPU:** uncomment the `deploy` block of the `ollama` service and set `CHAT_MODEL=qwen3:8b` in `.env`.

## Screenshots

Failover question, every step cited:

![answer](docs/img/answer.png)

Asking for a password: the secret was masked when the runbook was ingested, so the model never saw it:

![secret](docs/img/secret.png)

## Tests

```bash
pip install -r requirements.txt pytest
EMBED_BACKEND=hash pytest -q
```

CI runs the unit tests (masking, chunking, grounded answers with a fake model), an integration test against a real pgvector database, and builds the image.

All companies, hosts and credentials in `knowledge/` are fictional.

## License

MIT
