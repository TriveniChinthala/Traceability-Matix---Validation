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

from app.services.classifier import detect_document_type, extract_requirements
from app.services.extractor import chunk_sections, extract_text, split_into_sections
from app.services.gap_detector import detect_gaps
from app.services.semantic_mapper import map_requirement_stage
from app.session_manager import get_active_session

BASE_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
LIFECYCLE_TYPES = ["URS", "FRS", "DS", "IQ", "OQ", "PQ"]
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
SIMILARITY_THRESHOLD = 0.72
LOW_CONFIDENCE_THRESHOLD = 0.82
CACHE_SCHEMA_VERSION = 6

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
    documents = {doc_type: [] for doc_type in LIFECYCLE_TYPES}
    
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
            document_type, _detection_basis = detect_document_type(filename, raw_text, sections)
            if not document_type:
                continue

            chunks = chunk_sections(sections)
            # SESSION ISOLATION: Pass session_id to include in requirement metadata
            requirements = extract_requirements(
                chunks,
                prefix=document_type,
                document_type=document_type,
                filename=filename,
                session_id=session_id  # Track session_id in requirements
            )
            documents[document_type].append(
                {
                    "filename": filename,
                    "document_type": document_type,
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
    # SESSION ISOLATION: If session_id provided, always re-extract for accuracy
    # This ensures session-filtered requirements are current
    if session_id:
        return extract_uploaded_requirements(session_id=session_id)
    
    if _requirements_are_fresh():
        cached_payload = _read_json(REQUIREMENTS_PATH)
        if cached_payload.get("session_id") is None:
            return cached_payload

    return extract_uploaded_requirements()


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
    present_documents = {
        doc_type
        for doc_type, documents in payload["documents"].items()
        if documents
    }
    missing_documents = [
        doc_type for doc_type in LIFECYCLE_TYPES if doc_type not in present_documents
    ]
    return {
        "ready_for_mapping": not missing_documents,
        "ready_for_rtm": not missing_documents,
        "missing_documents": missing_documents,
        "required_documents": LIFECYCLE_TYPES,
    }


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
    stage_mappings = []

    for source_type, target_type in ALLOWED_LIFECYCLE_PAIRS:
        # SESSION ISOLATION: Pass session_id to map_requirement_stage for RAG filtering
        stage_mappings.extend(
            map_requirement_stage(
                requirements_by_type.get(source_type, []),
                requirements_by_type.get(target_type, []),
                source_type,
                target_type,
                SIMILARITY_THRESHOLD,
                LOW_CONFIDENCE_THRESHOLD,
                session_id=session_id  # Include session_id for RAG context filtering
            ),
        )

    forward_traces = _build_forward_traces(requirements_by_type, stage_mappings)
    backward_traces = _build_backward_traces(
        requirements_by_type,
        stage_mappings,
        start_type="PQ",
    )
    gaps = detect_gaps(
        requirements_by_type,
        stage_mappings,
        LIFECYCLE_TYPES,
        SIMILARITY_THRESHOLD,
        LOW_CONFIDENCE_THRESHOLD,
    )
    gaps["forward_trace_gaps"] = _trace_gap_rows(
        forward_traces,
        root_type="URS",
        required_types=LIFECYCLE_TYPES[1:],
    )
    gaps["pq_backward_trace_gaps"] = _trace_gap_rows(
        backward_traces,
        root_type="PQ",
        required_types=LIFECYCLE_TYPES[: LIFECYCLE_TYPES.index("PQ")],
    )
    result = {
        "schema_version": CACHE_SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "session_id": session_id,
        "readiness": readiness,
        "requirements": requirements_by_type,
        "mappings": stage_mappings,
        "forward_traces": forward_traces,
        "backward_traces": backward_traces,
        "gaps": gaps,
    }
    _write_json(MAPPINGS_PATH, result)
    return result


def load_or_build_traceability():
    """Load cached traceability or build if cache is stale."""
    if _mapping_results_are_fresh():
        return _read_json(MAPPINGS_PATH)

    return build_traceability()


def _build_forward_traces(requirements_by_type, stage_mappings):
    """Build forward traceability traces starting from URS."""
    mapping_lookup = _best_mapping_lookup(stage_mappings, "source")
    traces = []

    for requirement in requirements_by_type.get("URS", []):
        trace = {"URS": requirement}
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


def _build_backward_traces(requirements_by_type, stage_mappings, start_type="PQ"):
    """Build backward traceability traces from specified type."""
    mapping_lookup = _best_mapping_lookup(stage_mappings, "target")
    start_index = LIFECYCLE_TYPES.index(start_type)
    traces = []

    for requirement in requirements_by_type.get(start_type, []):
        trace = {start_type: requirement}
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


def _trace_gap_rows(traces, root_type, required_types):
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
                    "root_type": root_type,
                    "root_id": root_id,
                    "root_text": trace[root_type]["text"],
                    "missing_types": missing_types,
                },
            )

    return gaps


def _assign_unique_requirement_ids(documents):
    """Assign requirement IDs while preserving IDs extracted from source rows."""
    global_id_counter = {}
    seen_ids = set()

    for doc_type in LIFECYCLE_TYPES:
        for document in documents.get(doc_type, []):
            for requirement in document.get("requirements", []):
                existing_id = str(
                    requirement.get("source_id")
                    or requirement.get("req_id")
                    or requirement.get("id")
                    or ""
                ).upper()
                if existing_id and existing_id.startswith(doc_type) and existing_id not in seen_ids:
                    req_id = existing_id
                else:
                    doc_key = doc_type
                    if doc_key not in global_id_counter:
                        global_id_counter[doc_key] = 0

                    global_id_counter[doc_key] += 1
                    req_id = f"{doc_type}-{global_id_counter[doc_key]:03d}"

                seen_ids.add(req_id)
                requirement["req_id"] = req_id
                requirement["id"] = req_id
                requirement.setdefault("source_id", req_id)


def _requirements_are_fresh():
    """Check if cached requirements are up-to-date."""
    if not os.path.exists(REQUIREMENTS_PATH):
        return False

    try:
        cached_requirements = _read_json(REQUIREMENTS_PATH)
    except (OSError, json.JSONDecodeError):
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
