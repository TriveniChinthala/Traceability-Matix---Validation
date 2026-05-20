from app.rag.retriever import Retriever
from app.rag.context_builder import ContextBuilder

class RAGPipeline:
    def __init__(self):
        self.retriever = Retriever()
        self.context_builder = ContextBuilder()

    def run(self, query):
        retrieved_results = self.retriever.retrieve(query)

        context = self.context_builder.build_context(
            retrieved_results
        )

        return {
            "query": query,
            "retrieved_context": context
        }