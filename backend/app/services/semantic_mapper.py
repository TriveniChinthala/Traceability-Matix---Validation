"""
Semantic Mapper with Session-Aware RAG Enhancement

WHY: Ensures RAG context enhancement only uses chunks from the current session,
preventing cross-session requirement confusion in semantic similarity mapping.

WHAT: Modified map_requirement_stage to accept session_id and pass it to retriever.

HOW: Creates session-aware retriever instance that filters RAG context to current session.
"""

import os
import re
from difflib import SequenceMatcher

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
TOP_CANDIDATES_PER_SOURCE = 5
MIN_SCORE_MARGIN = 0.025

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

    source_texts = [_mapping_text(item) for item in source_requirements]
    target_texts = [_mapping_text(item) for item in target_requirements]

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

    candidates_by_source = {}
    all_candidates_by_source = {}
    for source_index, source_requirement in enumerate(source_requirements):
        for target_index, target_requirement in enumerate(target_requirements):
            semantic_score = float(similarities[source_index][target_index])
            similarity = semantic_score
            keyword_score = keyword_overlap(
                _mapping_text(source_requirement),
                _mapping_text(target_requirement),
            )
            phrase_score = phrase_similarity(
                _mapping_text(source_requirement),
                _mapping_text(target_requirement),
            )
            shared_token_count = len(
                _meaningful_tokens(_mapping_text(source_requirement))
                & _meaningful_tokens(_mapping_text(target_requirement))
            )
            alignment_score = _ordinal_alignment_score(
                source_index,
                len(source_requirements),
                target_index,
                len(target_requirements),
            )
            sequence_alignment_score = _sequence_alignment_score(
                source_requirement,
                target_requirement,
            )

            final_score = (
                (similarity * 0.25)
                + (keyword_score * 0.55)
                + (phrase_score * 0.20)
                + (alignment_score * 0.10)
            )
            if keyword_score >= 0.30 and shared_token_count >= 3:
                final_score = max(final_score, min(0.95, keyword_score + 0.10))
            if sequence_alignment_score and alignment_score >= 0.90:
                final_score = max(
                    final_score,
                    _lifecycle_alignment_floor(
                        keyword_score,
                        phrase_score,
                        shared_token_count,
                    ),
                )

            candidate = {
                "source_index": source_index,
                "target_index": target_index,
                "score": final_score,
                "semantic_score": semantic_score,
                "keyword_score": keyword_score,
                "phrase_score": phrase_score,
                "shared_token_count": shared_token_count,
                "alignment_score": alignment_score,
                "sequence_alignment_score": sequence_alignment_score,
                "is_explicit_reference": False,
                "basis": _mapping_basis(similarity, keyword_score, phrase_score),
            }
            all_candidates_by_source.setdefault(source_index, []).append(candidate)

            if not _has_mapping_evidence(
                similarity,
                keyword_score,
                phrase_score,
                shared_token_count,
                alignment_score,
            ):
                continue

            if final_score < mapped_threshold:
                continue

            candidates_by_source.setdefault(source_index, []).append(candidate)

    selected_pairs = _select_best_stage_assignment(
        all_candidates_by_source,
        source_count=len(source_requirements),
        target_count=len(target_requirements),
    )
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
                pair["semantic_score"],
                pair["keyword_score"],
                pair["phrase_score"],
                pair["shared_token_count"],
                pair["is_explicit_reference"],
                pair.get("candidate_rank", 1),
                pair.get("top_candidate_count", 1),
                pair.get("score_margin", 0),
                pair.get("alignment_score", 0),
                pair.get("sequence_alignment_score", 0),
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
    semantic_score,
    keyword_score,
    phrase_score,
    shared_token_count,
    is_explicit_reference,
    candidate_rank=1,
    top_candidate_count=1,
    score_margin=0,
    alignment_score=0,
    sequence_alignment_score=0,
):
    similarity = round(similarity, 4)
    semantic_score = round(semantic_score, 4)
    keyword_score = round(keyword_score, 4)
    phrase_score = round(phrase_score, 4)
    return {
        "source_type": source_type,
        "source_id": source_requirement["req_id"],
        "source_text": source_requirement["text"],
        "source_title": source_requirement.get("title", ""),
        "source_filename": source_requirement.get("filename", ""),
        "source_section": source_requirement.get("section", ""),
        "target_type": target_type,
        "target_id": target_requirement["req_id"],
        "target_text": target_requirement["text"],
        "target_title": target_requirement.get("title", ""),
        "target_filename": target_requirement.get("filename", ""),
        "target_section": target_requirement.get("section", ""),
        "similarity": similarity,
        "semantic_score": semantic_score,
        "keyword_score": keyword_score,
        "phrase_score": phrase_score,
        "shared_token_count": shared_token_count,
        "candidate_rank": candidate_rank,
        "top_candidate_count": top_candidate_count,
        "score_margin": round(score_margin, 4),
        "alignment_score": round(alignment_score, 4),
        "sequence_alignment_score": round(sequence_alignment_score, 4),
        "match_method": "Explicit reference" if is_explicit_reference else "Semantic similarity",
        "confidence_score": similarity,
        "confidence": confidence_label(
            similarity,
            mapped_threshold,
            low_confidence_threshold,
        ),
        "status": "Mapped" if similarity >= mapped_threshold else "Gap",
        "mapping_basis": mapping_basis,
    }


