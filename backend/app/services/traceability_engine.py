"""
Traceability Engine with Session-Aware Requirement Extraction and Mapping

WHY: Provides core requirement extraction, lifecycle readiness checking, and
traceability mapping for pharmaceutical validation documents.

WHAT CHANGED: Added session_id filtering throughout to ensure all operations
are scoped to the active upload session, preventing cross-session requirement mixing.

HOW COMPATIBLE: All functions maintain backward compatibility with optional
session_id parameters. When session_id is None, behavior matches original implementation.
"""

import json
import os
from datetime import datetime, timezone

from app.services.classifier import (
    detect_document_category,
    detect_document_type,
    extract_requirements,
)
from app.services.extractor import chunk_sections, extract_text, split_into_sections
from app.services.gap_detector import detect_gaps
from app.services.semantic_mapper import map_requirement_stage
from app.session_manager import get_active_session

BASE_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
LIFECYCLE_TYPES = ["URS", "FRS", "DS", "IQ", "OQ", "PQ"]
REFERENCE_TYPES = ["SOP"]
TRACKED_DOCUMENT_TYPES = LIFECYCLE_TYPES + REFERENCE_TYPES
ALLOWED_LIFECYCLE_PAIRS = [
    ("URS", "FRS"),
    ("FRS", "DS"),
    ("DS", "IQ"),
    ("IQ", "OQ"),
    ("OQ", "PQ"),
]
UPLOAD_FOLDER = os.path.join(BASE_DIR, "storage", "uploads")
EXTRACTED_FOLDER = os.path.join(BASE_DIR, "storage", "extracted")
REQUIREMENTS_PATH = os.path.join(EXTRACTED_FOLDER, "requirements.json")
MAPPINGS_PATH = os.path.join(EXTRACTED_FOLDER, "mapping_results.json")
SIMILARITY_THRESHOLD = 0.20
LOW_CONFIDENCE_THRESHOLD = 0.45
CACHE_SCHEMA_VERSION = 33
DOMAIN_PROFILES = {
    "heart_pulse": {
        "label": "Heart Pulse",
        "terms": {
            "heart pulse",
            "heartpulse",
            "pulse",
            "pulse alert",
            "pulse measurement",
        },
    },
    "fermenter": {
        "label": "Fermenter",
        "terms": {
            "fermenter",
            "fermentation",
            "bioreactor",
            "vessel",
            "agitation",
            "agitator",
            "sparger",
            "aeration",
            "broth",
            "media",
            "cip",
            "sip",
            "sterilization",
            "harvest",
        },
    },
    "heart_rate_monitor": {
        "label": "Heart Rate Monitor",
        "terms": {
            "heart",
            "rate",
            "heartrate",
            "bpm",
            "wearable",
            "wellness",
            "biometric",
            "mobile",
            "alert",
            "sensor",
            "synchronization",
        },
    },
}

def get_session_upload_folder(session_id):
    return os.path.join(UPLOAD_FOLDER, session_id)

