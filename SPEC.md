# RAG Eval Platform — Specification

## 1. Overview
**Purpose**: Evaluate RAG pipeline quality on Kubernetes + Terraform documentation.
**Stack**: Python 3.11+, FastAPI, SQLite (rag_eval.db), sentence-transformers embeddings, Groq LLM API.
**Output**: Push to github.com/bimakw/rag-eval-platform.

---

## 2. Architecture

```
docs/              # Source markdown files (K8s, Terraform)
rag_eval.db        # SQLite results store
server.py          # FastAPI app
schemas.py         # Pydantic models
db.py              # SQLite client + schema init
embedder.py        # Sentence-transformers embedding + FAISS-like in-memory ANN
retriever.py       # Top-k retrieval
evaluator.py       # Metrics: precision@k, recall, hallucination rate, faithfulness
grafana_dashboard.json
tests/test_eval.py # 3-query integration test
```

---

## 3. SQLite Schema (compatible with llm-eval-framework)

```sql
CREATE TABLE runs (
    id          TEXT PRIMARY KEY,
    model       TEXT NOT NULL,
    eval_prompt TEXT NOT NULL,
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE results (
    id            TEXT PRIMARY KEY,
    run_id        TEXT NOT NULL,
    query         TEXT NOT NULL,
    retrieved_chunks TEXT NOT NULL,  -- JSON list
    reference_doc TEXT NOT NULL,
    precision_at_k REAL NOT NULL,
    recall        REAL NOT NULL,
    hallucination_rate REAL NOT NULL,
    faithfulness  REAL NOT NULL,
    llm_response  TEXT NOT NULL,
    created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (run_id) REFERENCES runs(id)
);
CREATE INDEX idx_results_run_id ON results(run_id);
```

---

## 4. API Endpoints

| Method | Path       | Description |
|--------|------------|-------------|
| POST   | /ingest    | Ingest markdown docs → chunk → embed → store |
| GET    | /query     | Query RAG pipeline → returns answer + retrieved chunks |
| GET    | /eval      | Run eval query set → compute metrics → store results |
| GET    | /metrics   | Return aggregated metrics from DB |

### POST /ingest
- Body: `{ "docs": [{"id": "k8s-deployment", "content": "...", "doc_type": "k8s"}] }`
- Chunks text (sliding window, 512 tokens, 50-token overlap)
- Embeds with `sentence-transformers/all-MiniLM-L6-v2`
- Stores in SQLite `documents` table

### GET /query
- Query: `?q=...&k=5`
- Embeds query, ANN retrieval, returns answer + chunks

### GET /eval
- Body (optional): `{ "queries": [{"q": "...", "reference_doc": "..."}] }`
- Runs all queries against stored docs, computes metrics
- Stores in `runs` + `results`, returns summary

### GET /metrics
- Query: `?run_id=...` (optional)
- Returns aggregated precision@k, recall, hallucination_rate, faithfulness

---

## 5. Evaluation Metrics

| Metric             | Definition |
|--------------------|------------|
| Precision@K        | Relevant chunks in top-K / K |
| Recall             | Relevant chunks retrieved / total relevant |
| Hallucination Rate | LLM claims not in retrieved chunks / total LLM claims (Groq) |
| Faithfulness       | LLM claims verified against retrieved chunks / total claims |

**Hallucination / Faithfulness** use Groq LLM judge: structured JSON output.

---

## 6. Test Suite (3 docs + 3 queries)

### Docs
1. `k8s-deployment.md` — Kubernetes Deployment spec
2. `k8s-service.md` — Kubernetes Service + Ingress
3. `terraform-gke.md` — Terraform GKE module

### Queries
1. "How do I create a Kubernetes Deployment with 3 replicas?"
2. "What is the difference between ClusterIP and LoadBalancer services?"
3. "How do I provision a GKE cluster with Terraform?"

---

## 7. Grafana Dashboard
- Panels: Precision@K, Recall, Hallucination Rate, Faithfulness over runs
- Data source: PostgreSQL/Grafana JSON API (rendered from /metrics endpoint)
