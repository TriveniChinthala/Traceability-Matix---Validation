import hashlib
import math
import os
import re

_MODEL_CACHE = None


class EmbeddingEngine:
    def __init__(self):
        global _MODEL_CACHE
        self.model = None

        if os.getenv("USE_SENTENCE_TRANSFORMERS", "true").lower() in {
            "1",
            "true",
            "yes",
        }:
            if _MODEL_CACHE is not None:
                self.model = _MODEL_CACHE
                return

            try:
                from sentence_transformers import SentenceTransformer

                _MODEL_CACHE = SentenceTransformer("BAAI/bge-small-en-v1.5")
                self.model = _MODEL_CACHE
                print("BGE embedding model loaded successfully")
            except Exception as error:
                print(f"Failed to load BGE model: {error}")

    def generate_embedding(self, chunk):
        if isinstance(chunk, dict):
            text = chunk.get("text", "")
        else:
            text = str(chunk)

        if self.model:
            text = f"Represent this requirement for retrieval: {text}"
            embedding = self.model.encode(text, normalize_embeddings=True)
            return embedding.tolist()

        return _hash_embedding(text)


def _hash_embedding(text, size=384):
    vector = [0.0] * size

    for token in re.findall(r"[a-z0-9]+", text.lower()):
        digest = hashlib.md5(token.encode("utf-8")).digest()

        index = int.from_bytes(digest[:4], "big") % size
        sign = 1.0 if digest[4] % 2 == 0 else -1.0

        vector[index] += sign

    norm = math.sqrt(sum(value * value for value in vector))

    if not norm:
        return vector

    return [value / norm for value in vector]
