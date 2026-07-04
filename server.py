"""
FastAPI server for rag-eval-platform.
Endpoints: POST /ingest, GET /query, GET /eval, GET /metrics
"""
import os, json
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import httpx

import db, schemas, embedder, retriever, evaluator
from evaluator import GROQ_API_KEY

# Load env
GROQ_KEY = os.environ.get("GROQ_API_KEY") or (Path.home() / "Code" / "job-hunt-2026" / ".env").read_text().split("GROQ_API_KEY=")[1].split("\n")[0]
os.environ["GROQ_API_KEY"] = GROQ_KEY

app = FastAPI(title="RAG Eval Platform", version="1.0.0")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"]
)

# Ensure DB is initialized
db.init_db()

# ---- Default eval queries (3) ----
DEFAULT_EVAL_QUERIES = [
    {"q": "How do I create a Kubernetes Deployment with 3 replicas?", "reference_doc": "k8s-deployment"},
    {"q": "What is the difference between ClusterIP and LoadBalancer services?", "reference_doc": "k8s-service"},
    {"q": "How do I provision a GKE cluster with Terraform?", "reference_doc": "terraform-gke"},
]

# ---- POST /ingest ----
@app.post("/ingest", response_model=schemas.IngestResponse)
async def ingest(req: schemas.IngestRequest):
    total_chunks = 0
    for doc in req.docs:
        chunks = embedder.chunk_text(doc.content)
        embeddings = embedder.embed_chunks(chunks)
        embedder.store_document(doc.id, doc.doc_type, chunks, embeddings)
        total_chunks += len(chunks)
    return schemas.IngestResponse(ingested=len(req.docs), chunks=total_chunks)

# ---- GET /query ----
@app.get("/query", response_model=schemas.QueryResponse)
async def query(q: str, k: int = 5):
    if not q.strip():
        raise HTTPException(400, "q parameter is required")
    results = retriever.retrieve_chunks(q, k=k)
    if not results:
        return schemas.QueryResponse(answer="No chunks found. Have you ingested documents?", chunks=[])

    doc_types, chunk_texts, scores = zip(*results)
    chunks_out = [
        schemas.RetrievedChunk(doc_id=dt, chunk_text=ct, score=s)
        for dt, ct, s in zip(doc_types, chunk_texts, scores)
    ]

    # Build answer
    answer = evaluator.answer_query(q, chunk_texts)

    return schemas.QueryResponse(answer=answer, chunks=chunks_out)

# ---- GET /eval ----
@app.get("/eval", response_model=schemas.EvalResponse)
async def eval_queries(run_id: str = None):
    """
    Run eval on the stored queries.
    If run_id is provided, re-evaluate that run.
    Otherwise create a new run.
    """
    eval_prompt = json.dumps(DEFAULT_EVAL_QUERIES)
    if not run_id:
        run_id = db.create_run(model="llama-3.3-70b-versatile", eval_prompt=eval_prompt)

    eval_results = []
    for eq in DEFAULT_EVAL_QUERIES:
        query = eq["q"]
        ref_doc = eq["reference_doc"]

        # Retrieve chunks
        retrieved = retriever.retrieve_chunks(query, k=5)
        if not retrieved:
            continue
        _, chunk_texts, _ = zip(*retrieved)

        # Evaluate
        metrics = evaluator.evaluate_query(query, ref_doc, list(chunk_texts), k=5)

        # Store result
        result_id = db.insert_result(
            run_id=run_id,
            query=query,
            retrieved_chunks=metrics["retrieved_chunks"],
            reference_doc=ref_doc,
            precision_at_k=metrics["precision_at_k"],
            recall=metrics["recall"],
            hallucination_rate=metrics["hallucination_rate"],
            faithfulness=metrics["faithfulness"],
            llm_response=metrics["llm_response"],
        )

        eval_results.append(schemas.EvalResult(
            query=query,
            reference_doc=ref_doc,
            precision_at_k=metrics["precision_at_k"],
            recall=metrics["recall"],
            hallucination_rate=metrics["hallucination_rate"],
            faithfulness=metrics["faithfulness"],
            result_id=result_id,
        ))

    return schemas.EvalResponse(
        run_id=run_id,
        model="llama-3.3-70b-versatile",
        results=eval_results,
    )

# ---- GET /metrics ----
@app.get("/metrics", response_model=schemas.MetricsResponse)
async def get_metrics(run_id: str = None):
    metrics = db.get_metrics(run_id=run_id)
    return schemas.MetricsResponse(run_id=run_id, metrics=metrics)

# ---- Health check ----
@app.get("/health")
async def health():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