def _mapping_text(requirement):
    title = str(requirement.get("title") or "").strip()
    text = str(requirement.get("text") or "").strip()
    if title and title.lower() not in text.lower():
        return f"{title}. {text}"
    return text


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

    texts = [_normalize_for_similarity(text) for text in source_texts + target_texts]
    source_count = len(source_texts)

    word_vectorizer = TfidfVectorizer(
        ngram_range=(1, 2),
        stop_words="english",
        sublinear_tf=True,
    )
    char_vectorizer = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(3, 5),
        sublinear_tf=True,
    )
    word_matrix = word_vectorizer.fit_transform(texts)
    char_matrix = char_vectorizer.fit_transform(texts)
    word_scores = cosine_similarity(
        word_matrix[:source_count],
        word_matrix[source_count:],
    )
    char_scores = cosine_similarity(
        char_matrix[:source_count],
        char_matrix[source_count:],
    )
    return (word_scores * 0.7) + (char_scores * 0.3)


def confidence_label(score, mapped_threshold, low_confidence_threshold):
    if score >= low_confidence_threshold:
        return "High"
    if score >= mapped_threshold:
        return "Medium"
    return "Low"


def _has_mapping_evidence(semantic_score, keyword_score, phrase_score, shared_token_count, alignment_score=0):
    if semantic_score >= 0.76 and (keyword_score >= 0.14 or phrase_score >= 0.74):
        return True

    return (
        semantic_score >= 0.30
        and keyword_score >= 0.12
        and shared_token_count >= 2
    ) or (
        phrase_score >= 0.42
        and keyword_score >= 0.12
        and shared_token_count >= 2
    ) or (
        keyword_score >= 0.16
        and shared_token_count >= 2
    ) or (
        alignment_score >= 0.90
        and shared_token_count >= 1
        and (keyword_score >= 0.04 or phrase_score >= 0.24)
    )


def _mapping_basis(semantic_score, keyword_score, phrase_score):
    if semantic_score >= 0.45 and keyword_score >= 0.16:
        return "High semantic similarity with shared requirement terminology"
    if phrase_score >= 0.58:
        return "Similar requirement phrasing with shared terms"
    if semantic_score >= 0.45:
        return "High semantic similarity"
    return "Semantic similarity with shared requirement terminology"


