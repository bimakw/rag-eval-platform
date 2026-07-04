# RAG Eval Platform

Evaluate RAG pipeline quality on Kubernetes + Terraform documentation.

## Stack

- **Embeddings**: `sentence-transformers/all-MiniLM-L6-v2` (384-dim, no external vector DB)
- **LLM Judge**: Groq `llama-3.3-70b-versatile`
- **Storage**: SQLite (`rag_eval.db`) — schema compatible with llm-eval-framework
- **Server**: FastAPI + Uvicorn

## API Endpoints

| Method | Path     | Description |
|--------|----------|-------------|
| POST   | `/ingest` | Ingest markdown docs → chunk → embed → store |
| GET    | `/query` | Query RAG pipeline → returns answer + chunks |
| GET    | `/eval`  | Run 3 default eval queries → compute metrics → store |
| GET    | `/metrics` | Return aggregated precision@k, recall, hallucination rate, faithfulness |

## Metrics

| Metric | Description |
|--------|-------------|
| **Precision@K** | Fraction of top-K retrieved chunks relevant to the query |
| **Recall** | Fraction of reference content found in retrieved chunks |
| **Hallucination Rate** | LLM claims not verifiable from retrieved chunks (Groq judge) |
| **Faithfulness** | LLM claims verified against retrieved chunks (Groq judge) |

## Setup

```bash
pip install -r requirements.txt

# Set Groq API key
export GROQ_API_KEY=$(grep GROQ_API_KEY ~/Code/job-hunt-2026/.env | cut -d= -f2)

# Run server
python server.py
```

## Run Tests

```bash
python tests/test_eval.py
```

## Grafana

Import `grafana_dashboard.json` into Grafana. Panels: Precision@K, Recall, Hallucination Rate, Faithfulness, and time-series trends.

## Default Eval Queries

1. "How do I create a Kubernetes Deployment with 3 replicas?"
2. "What is the difference between ClusterIP and LoadBalancer services?"
3. "How do I provision a GKE cluster with Terraform?"
