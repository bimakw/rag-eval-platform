"""
Retriever — wraps embedder retrieval for the API layer.
"""
from typing import List, Tuple
from embedder import retrieve

def retrieve_chunks(query: str, k: int = 5) -> List[Tuple[str, str, float]]:
    """
    Returns top-k (doc_type, chunk_text, score).
    """
    return retrieve(query, k=k)
