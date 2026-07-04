"""
Pydantic schemas for rag-eval-platform API.
"""
from pydantic import BaseModel
from typing import List, Optional

class DocInput(BaseModel):
    id: str
    content: str
    doc_type: str  # "k8s" | "terraform"

class IngestRequest(BaseModel):
    docs: List[DocInput]

class IngestResponse(BaseModel):
    ingested: int
    chunks: int

class QueryRequest(BaseModel):
    q: str
    k: int = 5

class RetrievedChunk(BaseModel):
    doc_id: str
    chunk_text: str
    score: float

class QueryResponse(BaseModel):
    answer: str
    chunks: List[RetrievedChunk]

class EvalQuery(BaseModel):
    q: str
    reference_doc: str

class EvalRequest(BaseModel):
    queries: List[EvalQuery]

class EvalResult(BaseModel):
    query: str
    reference_doc: str
    precision_at_k: float
    recall: float
    hallucination_rate: float
    faithfulness: float
    result_id: str

class EvalResponse(BaseModel):
    run_id: str
    model: str
    results: List[EvalResult]

class MetricsResponse(BaseModel):
    run_id: Optional[str]
    metrics: dict
