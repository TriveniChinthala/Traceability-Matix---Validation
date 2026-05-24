import os
import re
import shutil

import fitz
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from app.services.classifier import (
    detect_document_category,
    detect_document_type,
    extract_requirements,
)
from app.services.extractor import chunk_sections, extract_text, split_into_sections
from app.services.traceability_engine import load_or_extract_uploaded_requirements

router = APIRouter()


BASE_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
PROJECT_DIR = os.path.normpath(os.path.join(BASE_DIR, ".."))
WORKSPACE_DIR = os.path.normpath(os.path.join(BASE_DIR, "..", ".."))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "storage", "uploads")
LEGACY_UPLOAD_FOLDERS = (
    os.path.join(PROJECT_DIR, "data", "uploads"),
    os.path.join(WORKSPACE_DIR, "data", "uploads"),
)
CACHE_FILES = (
    os.path.join(BASE_DIR, "storage", "extracted", "requirements.json"),
    os.path.join(BASE_DIR, "storage", "extracted", "mapping_results.json"),
    os.path.join(BASE_DIR, "storage", "matrices", "traceability_matrix.xlsx"),
    os.path.join(PROJECT_DIR, "storage", "session_state.json"),
    os.path.join(BASE_DIR, "storage", "session_state.json"),
)
VECTOR_DB_FOLDERS = (
    os.path.join(WORKSPACE_DIR, "vector_db"),
    os.path.join(PROJECT_DIR, "vector_db"),
    os.path.join(os.getcwd(), "vector_db"),
)


def _ensure_upload_folder():
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def prepare_runtime_storage_on_startup():
    _ensure_upload_folder()

    for filename in os.listdir(UPLOAD_FOLDER):
        if filename.startswith(".pending-"):
            pending_path = os.path.join(UPLOAD_FOLDER, filename)
            try:
                os.remove(pending_path)
            except OSError as error:
                print(f"Warning: Could not remove pending upload {pending_path}: {error}")

    _clear_cached_outputs()


def clear_runtime_storage_on_startup():
    if os.path.exists(UPLOAD_FOLDER):
        shutil.rmtree(UPLOAD_FOLDER)
    _ensure_upload_folder()

    for folder in LEGACY_UPLOAD_FOLDERS:
        if os.path.exists(folder):
            shutil.rmtree(folder)

    _clear_cached_outputs()

    for folder in VECTOR_DB_FOLDERS:
        if os.path.exists(folder):
            shutil.rmtree(folder)


@router.get("/uploads")
def list_uploaded_documents():
    requirements_payload = load_or_extract_uploaded_requirements()
    documents = []

    for doc_type, doc_items in requirements_payload.get("documents", {}).items():
        for document in doc_items:
            filename = document["filename"]
            if not os.path.exists(_safe_upload_path(filename)):
                continue

            documents.append(
                {
                    "id": filename,
                    "filename": filename,
                    "document_type": doc_type,
                    "detection_basis": document.get("detection_basis") or "detected",
                    "category": document.get("category") or "unknown",
                    "category_label": document.get("category_label") or "Unknown category",
                    "is_reference": document.get("is_reference", False),
                    "status": "uploaded successfully",
                    "requirements_found": len(document.get("requirements", [])),
                    "requirements": document.get("requirements", []),
                },
            )

    return {"documents": documents}


