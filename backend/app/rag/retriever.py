"""
Retriever with Session-Aware Filtering

WHY: Enables contextual retrieval of document chunks filtered by upload session.
This prevents RAG from pulling context from previous upload cycles.

WHAT: Modified to accept session_id and pass it to vector_store queries.

HOW: Uses ChromaDB's where clause filtering to return only chunks belonging 
to the current session, maintaining session isolation for RAG operations.
"""

from app.rag.embeddings import EmbeddingEngine
from app.rag.vector_store import VectorStore


class Retriever:
    def __init__(self, session_id=None):
        """
        Initialize Retriever with optional session context.
        
        Args:
            session_id (str, optional): Session ID for isolating retrievals
        """
        self.vector_store = VectorStore(session_id=session_id)
        self.embedding_engine = EmbeddingEngine()
        self.session_id = session_id

    def retrieve(self, query, top_k=2, target_doc_type=None):
        """
        Retrieve relevant chunks for a query.
        
        SESSION ISOLATION: If session_id was provided in __init__, 
        only returns chunks from that session.
        LIFECYCLE CONTROL: target_doc_type constrains retrieval to the
        downstream lifecycle stage being mapped.
        
        Args:
            query (str): The search query
            top_k (int): Number of results to return
            target_doc_type (str, optional): Lifecycle document type to retrieve from
            
        Returns:
            dict: ChromaDB query results containing matching documents and metadata
        """
        query_embedding = self.embedding_engine.generate_embedding(query)

        # SESSION ISOLATION: Pass session_id to filter results
        results = self.vector_store.query(
            query_embedding=query_embedding,
            top_k=top_k,
            session_id=self.session_id,
            target_doc_type=target_doc_type,
        )
        
        return results
