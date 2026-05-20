"""
Semantic Mapper with Session-Aware RAG Enhancement

WHY: Ensures RAG context enhancement only uses chunks from the current session,
preventing cross-session requirement confusion in semantic similarity mapping.

WHAT: Modified map_requirement_stage to accept session_id and pass it to retriever.

HOW: Creates session-aware retriever instance that filters RAG context to current session.
"""

import os
import re

from app.rag.retriever import Retriever
from app.rag.context_builder import ContextBuilder

model = None
embedding_cache = {}
ALLOWED_LIFECYCLE_PAIRS = {
    ("URS", "FRS"),
    ("FRS", "DS"),
    ("DS", "IQ"),
    ("IQ", "OQ"),
    ("OQ", "PQ"),
}

def get_model():
    global model

    if model is None:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

        from sentence_transformers import SentenceTransformer

        try:
            model = SentenceTransformer("BAAI/bge-small-en-v1.5")
        except Exception:
            model = SentenceTransformer("all-MiniLM-L6-v2", local_files_only=True)

    return model


def map_requirement_stage(
    source_requirements,
    target_requirements,
    source_type,
    target_type,
    mapped_threshold,
    low_confidence_threshold,
    session_id=None  # SESSION ISOLATION: Accept session_id for RAG filtering
):
    if (source_type, target_type) not in ALLOWED_LIFECYCLE_PAIRS:
        return []

    if not source_requirements or not target_requirements:
        return []

    source_texts = [item["text"] for item in source_requirements]
    target_texts = [item["text"] for item in target_requirements]

    try:
        if os.getenv("USE_SENTENCE_TRANSFORMERS", "").lower() not in {"1", "true", "yes"}:
            raise RuntimeError("Using deterministic offline TF-IDF mapper")
        source_embeddings = encode_requirement_texts(
            source_requirements,
            session_id=session_id,
            target_doc_type=target_type,
        )
        target_embeddings = encode_requirement_texts(target_requirements)
        similarities = source_embeddings @ target_embeddings.T
    except Exception:
        similarities = tfidf_similarity(source_texts, target_texts)

    scored_pairs = []
    for source_index, source_requirement in enumerate(source_requirements):
        for target_index, target_requirement in enumerate(target_requirements):
            similarity = float(similarities[source_index][target_index])
            reference_match = _reference_match(source_requirement, target_requirement)
            if reference_match:
                similarity = max(similarity, 0.97)
            keyword_score = keyword_overlap(
                source_requirement["text"],
                target_requirement["text"],
            )

            final_score = (
                (similarity * 0.70)
                + (keyword_score * 0.30)
            )

            if reference_match:
                final_score = max(final_score, 0.97)

            if not _has_mapping_evidence(reference_match, similarity, keyword_score):
                continue

            if final_score < mapped_threshold:
                continue

            scored_pairs.append(
                {
                    "source_index": source_index,
                    "target_index": target_index,
                    "score": final_score,
                    "semantic_score": similarity,
                    "keyword_score": keyword_score,
                    "basis": reference_match or _mapping_basis(similarity, keyword_score),
                }
            )

    selected_pairs = _select_best_pairs(scored_pairs)
    mappings = []
    for pair in selected_pairs:
        source_requirement = source_requirements[pair["source_index"]]
        target_requirement = target_requirements[pair["target_index"]]
        mappings.append(
            mapping_row(
                source_requirement,
                target_requirement,
                source_type,
                target_type,
                pair["score"],
                mapped_threshold,
                low_confidence_threshold,
                pair["basis"],
            )
        )

    return sorted(
        mappings,
        key=lambda item: (item["source_id"], item["target_id"]),
    )


def mapping_row(
    source_requirement,
    target_requirement,
    source_type,
    target_type,
    similarity,
    mapped_threshold,
    low_confidence_threshold,
    mapping_basis,
):
    similarity = round(similarity, 4)
    return {
        "source_type": source_type,
        "source_id": source_requirement["req_id"],
        "source_text": source_requirement["text"],
        "source_filename": source_requirement.get("filename", ""),
        "source_section": source_requirement.get("section", ""),
        "target_type": target_type,
        "target_id": target_requirement["req_id"],
        "target_text": target_requirement["text"],
        "target_filename": target_requirement.get("filename", ""),
        "target_section": target_requirement.get("section", ""),
        "similarity": similarity,
        "confidence_score": similarity,
        "confidence": confidence_label(
            similarity,
            mapped_threshold,
            low_confidence_threshold,
        ),
        "status": "Mapped" if similarity >= mapped_threshold else "Gap",
        "mapping_basis": mapping_basis,
    }


def encode_requirement_texts(requirements, session_id=None, target_doc_type=None):
    """
    Encode requirement texts with RAG-enhanced context.
    
    SESSION ISOLATION: Creates session-aware retriever to ensure RAG context
    only pulls from current session's chunks.
    
    Args:
        requirements (list): Requirements to encode
        session_id (str, optional): Session ID for RAG filtering
        target_doc_type (str, optional): Lifecycle document type allowed for RAG context
        
    Returns:
        numpy.array: Normalized embeddings for requirements
    """
    retriever = None
    context_builder = None
    if session_id and target_doc_type:
        retriever = Retriever(session_id=session_id)
        context_builder = ContextBuilder()
    
    texts = []

    for item in requirements:
        enhanced_text = item["text"]
        if retriever and context_builder:
            retrieved = retriever.retrieve(
                item["text"],
                top_k=2,
                target_doc_type=target_doc_type,
            )
            context = context_builder.build_context(retrieved).strip()
        else:
            context = ""

        if context:
            enhanced_text = f"{item['text']}\n\n{context}"

        texts.append(enhanced_text)

    texts = tuple(texts)
    if texts not in embedding_cache:
        embedding_cache[texts] = get_model().encode(
            list(texts),
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )

    return embedding_cache[texts]