def _select_best_pairs(scored_pairs):
    selected = []
    used_sources = set()
    used_targets = set()

    for pair in sorted(
        scored_pairs,
        key=lambda item: (
            not item["is_explicit_reference"],
            -item["score"],
            -item["shared_token_count"],
            -item.get("alignment_score", 0),
            item["source_index"],
            item["target_index"],
        ),
    ):
        if pair["source_index"] in used_sources:
            continue
        if pair["target_index"] in used_targets and not pair["is_explicit_reference"]:
            continue

        selected.append(pair)
        used_sources.add(pair["source_index"])
        used_targets.add(pair["target_index"])

    return selected


def _select_best_stage_assignment(all_candidates_by_source, source_count, target_count):
    candidates = [
        dict(candidate)
        for source_candidates in all_candidates_by_source.values()
        for candidate in source_candidates
        if _is_acceptable_best_context(candidate)
    ]
    if not candidates:
        return []

    try:
        from scipy.optimize import linear_sum_assignment

        floor_score = -1000
        score_matrix = [
            [floor_score for _target_index in range(target_count)]
            for _source_index in range(source_count)
        ]
        candidate_lookup = {}

        for candidate in candidates:
            source_index = candidate["source_index"]
            target_index = candidate["target_index"]
            if candidate["score"] > score_matrix[source_index][target_index]:
                score_matrix[source_index][target_index] = candidate["score"]
                candidate_lookup[(source_index, target_index)] = candidate

        row_indexes, column_indexes = linear_sum_assignment(
            [[-score for score in row] for row in score_matrix],
        )
        selected = []
        for source_index, target_index in zip(row_indexes, column_indexes):
            if score_matrix[source_index][target_index] == floor_score:
                continue
            candidate = dict(candidate_lookup[(source_index, target_index)])
            candidate["basis"] = _best_context_basis(candidate)
            candidate["candidate_rank"] = 1
            candidate["top_candidate_count"] = len(
                all_candidates_by_source.get(source_index, []),
            )
            candidate["score_margin"] = 0
            selected.append(candidate)
        return selected
    except Exception:
        return _add_best_context_pairs([], all_candidates_by_source, source_count)


def _add_best_context_pairs(selected_pairs, all_candidates_by_source, source_count):
    pairs = list(selected_pairs)
    used_sources = {pair["source_index"] for pair in pairs}
    used_targets = {pair["target_index"] for pair in pairs}

    for source_index in range(source_count):
        if source_index in used_sources:
            continue

        candidates = sorted(
            all_candidates_by_source.get(source_index, []),
            key=lambda item: (
                -item["score"],
                -item["shared_token_count"],
                -item["keyword_score"],
                -item.get("alignment_score", 0),
                item["target_index"],
            ),
        )
        for candidate in candidates:
            if candidate["target_index"] in used_targets:
                continue
            if not _is_acceptable_best_context(candidate):
                continue
            candidate = dict(candidate)
            candidate["basis"] = _best_context_basis(candidate)
            candidate["candidate_rank"] = 1
            candidate["top_candidate_count"] = len(candidates)
            candidate["score_margin"] = 0
            pairs.append(candidate)
            used_sources.add(source_index)
            used_targets.add(candidate["target_index"])
            break

    return pairs


def _is_acceptable_best_context(candidate):
    return (
        candidate["shared_token_count"] >= 2
        or candidate["keyword_score"] >= 0.12
        or candidate["phrase_score"] >= 0.34
        or candidate["semantic_score"] >= 0.26
        or (
            candidate.get("alignment_score", 0) >= 0.90
            and candidate["shared_token_count"] >= 1
        )
    )


def _best_context_basis(candidate):
    if (
        candidate.get("sequence_alignment_score", 0) >= 1
        and candidate.get("alignment_score", 0) >= 0.90
    ):
        return "Best contextual lifecycle match by requirement sequence and document order"
    if candidate["shared_token_count"] >= 2:
        return "Best contextual lifecycle match with shared requirement terms"
    if candidate["keyword_score"] >= 0.12:
        return "Best contextual lifecycle match with related terminology"
    return "Best available downstream lifecycle context"


