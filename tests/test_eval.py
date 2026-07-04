"""
Integration tests for rag-eval-platform.
Run with: pytest tests/test_eval.py -v
Requires GROQ_API_KEY env var and sentence-transformers installed.
"""
import os, sys, json, time
from pathlib import Path

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Load env
GROQ_KEY = os.environ.get("GROQ_API_KEY") or (
    Path.home() / "Code" / "job-hunt-2026" / ".env"
).read_text().split("GROQ_API_KEY=")[1].split("\n")[0]
os.environ["GROQ_API_KEY"] = GROQ_KEY

import db, embedder, retriever, evaluator
from embedder import chunk_text, store_document


DOCS = [
    {
        "id": "k8s-deployment",
        "content": Path(__file__).parent.parent / "docs" / "k8s-deployment.md",
        "doc_type": "k8s",
    },
    {
        "id": "k8s-service",
        "content": Path(__file__).parent.parent / "docs" / "k8s-service.md",
        "doc_type": "k8s",
    },
    {
        "id": "terraform-gke",
        "content": Path(__file__).parent.parent / "docs" / "terraform-gke.md",
        "doc_type": "terraform",
    },
]

QUERIES = [
    {"q": "How do I create a Kubernetes Deployment with 3 replicas?", "reference_doc": "k8s-deployment"},
    {"q": "What is the difference between ClusterIP and LoadBalancer services?", "reference_doc": "k8s-service"},
    {"q": "How do I provision a GKE cluster with Terraform?", "reference_doc": "terraform-gke"},
]

def setup_docs():
    """Ingest all docs into the DB."""
    total = 0
    for doc in DOCS:
        content = Path(doc["content"]).read_text()
        chunks = chunk_text(content)
        embeddings = embedder.embed_chunks(chunks)
        store_document(doc["id"], doc["doc_type"], chunks, embeddings)
        total += len(chunks)
        print(f"  Ingested {doc['id']}: {len(chunks)} chunks")
    print(f"Total chunks: {total}")


def test_chunking():
    """Test text chunking."""
    text = "Kubernetes is a container orchestration platform. " * 100
    chunks = chunk_text(text)
    assert len(chunks) > 1, "Should produce more than 1 chunk"
    print(f"  [PASS] chunking: {len(chunks)} chunks from test text")


def test_db_init():
    """Test DB initialization."""
    db.init_db()
    conn = db.get_conn()
    tables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()
    table_names = {r["name"] for r in tables}
    conn.close()
    assert "documents" in table_names
    assert "runs" in table_names
    assert "results" in table_names
    print("  [PASS] DB init: all 3 tables present")


def test_ingest_docs():
    """Test document ingestion."""
    setup_docs()
    conn = db.get_conn()
    count = conn.execute("SELECT COUNT(*) as c FROM documents").fetchone()["c"]
    conn.close()
    assert count > 0, "Documents should be stored"
    print(f"  [PASS] ingest: {count} chunks stored")


def test_retrieval():
    """Test retrieval for each query."""
    for q in QUERIES:
        results = retriever.retrieve_chunks(q["q"], k=3)
        assert len(results) > 0, f"Should retrieve chunks for: {q['q']}"
        print(f"  [PASS] retrieval for: '{q['q'][:50]}...' → {len(results)} chunks")


def test_evaluate_all_queries():
    """Run full evaluation on all 3 queries."""
    # Create a run
    run_id = db.create_run(model="llama-3.3-70b-versatile", eval_prompt=json.dumps(QUERIES))
    print(f"  Created run: {run_id}")

    results = []
    for q in QUERIES:
        retrieved = retriever.retrieve_chunks(q["q"], k=5)
        _, chunk_texts, _ = zip(*retrieved)
        chunk_list = list(chunk_texts)

        metrics = evaluator.evaluate_query(q["q"], q["reference_doc"], chunk_list, k=5)

        result_id = db.insert_result(
            run_id=run_id,
            query=q["q"],
            retrieved_chunks=metrics["retrieved_chunks"],
            reference_doc=q["reference_doc"],
            precision_at_k=metrics["precision_at_k"],
            recall=metrics["recall"],
            hallucination_rate=metrics["hallucination_rate"],
            faithfulness=metrics["faithfulness"],
            llm_response=metrics["llm_response"],
        )
        results.append(metrics)
        print(f"  Query: {q['q'][:50]}...")
        print(f"    precision={metrics['precision_at_k']:.3f} recall={metrics['recall']:.3f} "
              f"hallucination={metrics['hallucination_rate']:.3f} faithfulness={metrics['faithfulness']:.3f}")

    # Check DB stored all results
    conn = db.get_conn()
    count = conn.execute("SELECT COUNT(*) as c FROM results WHERE run_id = ?", (run_id,)).fetchone()["c"]
    conn.close()
    assert count == len(QUERIES), f"Expected {len(QUERIES)} results, got {count}"
    print(f"  [PASS] All {len(QUERIES)} results stored in DB")

    # Check metrics aggregation
    agg = db.get_metrics(run_id=run_id)
    assert agg["count"] == len(QUERIES)
    print(f"  [PASS] Metrics aggregation: {agg['count']} results")


def test_metrics_endpoint_data():
    """Verify metrics endpoint data shape."""
    agg = db.get_metrics()
    assert "count" in agg
    assert "precision_at_k" in agg
    assert "recall" in agg
    assert "hallucination_rate" in agg
    assert "faithfulness" in agg
    print(f"  [PASS] Metrics shape: {list(agg.keys())}")


def run_all():
    print("\n=== RAG Eval Platform Integration Tests ===\n")

    print("[1] DB initialization")
    test_db_init()

    print("\n[2] Chunking")
    test_chunking()

    print("\n[3] Document ingestion")
    test_ingest_docs()

    print("\n[4] Retrieval")
    test_retrieval()

    print("\n[5] Full evaluation (Groq API calls)")
    test_evaluate_all_queries()

    print("\n[6] Metrics aggregation")
    test_metrics_endpoint_data()

    print("\n=== ALL TESTS PASSED ===\n")


if __name__ == "__main__":
    run_all()
