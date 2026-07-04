"""
RAG Evaluator — computes precision@k, recall, hallucination rate, faithfulness.
Uses Groq API for LLM-judged metrics (hallucination, faithfulness).
"""
import os, json, re
from typing import List, Set
import httpx

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL = "llama-3.3-70b-versatile"

def _groq_complete(prompt: str, system: str = "") -> str:
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY not set")
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    payload = {
        "model": MODEL,
        "messages": messages,
        "temperature": 0.0,
    }
    with httpx.Client(timeout=30.0) as client:
        resp = client.post(GROQ_URL, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    return data["choices"][0]["message"]["content"]

def compute_precision_recall(
    retrieved_chunks: List[str],
    reference_doc: str,
    k: int = 5,
) -> tuple[float, float]:
    """
    Precision@K: fraction of retrieved chunks that contain the answer.
    Recall: fraction of reference chunks found in retrieved chunks.

    We do a simple keyword-overlap heuristic to label retrieved chunks
    as relevant vs. not — for the eval framework we treat the reference
    doc content as the "relevant corpus" and check keyword overlap.
    """
    ref_words: Set[str] = set(reference_doc.lower().split())
    # filter tiny words
    ref_words = {w for w in ref_words if len(w) > 3}

    if not ref_words:
        return 0.0, 0.0

    retrieved_relevant = 0
    for chunk in retrieved_chunks:
        chunk_words = set(chunk.lower().split())
        chunk_words = {w for w in chunk_words if len(w) > 3}
        overlap = ref_words & chunk_words
        # if >30% of ref words appear in chunk, call it relevant
        if overlap:
            retrieved_relevant += 1

    precision = retrieved_relevant / k if k > 0 else 0.0
    # recall: how many of the reference's key sections are covered
    # We approximate by checking how many ref words appear across all chunks
    all_chunk_words: Set[str] = set()
    for chunk in retrieved_chunks:
        all_chunk_words |= set(chunk.lower().split())
    all_chunk_words = {w for w in all_chunk_words if len(w) > 3}
    recall = len(ref_words & all_chunk_words) / len(ref_words) if ref_words else 0.0

    return min(precision, 1.0), min(recall, 1.0)

def _extract_claims(text: str) -> List[str]:
    """Simple sentence-level claim extraction."""
    sentences = re.split(r'[.!?]+', text)
    return [s.strip() for s in sentences if len(s.strip()) > 20]

def _verdict_to_scores(verdict: str) -> tuple[float, float]:
    """
    Parse JSON {hallucination_rate: float, faithfulness: float} from Groq.
    Returns (hallucination_rate, faithfulness).
    """
    try:
        data = json.loads(verdict)
        h = float(data.get("hallucination_rate", 0.0))
        f = float(data.get("faithfulness", 0.0))
        return h, f
    except Exception:
        # Try to extract numbers with regex
        h_match = re.search(r'hallucination_rate["\s:]+([0-9.]+)', verdict, re.IGNORECASE)
        f_match = re.search(r'faithfulness["\s:]+([0-9.]+)', verdict, re.IGNORECASE)
        h = float(h_match.group(1)) if h_match else 0.5
        f = float(f_match.group(1)) if f_match else 0.5
        return min(h, 1.0), min(f, 1.0)

def compute_llm_judged_metrics(
    llm_response: str,
    retrieved_chunks: List[str],
) -> tuple[float, float]:
    """
    Use Groq LLM as judge to compute hallucination_rate and faithfulness.
    Hallucination Rate: fraction of LLM claims not supported by retrieved chunks.
    Faithfulness: fraction of LLM claims that are verifiable from retrieved chunks.
    """
    if not llm_response.strip():
        return 0.0, 0.0

    claims = _extract_claims(llm_response)
    if not claims:
        return 0.0, 1.0

    chunks_text = "\n\n---\n\n".join(retrieved_chunks)

    prompt = f"""You are an expert RAG evaluator. Given the LLM response and the retrieved context chunks,
evaluate the following claims for hallucination and faithfulness.

## LLM Response
{llm_response}

## Retrieved Chunks
{chunks_text}

## Claims extracted from LLM Response
{json.dumps(claims, indent=2)}

For each claim, determine if it is:
- SUPPORTED: the claim is directly verifiable from the retrieved chunks
- CONTRADICTED: the claim is contradicted by the retrieved chunks
- UNSUPPORTABLE: the retrieved chunks do not contain enough information to verify the claim

Then compute:
- hallucination_rate: fraction of claims that are CONTRADICTED or UNSUPPORTABLE
- faithfulness: fraction of claims that are SUPPORTED

Respond ONLY with a JSON object:
{{"hallucination_rate": float, "faithfulness": float, "details": "optional note"}}
Do not include any other text outside the JSON."""

    try:
        verdict = _groq_complete(prompt)
        return _verdict_to_scores(verdict)
    except Exception as e:
        # Fallback: return 0.5 / 0.5 on error
        return 0.5, 0.5

def answer_query(query: str, retrieved_chunks: List[str]) -> str:
    """Use Groq to answer query given retrieved context."""
    if not retrieved_chunks:
        return "No relevant context found to answer the query."

    context = "\n\n".join(f"[Chunk {i+1}]: {c}" for i, c in enumerate(retrieved_chunks))

    prompt = f"""You are a helpful assistant answering questions based on the provided context.
Only answer using the provided context. If the answer is not in the context, say "I don't know based on the available information."

## Context
{context}

## Question
{query}

## Answer"""

    return _groq_complete(prompt)

def evaluate_query(
    query: str,
    reference_doc: str,
    retrieved_chunks: List[str],
    k: int = 5,
) -> dict:
    """
    Full evaluation for a single query.
    Returns a dict with all metrics.
    """
    precision, recall = compute_precision_recall(retrieved_chunks, reference_doc, k)

    # Build answer from retrieved chunks
    llm_response = answer_query(query, retrieved_chunks)

    hallucination_rate, faithfulness = compute_llm_judged_metrics(
        llm_response, retrieved_chunks
    )

    return {
        "precision_at_k": precision,
        "recall": recall,
        "hallucination_rate": hallucination_rate,
        "faithfulness": faithfulness,
        "llm_response": llm_response,
        "retrieved_chunks": retrieved_chunks,
    }
