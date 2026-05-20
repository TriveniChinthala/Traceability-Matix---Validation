class ContextBuilder:
    def build_context(self, retrieved_results):
        if not retrieved_results or not retrieved_results.get("documents"):
            return ""

        documents = retrieved_results["documents"][0] or []
        meaningful_documents = [doc.strip() for doc in documents if doc and doc.strip()]
        if not meaningful_documents:
            return ""

        return "\n\n".join(meaningful_documents)