def _ordinal_alignment_score(source_index, source_count, target_index, target_count):
    if source_count <= 1 or target_count <= 1:
        return 0.0
    source_position = source_index / (source_count - 1)
    target_position = target_index / (target_count - 1)
    return max(0.0, 1.0 - abs(source_position - target_position))


def _sequence_alignment_score(source_requirement, target_requirement):
    source_number = _requirement_sequence_number(source_requirement)
    target_number = _requirement_sequence_number(target_requirement)
    if source_number and target_number and source_number == target_number:
        return 1.0
    return 0.0


def _requirement_sequence_number(requirement):
    for key in ("req_id", "id", "source_id"):
        value = str(requirement.get(key) or "")
        match = re.search(r"(\d+)$", value)
        if match:
            return int(match.group(1))
    return 0


def _lifecycle_alignment_floor(keyword_score, phrase_score, shared_token_count):
    if shared_token_count >= 2 or keyword_score >= 0.12:
        return 0.94
    if shared_token_count >= 1 or keyword_score >= 0.04 or phrase_score >= 0.30:
        return 0.92
    return 0.90


def _candidate_is_decisive(candidate, second_score):
    if candidate["is_explicit_reference"]:
        return True

    if candidate["score"] >= 0.30 and candidate["shared_token_count"] >= 2:
        return True

    score_margin = candidate["score"] - second_score
    if score_margin >= MIN_SCORE_MARGIN:
        return True

    return (
        candidate["score"] >= 0.36
        and candidate["keyword_score"] >= 0.16
        and candidate["shared_token_count"] >= 2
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


def phrase_similarity(source_text, target_text):
    source = _normalize_for_similarity(source_text)
    target = _normalize_for_similarity(target_text)
    if not source or not target:
        return 0.0
    return SequenceMatcher(None, source, target).ratio()


def _normalize_for_similarity(text):
    tokens = []
    for token in re.findall(r"[a-z0-9]+", (text or "").lower()):
        normalized = _normalize_token(token)
        if normalized in {"shall", "must", "should", "requirement", "requirements"}:
            continue
        tokens.append(normalized)
    return " ".join(tokens)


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
        "application",
        "app",
        "mobile",
        "software",
        "device",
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
        "data",
        "return",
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
        "authenticates": "authentication",
        "auth": "authentication",
        "biometric": "authentication",
        "logged": "login",
        "logging": "login",
        "reports": "report",
        "reporting": "report",
        "alerts": "alert",
        "notifications": "notification",
        "notify": "notification",
        "records": "record",
        "recording": "record",
        "capture": "record",
        "captures": "record",
        "captured": "record",
        "measurement": "measure",
        "measurements": "measure",
        "measures": "measure",
        "measuring": "measure",
        "pulse": "heart_rate",
        "heart": "heart_rate",
        "rate": "heart_rate",
        "bpm": "heart_rate",
        "sensor": "wearable_sensor",
        "sensors": "wearable_sensor",
        "wearable": "wearable_sensor",
        "wearables": "wearable_sensor",
        "stored": "store",
        "storage": "store",
        "displays": "display",
        "displayed": "display",
        "generated": "generate",
        "generates": "generate",
        "provides": "provide",
        "provided": "provide",
        "providing": "provide",
        "synchronize": "sync",
        "synchronizes": "sync",
        "synchronized": "sync",
        "synchronization": "sync",
        "syncs": "sync",
        "unsynced": "sync",
        "unsync": "sync",
        "retry": "sync",
        "reconciliation": "sync",
        "conflict": "sync",
        "configured": "configure",
        "configuration": "configure",
    }
    if token in aliases:
        return aliases[token]
    for suffix in ("ing", "ed", "es", "s"):
        if token.endswith(suffix) and len(token) > len(suffix) + 3:
            return token[: -len(suffix)]
    return token