def _write_json(path, payload):
    """Write JSON payload to file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)


def _read_json(path):
    """Read JSON payload from file."""
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def extract_uploaded_requirements(session_id=None):
    """
    Extract requirements from uploaded documents.
    
    SESSION ISOLATION: If session_id provided, only extracts requirements 
    with matching session_id in metadata. Filters uploaded files to those 
    tracked in the session.
    
    Args:
        session_id (str, optional): Session ID to filter extracted requirements.
                                    If None, extracts from all uploads.
    
    Returns:
        dict: Requirements payload with documents organized by type
    """
    documents = {doc_type: [] for doc_type in TRACKED_DOCUMENT_TYPES}
    
    # SESSION ISOLATION: Get list of files for this session
    session_info = get_active_session()
    session_files = set()
    if session_id and session_info:
        session_files = set(session_info.get("documents_uploaded", []))

    session_upload_folder = (
        get_session_upload_folder(session_id)
        if session_id
        else UPLOAD_FOLDER
    )

    if os.path.exists(session_upload_folder):
        for filename in sorted(os.listdir(session_upload_folder)):
            # SESSION ISOLATION: Skip files not in this session if session_id provided
            if session_id and session_files and filename not in session_files:
                continue
            
            file_path = os.path.join(session_upload_folder, filename)
            if not os.path.isfile(file_path):
                continue

            raw_text = extract_text(file_path)
            sections = split_into_sections(raw_text)
            document_type, detection_basis = detect_document_type(filename, raw_text, sections)
            if not document_type:
                continue
            if document_type not in TRACKED_DOCUMENT_TYPES:
                continue

            chunks = chunk_sections(sections)
            category, category_label = detect_document_category(filename, raw_text, sections)
            # SESSION ISOLATION: Pass session_id to include in requirement metadata
            requirements = []
            if document_type in LIFECYCLE_TYPES:
                requirements = extract_requirements(
                    chunks,
                    prefix=document_type,
                    document_type=document_type,
                    filename=filename,
                    session_id=session_id  # Track session_id in requirements
                )
                for requirement in requirements:
                    requirement["category"] = category
                    requirement["category_label"] = category_label

            documents[document_type].append(
                {
                    "filename": filename,
                    "document_type": document_type,
                    "detection_basis": detection_basis,
                    "category": category,
                    "category_label": category_label,
                    "is_reference": document_type in REFERENCE_TYPES,
                    "sections": sections,
                    "chunks": chunks,
                    "requirements": requirements,
                },
            )

    _assign_unique_requirement_ids(documents)
    payload = {
        "schema_version": CACHE_SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "documents": documents,
        "session_id": session_id,  # SESSION ISOLATION: Include session_id in payload
    }
    _write_json(REQUIREMENTS_PATH, payload)
    return payload


def load_or_extract_uploaded_requirements(session_id=None):
    """
    Load cached requirements or extract if cache is stale.
    
    SESSION ISOLATION: When session_id provided, extracts requirements 
    for that specific session rather than using cached data.
    
    Args:
        session_id (str, optional): Session ID to extract/filter by
        
    Returns:
        dict: Requirements payload
    """
    if _requirements_are_fresh():
        cached_payload = _read_json(REQUIREMENTS_PATH)
        if cached_payload.get("session_id") == session_id:
            return cached_payload

    return extract_uploaded_requirements(session_id=session_id)


def flatten_requirements(requirements_payload, session_id=None):
    """
    Flatten requirements by document type.
    
    SESSION ISOLATION: If session_id provided, filters to include only 
    requirements with matching session_id.
    
    Args:
        requirements_payload (dict): Requirements payload
        session_id (str, optional): Filter to this session
        
    Returns:
        dict: Requirements organized by document type
    """
    ordered_requirements = {}

    for doc_type in LIFECYCLE_TYPES:
        documents = requirements_payload["documents"].get(doc_type, [])
        ordered_requirements[doc_type] = [
            requirement
            for document in documents
            for requirement in document["requirements"]
            # SESSION ISOLATION: Filter by session_id if provided
            if not session_id or requirement.get("session_id") == session_id
        ]

    return ordered_requirements


def lifecycle_readiness(requirements_payload=None):
    """Check if all required lifecycle documents are present."""
    payload = requirements_payload or extract_uploaded_requirements()
    concept_consistency = analyze_document_concept_consistency(payload)
    package_status = _validation_package_status(payload)
    missing_documents = sorted(
        {
            doc_type
            for package in package_status
            for doc_type in package["missing_documents"]
        },
        key=LIFECYCLE_TYPES.index,
    )
    duplicate_packages = [
        package for package in package_status if package.get("has_duplicate_types")
    ]
    is_ready = bool(package_status) and all(package["is_complete"] for package in package_status)
    return {
        "ready_for_mapping": is_ready,
        "ready_for_rtm": is_ready,
        "missing_documents": missing_documents,
        "required_documents": LIFECYCLE_TYPES,
        "concept_consistency": concept_consistency,
        "validation_packages": package_status,
        "duplicate_lifecycle_types": duplicate_packages,
        "message": _readiness_message(missing_documents, duplicate_packages),
    }


def analyze_document_concept_consistency(requirements_payload):
    concept_groups = {}
    unknown_documents = []

    for doc_type, documents in requirements_payload.get("documents", {}).items():
        for document in documents:
            concept = document.get("category") or _infer_document_concept(document)
            entry = {
                "filename": document.get("filename", ""),
                "document_type": doc_type,
                "is_reference": document.get("is_reference", False),
            }
            if concept == "unknown":
                unknown_documents.append(entry)
                continue

            concept_groups.setdefault(concept, []).append(entry)

    known_concepts = sorted(concept_groups)
    labels = {
        concept: _category_label(concept)
        for concept in known_concepts
    }

    return {
        "is_consistent": True,
        "primary_concept": known_concepts[0] if known_concepts else "unknown",
        "concepts": [
            {
                "concept": concept,
                "label": labels[concept],
                "documents": concept_groups[concept],
            }
            for concept in known_concepts
        ],
        "unknown_documents": unknown_documents,
        "message": "",
    }


def _validation_package_status(requirements_payload):
    grouped = {}

    for doc_type in LIFECYCLE_TYPES:
        for document in requirements_payload.get("documents", {}).get(doc_type, []):
            category = document.get("category") or _infer_document_concept(document)
            if category == "unknown":
                continue

            package = grouped.setdefault(
                category,
                {
                    "category": category,
                    "label": _category_label(category),
                    "documents": {},
                    "duplicate_documents": {},
                    "missing_documents": [],
                    "is_complete": False,
                    "has_duplicate_types": False,
                },
            )
            package["documents"].setdefault(doc_type, []).append(document.get("filename", ""))

    for package in grouped.values():
        package["missing_documents"] = [
            doc_type for doc_type in LIFECYCLE_TYPES if doc_type not in package["documents"]
        ]
        package["duplicate_documents"] = {
            doc_type: filenames
            for doc_type, filenames in package["documents"].items()
            if len(filenames) > 1
        }
        package["has_duplicate_types"] = bool(package["duplicate_documents"])
        package["is_complete"] = (
            not package["missing_documents"] and not package["has_duplicate_types"]
        )

    return sorted(grouped.values(), key=lambda item: item["label"])


def _readiness_message(missing_documents, duplicate_packages):
    if duplicate_packages:
        package_labels = ", ".join(package["label"] for package in duplicate_packages)
        return (
            "One or more categories contain duplicate lifecycle document types: "
            f"{package_labels}. Each category must contain only one URS, FRS, DS, IQ, OQ, and PQ."
        )

    if missing_documents:
        return "Lifecycle documents missing. Mapping is blocked until all required documents are uploaded."

    return ""


def _infer_document_concept(document):
    text_parts = [document.get("filename", "")]
    text_parts.extend(section.get("heading", "") for section in document.get("sections", [])[:8])
    text_parts.extend(section.get("text", "") for section in document.get("sections", [])[:4])
    text_parts.extend(
        requirement.get("text", "")
        for requirement in document.get("requirements", [])[:20]
    )
    normalized_text = _normalize_concept_text(" ".join(text_parts))
    scores = {}

    for concept, profile in DOMAIN_PROFILES.items():
        scores[concept] = sum(
            1 for term in profile["terms"] if term in normalized_text
        )

    concept, score = max(scores.items(), key=lambda item: item[1])
    return concept if score > 0 else "unknown"


def _category_label(category):
    if category in DOMAIN_PROFILES:
        return DOMAIN_PROFILES[category]["label"]
    if not category or category == "unknown":
        return "Unknown category"
    return str(category).replace("_", " ").title()


def _normalize_concept_text(text):
    return "".join(character.lower() if character.isalnum() else " " for character in text)


def build_traceability():
    """
    Build complete traceability mapping for current session.
    
    SESSION ISOLATION: Loads active session and ensures all requirements,
    mappings, and traces are limited to current session data only.
    
    Returns:
        dict: Complete traceability results with mappings and traces
    """
    # SESSION ISOLATION: Get current active session for filtering
    session_id = _active_session_id_with_uploads()
    
    requirements_payload = load_or_extract_uploaded_requirements(session_id=session_id)
    readiness = lifecycle_readiness(requirements_payload)
    # SESSION ISOLATION: Filter requirements to active session
    requirements_by_type = flatten_requirements(requirements_payload, session_id=session_id)
    requirements_by_category = group_requirements_by_category(
        requirements_payload,
        session_id=session_id,
    )
    stage_mappings = []
    forward_traces = []
    backward_traces = []
    gaps_by_category = {}
    aggregate_gaps = _empty_gaps()

    for category, category_requirements in requirements_by_category.items():
        category_mappings = []
        for source_type, target_type in ALLOWED_LIFECYCLE_PAIRS:
            mapped_pairs = map_requirement_stage(
                category_requirements.get(source_type, []),
                category_requirements.get(target_type, []),
                source_type,
                target_type,
                SIMILARITY_THRESHOLD,
                LOW_CONFIDENCE_THRESHOLD,
                session_id=session_id,
            )
            for mapping in mapped_pairs:
                mapping["category"] = category
                mapping["category_label"] = _category_label(category)
            category_mappings.extend(mapped_pairs)
            stage_mappings.extend(mapped_pairs)

        category_forward_traces = _build_forward_traces(
            category_requirements,
            category_mappings,
            category=category,
        )
        category_backward_traces = _build_backward_traces(
            category_requirements,
            category_mappings,
            start_type="PQ",
            category=category,
        )
        category_gaps = detect_gaps(
            category_requirements,
            category_mappings,
            LIFECYCLE_TYPES,
            SIMILARITY_THRESHOLD,
            LOW_CONFIDENCE_THRESHOLD,
        )
        category_gaps["forward_trace_gaps"] = _trace_gap_rows(
            category_forward_traces,
            root_type="URS",
            required_types=LIFECYCLE_TYPES[1:],
            category=category,
        )
        category_gaps["pq_backward_trace_gaps"] = _trace_gap_rows(
            category_backward_traces,
            root_type="PQ",
            required_types=LIFECYCLE_TYPES[: LIFECYCLE_TYPES.index("PQ")],
            category=category,
        )
        gaps_by_category[category] = {
            "category": category,
            "category_label": _category_label(category),
            **category_gaps,
        }
        _extend_gaps(aggregate_gaps, category_gaps)
        forward_traces.extend(category_forward_traces)
        backward_traces.extend(category_backward_traces)

    gaps = aggregate_gaps
    result = {
        "schema_version": CACHE_SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "session_id": session_id,
        "readiness": readiness,
        "requirements": requirements_by_type,
        "requirements_by_category": requirements_by_category,
        "mappings": stage_mappings,
        "forward_traces": forward_traces,
        "backward_traces": backward_traces,
        "gaps": gaps,
        "gaps_by_category": gaps_by_category,
    }
    _write_json(MAPPINGS_PATH, result)
    return result


def group_requirements_by_category(requirements_payload, session_id=None):
    grouped = {}

    for doc_type in LIFECYCLE_TYPES:
        for document in requirements_payload.get("documents", {}).get(doc_type, []):
            category = document.get("category") or _infer_document_concept(document)
            if category == "unknown":
                continue

            category_requirements = grouped.setdefault(
                category,
                {lifecycle_type: [] for lifecycle_type in LIFECYCLE_TYPES},
            )

            for requirement in document.get("requirements", []):
                if session_id and requirement.get("session_id") != session_id:
                    continue
                requirement["category"] = category
                requirement["category_label"] = document.get("category_label") or _category_label(category)
                category_requirements[doc_type].append(requirement)

    return grouped


def load_or_build_traceability():
    """Load cached traceability or build if cache is stale."""
    if _mapping_results_are_fresh():
        return _read_json(MAPPINGS_PATH)

    return build_traceability()


def _build_forward_traces(requirements_by_type, stage_mappings, category=None):
    """Build forward traceability traces starting from URS."""
    mapping_lookup = _best_mapping_lookup(stage_mappings, "source")
    traces = []

    for requirement in requirements_by_type.get("URS", []):
        trace = {"URS": requirement}
        if category:
            trace["_category"] = category
            trace["_category_label"] = _category_label(category)
        current_type = "URS"
        current_id = requirement["req_id"]

        for next_type in LIFECYCLE_TYPES[1:]:
            mapping = mapping_lookup.get((current_type, current_id))
            if not mapping:
                break

            trace[next_type] = mapping["target_requirement"]
            current_type = next_type
            current_id = mapping["target_id"]

        traces.append(trace)

    return traces


def _build_backward_traces(requirements_by_type, stage_mappings, start_type="PQ", category=None):
    """Build backward traceability traces from specified type."""
    mapping_lookup = _best_mapping_lookup(stage_mappings, "target")
    start_index = LIFECYCLE_TYPES.index(start_type)
    traces = []

    for requirement in requirements_by_type.get(start_type, []):
        trace = {start_type: requirement}
        if category:
            trace["_category"] = category
            trace["_category_label"] = _category_label(category)
        current_type = start_type
        current_id = requirement["req_id"]

        for prev_type in reversed(LIFECYCLE_TYPES[:start_index]):
            mapping = mapping_lookup.get((current_type, current_id))
            if not mapping:
                break

            trace[prev_type] = mapping["source_requirement"]
            current_type = prev_type
            current_id = mapping["source_id"]

        traces.append(trace)

    return traces


def _best_mapping_lookup(stage_mappings, side):
    """Create lookup table for best mappings."""
    lookup = {}

    for mapping in stage_mappings:
        if side == "source":
            key = (mapping["source_type"], mapping["source_id"])
            if key not in lookup or mapping["confidence_score"] > lookup[key]["confidence_score"]:
                lookup[key] = {
                    "target_requirement": {
                        "req_id": mapping["target_id"],
                        "text": mapping["target_text"],
                        "document_type": mapping["target_type"],
                        "similarity": mapping["similarity"],
                        "status": mapping["status"],
                    },
                    "target_id": mapping["target_id"],
                    "confidence_score": mapping["confidence_score"],
                }
        else:  # side == "target"
            key = (mapping["target_type"], mapping["target_id"])
            if key not in lookup or mapping["confidence_score"] > lookup[key]["confidence_score"]:
                lookup[key] = {
                    "source_requirement": {
                        "req_id": mapping["source_id"],
                        "text": mapping["source_text"],
                        "document_type": mapping["source_type"],
                        "similarity": mapping["similarity"],
                        "status": mapping["status"],
                    },
                    "source_id": mapping["source_id"],
                    "confidence_score": mapping["confidence_score"],
                }

    return lookup


def _trace_gap_rows(traces, root_type, required_types, category=None):
    """Identify gaps in traces."""
    gaps = []

    for trace in traces:
        if root_type not in trace:
            continue

        root_id = trace[root_type]["req_id"]
        missing_types = [doc_type for doc_type in required_types if doc_type not in trace]

        if missing_types:
            gaps.append(
                {
                    "category": category or trace.get("_category", ""),
                    "category_label": _category_label(category or trace.get("_category", "")),
                    "root_type": root_type,
                    "root_id": root_id,
                    "root_text": trace[root_type]["text"],
                    "missing_types": missing_types,
                },
            )

    return gaps


def _empty_gaps():
    return {
        "unmapped_requirements": [],
        "missing_downstream_mappings": [],
        "orphan_validation_artifacts": [],
        "low_confidence_mappings": [],
        "incomplete_lifecycle_coverage": [],
        "forward_trace_gaps": [],
        "pq_backward_trace_gaps": [],
    }


def _extend_gaps(aggregate_gaps, category_gaps):
    for key in aggregate_gaps:
        aggregate_gaps[key].extend(category_gaps.get(key, []))


def _assign_unique_requirement_ids(documents):
    """Assign requirement IDs while preserving IDs extracted from source rows."""
    seen_ids = set()
    next_numbers = {doc_type: 1 for doc_type in LIFECYCLE_TYPES}

    for doc_type in LIFECYCLE_TYPES:
        for document in documents.get(doc_type, []):
            for requirement in document.get("requirements", []):
                existing_id = str(requirement.get("req_id") or requirement.get("id") or "").upper()
                if existing_id and existing_id.startswith(doc_type) and existing_id not in seen_ids:
                    req_id = existing_id
                    next_numbers[doc_type] = max(
                        next_numbers[doc_type],
                        _requirement_number(req_id) + 1,
                    )
                else:
                    req_id, next_numbers[doc_type] = _next_requirement_id(
                        doc_type,
                        seen_ids,
                        next_numbers[doc_type],
                    )

                seen_ids.add(req_id)
                requirement["req_id"] = req_id
                requirement["id"] = req_id
                requirement.setdefault("source_id", req_id)


def _next_requirement_id(doc_type, seen_ids, start_number):
    number = start_number
    while True:
        req_id = f"{doc_type}-{number:03d}"
        number += 1
        if req_id not in seen_ids:
            return req_id, number


def _requirement_number(req_id):
    digits = "".join(character for character in str(req_id).rsplit("-", 1)[-1] if character.isdigit())
    return int(digits) if digits else 0


def _requirements_are_fresh():
    """Check if cached requirements are up-to-date."""
    if not os.path.exists(REQUIREMENTS_PATH):
        return False

    try:
        cached_requirements = _read_json(REQUIREMENTS_PATH)
    except (OSError, json.JSONDecodeError):
        return False

    if cached_requirements.get("schema_version") != CACHE_SCHEMA_VERSION:
        return False

    cached_files = {
        document.get("filename")
        for documents in cached_requirements.get("documents", {}).values()
        for document in documents
        if document.get("filename")
    }
    current_files = {
        file
        for root, _dirs, files in os.walk(UPLOAD_FOLDER)
        for file in files
        if not file.startswith(".pending-")
    }
    if cached_files != current_files:
        return False

    req_time = os.path.getmtime(REQUIREMENTS_PATH)

    for root, _dirs, files in os.walk(UPLOAD_FOLDER):
        for file in files:
            if file.startswith(".pending-"):
                continue
            file_path = os.path.join(root, file)
            if os.path.getmtime(file_path) > req_time:
                return False

    return True


def _mapping_results_are_fresh():
    """Check if cached mapping results are up-to-date."""
    if not os.path.exists(MAPPINGS_PATH) or not os.path.exists(REQUIREMENTS_PATH):
        return False

    try:
        cached_mapping = _read_json(MAPPINGS_PATH)
        cached_requirements = _read_json(REQUIREMENTS_PATH)
    except (OSError, json.JSONDecodeError):
        return False

    if cached_mapping.get("schema_version") != CACHE_SCHEMA_VERSION:
        return False

    active_session_id = _active_session_id_with_uploads()
    if active_session_id and cached_mapping.get("session_id") != active_session_id:
        return False

    if cached_mapping.get("session_id") != cached_requirements.get("session_id"):
        return False

    map_time = os.path.getmtime(MAPPINGS_PATH)
    req_time = os.path.getmtime(REQUIREMENTS_PATH)

    return req_time < map_time


def _active_session_id_with_uploads():
    active_session = get_active_session()
    if not active_session:
        return None

    session_id = active_session.get("session_id")
    uploaded_files = active_session.get("documents_uploaded") or []
    session_folder = get_session_upload_folder(session_id) if session_id else ""

    if session_id and uploaded_files and os.path.exists(session_folder):
        return session_id

    return None