@router.post("/upload")
async def upload_document(file: UploadFile = File(...), expected_type: str = Form("")):
    _ensure_upload_folder()
    file_path = os.path.join(UPLOAD_FOLDER, file.filename)
    pending_path = os.path.join(UPLOAD_FOLDER, f".pending-{file.filename}")

    if os.path.exists(file_path):
        raise HTTPException(
            status_code=409,
            detail=f"{file.filename} is already uploaded.",
        )

    with open(pending_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    raw_text = extract_text(pending_path)
    sections = split_into_sections(raw_text)
    chunks = chunk_sections(sections)

    document_type, detection_basis = detect_document_type(file.filename, raw_text, sections)
    category, category_label = detect_document_category(file.filename, raw_text, sections)
    expected_type = expected_type.upper().strip()

    if document_type is None:
        if os.path.exists(pending_path):
            os.remove(pending_path)

        raise HTTPException(
            status_code=422,
            detail=(
                "This file is invalid for this RTM workflow. Upload only URS, "
                "FRS, DS, IQ, OQ, PQ, or SOP reference documents."
            ),
        )

    if expected_type and document_type != expected_type:
        if os.path.exists(pending_path):
            os.remove(pending_path)

        raise HTTPException(
            status_code=422,
            detail=(
                f"You uploaded this file for missing {expected_type}, but it was "
                f"detected as {document_type}. Please upload the correct "
                f"{expected_type} document."
            ),
        )

    shutil.move(pending_path, file_path)
    _clear_cached_outputs()

    requirements = []
    if document_type != "SOP":
        requirements = extract_requirements(
            chunks,
            prefix=document_type or "REQ",
            document_type=document_type,
            filename=file.filename,
        )
        for requirement in requirements:
            requirement["category"] = category
            requirement["category_label"] = category_label

    return {
        "filename": file.filename,
        "status": "uploaded successfully",
        "document_type": document_type,
        "detection_basis": detection_basis,
        "category": category,
        "category_label": category_label,
        "is_reference": document_type == "SOP",
        "requirements_found": len(requirements),
        "requirements": requirements,
    }


@router.get("/uploads/preview/{filename:path}")
def preview_document(filename: str):
    file_path = _safe_upload_path(filename)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Uploaded document was not found.")

    return FileResponse(
        file_path,
        filename=os.path.basename(file_path),
        content_disposition_type="inline",
    )


@router.get("/uploads/preview-data/{filename:path}")
def preview_document_data(filename: str):
    file_path = _safe_upload_path(filename)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Uploaded document was not found.")

    extension = os.path.splitext(filename)[1].lower()

    if extension == ".pdf":
        try:
            return _pdf_preview(filename, file_path)
        except Exception:
            return _extracted_text_preview(filename, file_path, "pdf")

    if extension == ".docx":
        try:
            return _docx_preview(filename, file_path)
        except Exception:
            return _extracted_text_preview(filename, file_path, "docx")

    if extension == ".doc":
        return _extracted_text_preview(filename, file_path, "doc")

    if extension in (".xlsx", ".xlsm"):
        try:
            return _xlsx_preview(filename, file_path)
        except Exception:
            return _extracted_text_preview(filename, file_path, "xlsx")

    if extension == ".xls":
        return _extracted_text_preview(filename, file_path, "xls")

    if extension in (".txt", ".csv"):
        return _text_preview(filename, file_path)

    return {
        "filename": filename,
        "preview_type": "file",
        "blocks": [],
    }


@router.delete("/upload/{filename:path}")
def delete_document(filename: str):
    file_path = _safe_upload_path(filename)
    if os.path.exists(file_path):
        try:
            os.remove(file_path)
        except OSError as error:
            raise HTTPException(
                status_code=500,
                detail=f"{filename} could not be removed from storage: {error}",
            ) from error

    _clear_cached_outputs()

    for folder in VECTOR_DB_FOLDERS:
        if os.path.exists(folder):
            try:
                shutil.rmtree(folder)
            except OSError as error:
                print(f"Warning: Could not remove vector store folder {folder}: {error}")

    return {
        "filename": filename,
        "status": "removed successfully",
    }


@router.delete("/uploads")
def delete_all_documents():
    if os.path.exists(UPLOAD_FOLDER):
        try:
            shutil.rmtree(UPLOAD_FOLDER)
        except OSError as error:
            raise HTTPException(
                status_code=500,
                detail=f"Uploaded documents could not be removed from storage: {error}",
            ) from error

    for folder in LEGACY_UPLOAD_FOLDERS:
        if os.path.exists(folder):
            try:
                shutil.rmtree(folder)
            except OSError as error:
                print(f"Warning: Could not remove legacy upload folder {folder}: {error}")

    _clear_cached_outputs()
    for folder in VECTOR_DB_FOLDERS:
        if os.path.exists(folder):
            try:
                shutil.rmtree(folder)
            except OSError as error:
                print(f"Warning: Could not remove vector store folder {folder}: {error}")

    return {
        "status": "removed successfully",
        "removed": 0,
    }

def _docx_preview(filename, file_path):
    return {
        "filename": filename,
        "preview_type": "docx",
        "blocks": _overview_preview_blocks(filename, extract_text(file_path)),
    }


def _xlsx_preview(filename, file_path):
    return {
        "filename": filename,
        "preview_type": "xlsx",
        "blocks": _overview_preview_blocks(filename, extract_text(file_path)),
    }


def _pdf_preview(filename, file_path):
    with fitz.open(file_path) as document:
        page_count = document.page_count

    text = extract_text(file_path)

    return {
        "filename": filename,
        "preview_type": "pdf",
        "page_count": page_count,
        "blocks": _overview_preview_blocks(filename, text),
    }


def _text_preview(filename, file_path):
    with open(file_path, "r", encoding="utf-8", errors="replace") as handle:
        text = handle.read(8000)

    return {
        "filename": filename,
        "preview_type": "text",
        "blocks": _overview_preview_blocks(filename, text),
    }


def _extracted_text_preview(filename, file_path, preview_type):
    text = extract_text(file_path)
    return {
        "filename": filename,
        "preview_type": preview_type,
        "blocks": _overview_preview_blocks(filename, text) if text else [],
    }


def _overview_preview_blocks(filename, text):
    sections = split_into_sections(text or "")
    document_type, _basis = detect_document_type(filename, text or "", sections)
    category, category_label = detect_document_category(filename, text or "", sections)
    requirement_rows = _preview_requirement_rows(sections, document_type)
    overview_points = _preview_overview_points(sections)
    section_names = [
        section["heading"]
        for section in sections
        if section.get("heading") and section.get("heading") != "General"
    ][:6]

    blocks = [
        {
            "type": "overview",
            "title": "Simplified Overview",
            "items": [
                f"Detected type: {document_type or 'Not detected'}",
                f"Category: {category_label or category or 'Unknown category'}",
                f"Detected requirement candidates: {len(requirement_rows)}",
            ],
        },
    ]

    if section_names:
        blocks.append(
            {
                "type": "overview",
                "title": "Main Sections",
                "items": section_names,
            },
        )

    if overview_points:
        blocks.append(
            {
                "type": "overview",
                "title": "Document Summary",
                "items": overview_points,
            },
        )

    if requirement_rows:
        blocks.append(
            {
                "type": "requirements_summary",
                "title": "Requirement Preview",
                "items": requirement_rows[:5],
            },
        )

    return blocks


def _preview_requirement_rows(sections, document_type):
    if not document_type or document_type == "SOP":
        return []

    requirements = extract_requirements(
        chunk_sections(sections),
        prefix=document_type,
        document_type=document_type,
    )
    return [
        {
            "id": requirement.get("req_id") or requirement.get("id") or "",
            "section": requirement.get("section") or "",
            "text": requirement.get("text") or "",
        }
        for requirement in requirements
    ]


def _preview_overview_points(sections):
    points = []
    blocked_terms = (
        "revision",
        "approval",
        "prepared by",
        "reviewed by",
        "approved by",
        "confidential",
    )

    for section in sections:
        heading = section.get("heading") or "General"
        normalized_heading = heading.lower()
        if any(term in normalized_heading for term in blocked_terms):
            continue

        for raw_line in section.get("text", "").splitlines():
            line = " ".join(raw_line.split()).strip(" -")
            if len(line) < 35 or len(line) > 220:
                continue
            lower_line = line.lower()
            if any(term in lower_line for term in blocked_terms):
                continue
            if re.search(r"\b(URS|FRS|DS|IQ|OQ|PQ)-\d+", line):
                continue

            points.append(f"{heading}: {line}" if heading != "General" else line)
            break

        if len(points) >= 3:
            break

    return points


def _structured_text_blocks(text, title=None):
    blocks = []
    current_title = title
    current_lines = []

    for raw_line in (text or "").splitlines():
        line = " ".join(str(raw_line).split()).strip()
        if not line:
            continue

        if _preview_heading(line):
            if current_lines:
                blocks.append(
                    {
                        "type": "paragraph",
                        "title": current_title,
                        "text": "\n".join(current_lines[:6]),
                    },
                )
                current_lines = []
            current_title = line
            blocks.append({"type": "heading", "text": line})
            continue

        if _preview_requirement_line(line):
            if current_lines:
                blocks.append(
                    {
                        "type": "paragraph",
                        "title": current_title,
                        "text": "\n".join(current_lines[:6]),
                    },
                )
                current_lines = []
            blocks.append({"type": "requirement", "title": current_title, "text": line})
            continue

        current_lines.append(line)
        if len(current_lines) >= 4:
            blocks.append(
                {
                    "type": "paragraph",
                    "title": current_title,
                    "text": "\n".join(current_lines),
                },
            )
            current_lines = []

    if current_lines:
        blocks.append(
            {
                "type": "paragraph",
                "title": current_title,
                "text": "\n".join(current_lines[:6]),
            },
        )

    return blocks[:24]


def _preview_heading(line):
    return bool(
        len(line) <= 90
        and (
            line.isupper()
            or re.match(r"^\d+(\.\d+)*\.?\s+[A-Z]", line)
        )
    )


def _preview_requirement_line(line):
    lower_line = line.lower()
    return bool(
        re.search(r"\b(URS|FRS|DS|IQ|OQ|PQ)-\d+", line)
        or re.search(
            r"\b(shall|must|should|required|verify|validate|capture|record|display|generate|support)\b",
            lower_line,
        )
    )

def _safe_upload_path(filename):
    upload_root = os.path.abspath(UPLOAD_FOLDER)
    requested_path = os.path.abspath(os.path.join(upload_root, filename))

    if not requested_path.startswith(upload_root + os.sep):
        raise HTTPException(status_code=400, detail="Invalid filename.")

    return requested_path


def _clear_cached_outputs():
    for path in CACHE_FILES:
        if os.path.exists(path):
            try:
                os.remove(path)
            except OSError as error:
                print(f"Warning: Could not remove cached output {path}: {error}")
