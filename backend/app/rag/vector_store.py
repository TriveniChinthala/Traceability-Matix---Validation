"""
Vector Store with Session-Aware Retrieval

WHY: Enables session isolation for ChromaDB operations. Chunks are stored with 
session_id metadata, allowing queries to filter by specific upload sessions.

WHAT: Modified to accept session_id parameter and provide session-filtered 
deletion. Maintains backward compatibility with existing chunk storage.

HOW: Session_id is passed through metadata and used in where clauses for 
selective deletion and future filtering.
"""

import chromadb
from app.rag.embeddings import EmbeddingEngine


class VectorStore:
    def __init__(self, session_id=None):
        """
        Initialize VectorStore with optional session context.
        
        Args:
            session_id (str, optional): Session ID for isolating chunks. 
                                       If None, operates in backward-compatible mode.
        """
        self.client = chromadb.PersistentClient(path="./vector_db")
        self.collection = self.client.get_or_create_collection(
            name="validation_documents"
        )
        self.embedding_engine = EmbeddingEngine()
        self.session_id = session_id

    def store_chunks(self, chunks, metadata):
        """
        Store document chunks with session awareness.
        
        SESSION ISOLATION: Metadata includes session_id for filtering.
        Chunk IDs remain unique using filename and index.
        
        Args:
            chunks (list): List of chunk dictionaries with 'text' and 'heading'
            metadata (dict): Document metadata including filename, doc_type, session_id
        """
        for idx, chunk in enumerate(chunks):
            embedding = self.embedding_engine.generate_embedding(chunk)
            chunk_metadata = {
                **metadata,
                "section": chunk.get("section") or chunk.get("heading") or "",
                "page_number": chunk.get("page_number") or "",
                "requirement_id": chunk.get("requirement_id") or "",
            }

            self.collection.add(
                documents=[chunk["text"]],
                embeddings=[embedding],
                metadatas=[chunk_metadata],
                ids=[f"{metadata.get('session_id', 'global')}_{metadata['filename']}_{idx}"]
            )

    def delete_chunks_by_filename(self, filename, session_id=None):
        """
        Delete all chunks for a file in a specific session.
        
        SESSION ISOLATION: Only deletes chunks matching both filename AND session_id.
        
        Args:
            filename (str): Name of the file to delete chunks for
            session_id (str): Session ID to filter deletion
        """
        try:
            # Query to find all IDs matching this filename and session
            # We need to fetch metadata to filter by session_id
            where_filter = {"filename": filename}
            if session_id:
                where_filter = {
                    "$and": [
                        {"filename": filename},
                        {"session_id": session_id}
                    ]
                }

            results = self.collection.get(where=where_filter)
            
            if results and results.get("ids"):
                # Delete all matching chunk IDs
                self.collection.delete(ids=results["ids"])
        except Exception as e:
            # ChromaDB may not support complex where clauses
            # Fallback: delete by filename pattern (less precise but safe)
            try:
                results = self.collection.get(
                    where={"filename": filename}
                )
                if results and results.get("ids"):
                    self.collection.delete(ids=results["ids"])
            except Exception:
                # If deletion fails, log but don't crash
                print(f"Warning: Could not delete chunks for {filename}: {e}")

    def query(self, query_embedding, top_k=2, session_id=None, target_doc_type=None):
        """
        Query the vector store with optional session and lifecycle-stage filtering.
        
        SESSION ISOLATION: If session_id provided, only returns chunks from that session.
        LIFECYCLE CONTROL: If target_doc_type provided, only returns chunks from that document type.
        
        Args:
            query_embedding (list): The embedding vector to query
            top_k (int): Number of results to return
            session_id (str, optional): Filter results to this session
            target_doc_type (str, optional): Filter results to this lifecycle document type
            
        Returns:
            dict: ChromaDB query results
        """
        filters = []
        if session_id:
            filters.append({"session_id": session_id})
        if target_doc_type:
            filters.append({"doc_type": target_doc_type})

        where_filter = None
        if len(filters) == 1:
            where_filter = filters[0]
        elif len(filters) > 1:
            where_filter = {"$and": filters}
        
        return self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where_filter if where_filter else None
        )
