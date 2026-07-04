"""
File-based embedding + ANN retrieval using sentence-transformers.
No external vector DB (no Qdrant, no FAISS) — pure numpy.
"""
import numpy as np
import uuid
from pathlib import Path
from sentence_transformers import SentenceTransformer
from typing import List, Tuple
import struct

# Use a small, fast model
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
_model = None
_CHUNKS: List[str] = []        # index -> chunk text
_DOC_IDS: List[str] = []        # index -> doc id
_EMBEDDINGS: np.ndarray = None # (N, 384)

def _get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model

def chunk_text(text: str, chunk_size: int = 512, overlap: int = 50) -> List[str]:
    """Sliding window token-aware chunking (split on words, approximate tokens)."""
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        end = start + chunk_size
        chunk = " ".join(words[start:end])
        if chunk.strip():
            chunks.append(chunk)
        start += chunk_size - overlap
    return chunks

def embed_chunks(chunks: List[str]) -> np.ndarray:
    model = _get_model()
    return model.encode(chunks, convert_to_numpy=True, show_progress_bar=False)

def store_document(doc_id: str, doc_type: str, chunks: List[str], embeddings: np.ndarray):
    import db
    for i, (chunk, emb) in enumerate(zip(chunks, embeddings)):
        chunk_id = str(uuid.uuid4())
        emb_bytes = emb.tobytes()
        conn = db.get_conn()
        conn.execute(
            """INSERT OR REPLACE INTO documents (id, doc_type, chunk_index, chunk_text, embedding)
               VALUES (?, ?, ?, ?, ?)""",
            (chunk_id, doc_type, i, chunk, emb_bytes)
        )
        conn.commit()
        conn.close()

def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Row vectors a, b — returns scalar cosine sim."""
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))

def retrieve(query: str, k: int = 5) -> List[Tuple[str, str, float]]:
    """
    Retrieve top-k chunks for query.
    Returns: List[(doc_type, chunk_text, score)]
    """
    model = _get_model()
    query_emb = model.encode([query], convert_to_numpy=True)[0]

    import db
    conn = db.get_conn()
    rows = conn.execute(
        "SELECT id, doc_type, chunk_index, chunk_text, embedding FROM documents ORDER BY id"
    ).fetchall()
    conn.close()

    if not rows:
        return []

    scored = []
    for row in rows:
        emb = np.frombuffer(row["embedding"], dtype=np.float32)
        score = cosine_similarity(query_emb, emb)
        scored.append((row["doc_type"], row["chunk_text"], score))

    # Sort by score descending, take top-k
    scored.sort(key=lambda x: x[2], reverse=True)
    return scored[:k]

def load_all_chunks() -> List[Tuple[str, str]]:
    """Load all (doc_type, chunk_text) from DB."""
    import db
    conn = db.get_conn()
    rows = conn.execute(
        "SELECT doc_type, chunk_text FROM documents ORDER BY id"
    ).fetchall()
    conn.close()
    return [(r["doc_type"], r["chunk_text"]) for r in rows]