def tfidf_similarity(source_texts, target_texts):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    vectorizer = TfidfVectorizer(
        ngram_range=(1, 2),
        stop_words="english",
        sublinear_tf=True,
    )
    matrix = vectorizer.fit_transform(source_texts + target_texts)
    source_matrix = matrix[: len(source_texts)]
    target_matrix = matrix[len(source_texts) :]
    return cosine_similarity(source_matrix, target_matrix)


def confidence_label(score, mapped_threshold, low_confidence_threshold):
    if score >= low_confidence_threshold:
        return "High"
    if score >= mapped_threshold:
        return "Medium"
    return "Low"


def _has_mapping_evidence(reference_match, semantic_score, keyword_score):
    if reference_match:
        return True

    if semantic_score >= 0.82:
        return True

    return semantic_score >= 0.72 and keyword_score >= 0.12


def _mapping_basis(semantic_score, keyword_score):
    if semantic_score >= 0.82 and keyword_score >= 0.12:
        return "High semantic similarity with shared requirement terminology"
    if semantic_score >= 0.82:
        return "High semantic similarity"
    return "Semantic similarity with shared requirement terminology"


def _select_best_pairs(scored_pairs):
    selected = {}

    for pair in scored_pairs:
        source_key = ("source", pair["source_index"])
        if source_key not in selected or pair["score"] > selected[source_key]["score"]:
            selected[source_key] = pair

        target_key = ("target", pair["target_index"])
        if target_key not in selected or pair["score"] > selected[target_key]["score"]:
            selected[target_key] = pair

    unique_pairs = {}
    for pair in selected.values():
        key = (pair["source_index"], pair["target_index"])
        if key not in unique_pairs or pair["score"] > unique_pairs[key]["score"]:
            unique_pairs[key] = pair

    return sorted(
        unique_pairs.values(),
        key=lambda item: (-item["score"], item["source_index"], item["target_index"]),
    )


def _reference_match(source_requirement, target_requirement):
    source_ids = _requirement_ids(source_requirement)
    target_ids = _requirement_ids(target_requirement)
    source_related = set(source_requirement.get("related_ids") or [])
    target_related = set(target_requirement.get("related_ids") or [])

    if source_ids & target_related:
        return "Explicit source reference from uploaded document"

    if target_ids & source_related:
        return "Explicit target reference from uploaded document"

    shared_related = source_related & target_related
    if shared_related:
        return "Shared upstream reference from uploaded document"

    return ""


def _requirement_ids(requirement):
    return {
        str(value).upper()
        for value in (
            requirement.get("req_id"),
            requirement.get("id"),
            requirement.get("source_id"),
        )
        if value
    }


def keyword_overlap(source_text, target_text):
    """
    Requirement-term overlap scoring after removing lifecycle boilerplate.
    """

    source_words = _meaningful_tokens(source_text)
    target_words = _meaningful_tokens(target_text)

    if not source_words or not target_words:
        return 0.0

    overlap = len(source_words & target_words)
    total = len(source_words | target_words)

    return overlap / total


def _meaningful_tokens(text):
    stop_words = {
        "shall",
        "must",
        "should",
        "require",
        "required",
        "requirement",
        "requirements",
        "system",
        "user",
        "functional",
        "design",
        "installation",
        "operational",
        "performance",
        "qualification",
        "specification",
        "test",
        "verify",
        "verified",
        "validation",
        "validate",
        "the",
        "and",
        "for",
        "with",
        "from",
        "that",
        "this",
        "into",
        "when",
        "where",
        "each",
        "all",
        "able",
        "ensure",
        "provide",
        "support",
        "using",
        "based",
        "document",
        "procedure",
        "criteria",
        "expected",
        "result",
        "pass",
        "fail",
        "urs",
        "frs",
        "ds",
        "iq",
        "oq",
        "pq",
    }

    tokens = set()
    for token in re.findall(r"[a-z0-9]+", text.lower()):
        if len(token) <= 2 or token in stop_words:
            continue
        if token.isdigit():
            continue
        tokens.add(_normalize_token(token))

    return tokens


def _normalize_token(token):
    aliases = {
        "authenticated": "authentication",
        "authenticate": "authentication",
        "auth": "authentication",
        "logged": "login",
        "logging": "login",
        "reports": "report",
        "reporting": "report",
        "alerts": "alert",
        "notifications": "notification",
        "records": "record",
        "recording": "record",
        "stored": "store",
        "storage": "store",
        "displays": "display",
        "displayed": "display",
        "generated": "generate",
        "generates": "generate",
        "configured": "configure",
        "configuration": "configure",
    }
    if token in aliases:
        return aliases[token]
    for suffix in ("ing", "ed", "es", "s"):
        if token.endswith(suffix) and len(token) > len(suffix) + 3:
            return token[: -len(suffix)]
    return token
