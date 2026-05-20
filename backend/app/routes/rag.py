from fastapi import APIRouter
from app.rag.rag_pipeline import RAGPipeline

router = APIRouter()

rag_pipeline = None

@router.post('/rag/query')
def query_rag(data: dict):
    global rag_pipeline
    if rag_pipeline is None:
        rag_pipeline = RAGPipeline()

    query = data['query']

    return rag_pipeline.run(query)
