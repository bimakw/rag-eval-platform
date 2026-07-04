"""
SQLite schema + client for rag-eval-platform.
Compatible with llm-eval-framework runs/results pattern.
"""
import sqlite3, uuid, datetime, json, typing as t
from pathlib import Path

DB_PATH = Path(__file__).parent / "rag_eval.db"

def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS runs (
            id          TEXT PRIMARY KEY,
            model       TEXT NOT NULL,
            eval_prompt TEXT NOT NULL,
            created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS results (
            id                  TEXT PRIMARY KEY,
            run_id              TEXT NOT NULL,
            query               TEXT NOT NULL,
            retrieved_chunks    TEXT NOT NULL,   -- JSON list of chunk texts
            reference_doc       TEXT NOT NULL,
            precision_at_k      REAL NOT NULL,
            recall              REAL NOT NULL,
            hallucination_rate  REAL NOT NULL,
            faithfulness        REAL NOT NULL,
            llm_response        TEXT NOT NULL,
            created_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (run_id) REFERENCES runs(id)
        );

        CREATE TABLE IF NOT EXISTS documents (
            id          TEXT PRIMARY KEY,
            doc_type    TEXT NOT NULL,
            chunk_index INTEGER NOT NULL,
            chunk_text  TEXT NOT NULL,
            embedding   BLOB NOT NULL,
            created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX IF NOT EXISTS idx_results_run_id ON results(run_id);
        CREATE INDEX IF NOT EXISTS idx_documents_doc_id ON documents(id);
    """)
    conn.commit()
    conn.close()

# ---- Run helpers ----

def create_run(model: str, eval_prompt: str) -> str:
    run_id = str(uuid.uuid4())
    conn = get_conn()
    conn.execute(
        "INSERT INTO runs (id, model, eval_prompt) VALUES (?, ?, ?)",
        (run_id, model, eval_prompt)
    )
    conn.commit()
    conn.close()
    return run_id

def insert_result(
    run_id: str,
    query: str,
    retrieved_chunks: t.List[str],
    reference_doc: str,
    precision_at_k: float,
    recall: float,
    hallucination_rate: float,
    faithfulness: float,
    llm_response: str,
) -> str:
    result_id = str(uuid.uuid4())
    conn = get_conn()
    conn.execute(
        """INSERT INTO results
           (id, run_id, query, retrieved_chunks, reference_doc,
            precision_at_k, recall, hallucination_rate, faithfulness, llm_response)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (result_id, run_id, query, json.dumps(retrieved_chunks), reference_doc,
         precision_at_k, recall, hallucination_rate, faithfulness, llm_response)
    )
    conn.commit()
    conn.close()
    return result_id

def get_metrics(run_id: t.Optional[str] = None) -> t.Dict:
    conn = get_conn()
    if run_id:
        rows = conn.execute(
            """SELECT precision_at_k, recall, hallucination_rate, faithfulness
               FROM results WHERE run_id = ?""",
            (run_id,)
        ).fetchall()
    else:
        rows = conn.execute(
            """SELECT precision_at_k, recall, hallucination_rate, faithfulness
               FROM results"""
        ).fetchall()
    conn.close()

    if not rows:
        return {"count": 0}

    import numpy as np
    p = np.array([r["precision_at_k"] for r in rows])
    r = np.array([r["recall"] for r in rows])
    h = np.array([r["hallucination_rate"] for r in rows])
    f = np.array([r["faithfulness"] for r in rows])

    return {
        "count": len(rows),
        "precision_at_k": {"mean": float(np.mean(p)), "std": float(np.std(p))},
        "recall":         {"mean": float(np.mean(r)), "std": float(np.std(r))},
        "hallucination_rate": {"mean": float(np.mean(h)), "std": float(np.std(h))},
        "faithfulness":  {"mean": float(np.mean(f)), "std": float(np.std(f))},
    }

def get_all_runs() -> t.List[t.Dict]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM runs ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]
