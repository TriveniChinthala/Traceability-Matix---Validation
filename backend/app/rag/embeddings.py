import hashlib
import math
import os
import re


class EmbeddingEngine:
    def __init__(self):
        self.model = None

        if os.getenv("USE_SENTENCE_TRANSFORMERS", "true").lower() in {
            "1",
            "true",
            "yes",
        }:
            try:
                from sentence_transformers import SentenceTransformer

                # BGE MODEL
                self.model = SentenceTransformer(
                    "BAAI/bge-small-en-v1.5"
                )

                print("✅ BGE embedding model loaded successfully")

            except Exception as e:
                print(f"❌ Failed to load BGE model: {e}")
                self.model = None

    def generate_embedding(self, chunk):
        # Handle both dict and string
        if isinstance(chunk, dict):
            text = chunk.get("text", "")
        else:
            text = str(chunk)

        if self.model:
            # BGE works better with prefixes
            text = f"Represent this requirement for retrieval: {text}"

            embedding = self.model.encode(
                text,
                normalize_embeddings=True,
            )

            return embedding.tolist()

        return _hash_embedding(text)


# Fallback embedding system
# Used only if transformer model fails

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