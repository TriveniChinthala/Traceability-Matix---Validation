import os
import shutil

from docx import Document
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from openpyxl import load_workbook
from app.rag.vector_store import VectorStore
from app.services.classifier import detect_document_type, extract_requirements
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


def clear_runtime_storage_on_startup():
    if os.path.exists(UPLOAD_FOLDER):
        shutil.rmtree(UPLOAD_FOLDER)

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
            documents.append(
                {
                    "id": document["filename"],
                    "filename": document["filename"],
                    "document_type": doc_type,
                    "detection_basis": "detected",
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
    expected_type = expected_type.upper().strip()

    if document_type is None:
        if expected_type:
            if os.path.exists(pending_path):
                os.remove(pending_path)

            raise HTTPException(
                status_code=422,
                detail=(
                    f"This file could not be uploaded for missing {expected_type} "
                    "because its document type could not be detected. Please upload "
                    f"the correct {expected_type} document."
                ),
            )

        shutil.move(pending_path, file_path)
        _clear_cached_outputs()

        return {
            "filename": file.filename,
            "status": "uploaded successfully",
            "document_type": None,
            "detection_basis": "invalid",
            "requirements_found": 0,
            "requirements": [],
        }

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

    vector_store = VectorStore()
    vector_store.store_chunks(
        chunks,
        metadata={
            "filename": file.filename,
            "doc_type": document_type,
        },
    )

    requirements = extract_requirements(
        chunks,
        prefix=document_type or "REQ",
        document_type=document_type,
        filename=file.filename,
    )

    return {
        "filename": file.filename,
        "status": "uploaded successfully",
        "document_type": document_type,
        "detection_basis": detection_basis,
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
        os.remove(file_path)

    vector_store = VectorStore()
    vector_store.delete_chunks_by_filename(filename)
    _clear_cached_outputs()

    return {
        "filename": filename,
        "status": "removed successfully",
    }


@router.delete("/uploads")
def delete_all_documents():
    if os.path.exists(UPLOAD_FOLDER):
        shutil.rmtree(UPLOAD_FOLDER)

    for folder in LEGACY_UPLOAD_FOLDERS:
        if os.path.exists(folder):
            shutil.rmtree(folder)

    _clear_cached_outputs()

    return {
        "status": "removed successfully",
        "removed": 0,
    }

def _docx_preview(filename, file_path):
    document = Document(file_path)
    blocks = []

    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if text:
            blocks.append({"type": "paragraph", "text": text})

    for table in document.tables:
        rows = []
        for row in table.rows[:12]:
            cells = [cell.text.strip() for cell in row.cells[:6]]
            if any(cells):
                rows.append(cells)
        if rows:
            blocks.append({"type": "table", "rows": rows})

    return {
        "filename": filename,
        "preview_type": "docx",
        "blocks": blocks[:40],
    }


def _xlsx_preview(filename, file_path):
    workbook = load_workbook(file_path, read_only=True, data_only=True)
    blocks = []

    for worksheet in workbook.worksheets[:3]:
        rows = []
        for row in worksheet.iter_rows(max_row=15, max_col=8, values_only=True):
            values = ["" if value is None else str(value) for value in row]
            if any(values):
                rows.append(values)
        if rows:
            blocks.append(
                {
                    "type": "sheet",
                    "title": worksheet.title,
                    "rows": rows,
                },
            )

    workbook.close()
    return {
        "filename": filename,
        "preview_type": "xlsx",
        "blocks": blocks,
    }


def _text_preview(filename, file_path):
    with open(file_path, "r", encoding="utf-8", errors="replace") as handle:
        text = handle.read(8000)

    return {
        "filename": filename,
        "preview_type": "text",
        "blocks": [{"type": "paragraph", "text": text}],
    }


def _extracted_text_preview(filename, file_path, preview_type):
    text = extract_text(file_path)
    return {
        "filename": filename,
        "preview_type": preview_type,
        "blocks": [{"type": "paragraph", "text": text[:8000]}] if text else [],
    }

def _safe_upload_path(filename):
    upload_root = os.path.abspath(UPLOAD_FOLDER)
    requested_path = os.path.abspath(os.path.join(upload_root, filename))

    if not requested_path.startswith(upload_root + os.sep):
        raise HTTPException(status_code=400, detail="Invalid filename.")

    return requested_path


def _clear_cached_outputs():
    for path in CACHE_FILES:
        if os.path.exists(path):
            os.remove(path)
