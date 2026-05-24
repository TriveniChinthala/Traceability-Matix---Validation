import io
import os
import re
import subprocess
import tempfile
import pytesseract

pytesseract.pytesseract.tesseract_cmd = (
    r"C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
)

import fitz
from docx import Document
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph


def extract_text(file_path):
    lower_path = file_path.lower()

    if lower_path.endswith(".pdf"):
        return _extract_pdf_text(file_path)

    if lower_path.endswith(".docx"):
        return _extract_docx_text(file_path)

    if lower_path.endswith(".doc"):
        return _extract_doc_text(file_path)

    if lower_path.endswith((".txt", ".csv")):
        return _extract_plain_text(file_path)

    if lower_path.endswith(('.xls', '.xlsx')):
        return _extract_excel_text(file_path)

    if lower_path.endswith('.pptx'):
        return _extract_pptx_text(file_path)

    if lower_path.endswith('.ppt'):
        return _extract_ppt_text(file_path)

    if lower_path.endswith(('.png', '.jpg', '.jpeg', '.bmp', '.tiff', '.tif')):
        return _extract_image_text(file_path)

    return ""


def split_into_sections(text):
    sections = []
    current_heading = "General"
    current_lines = []
    current_page = None

    for raw_line in text.splitlines():
        # Remove useless document noise
        if _is_noise_line(raw_line):
            continue
        line = raw_line.strip()
        if not line:
            continue

        page_match = re.match(r"^\[PAGE\s+(\d+)\]$", line, re.IGNORECASE)
        if page_match:
            if current_lines:
                sections.append(
                    {
                        "heading": current_heading,
                        "text": "\n".join(current_lines),
                        "page_number": current_page,
                    },
                )
                current_lines = []
            current_page = int(page_match.group(1))
            continue

        if _looks_like_heading(line):
            if current_lines:
                sections.append(
                    {
                        "heading": current_heading,
                        "text": "\n".join(current_lines),
                        "page_number": current_page,
                    },
                )
                current_lines = []
            current_heading = line
        else:
            current_lines.append(line)

    if current_lines:
        sections.append(
            {
                "heading": current_heading,
            "text": "\n".join(current_lines),
                "page_number": current_page,
            },
        )

    if not sections and text.strip():
        sections.append({"heading": "General", "text": text.strip()})

    return sections


def chunk_sections(sections):
    """
    Requirement-aware chunking.

    Each lifecycle requirement becomes one chunk.
    """

    chunks = []

    for section in sections:

        current_chunk = []

        for line in section["text"].splitlines():

            line = line.strip()

            if not line:
                continue

            # Start a new chunk for IDs, table rows, numbered items, or
            # standalone requirement-style statements.
            if _starts_requirement_chunk(line):

                if current_chunk:
                    chunks.append(
                        _build_chunk(section, current_chunk),
                    )

                current_chunk = [line]

            else:
                current_chunk.append(line)

        # Final chunk
        if current_chunk:
            chunks.append(
                _build_chunk(section, current_chunk),
            )

    return chunks


def _extract_pdf_text(file_path):
    pages = []
    pdf = fitz.open(file_path)

    for page_index, page in enumerate(pdf, start=1):
        page_parts = [f"[PAGE {page_index}]"]
        page_text = _extract_pdf_page_text(page).strip()
        if page_text:
            page_parts.append(page_text)
        else:
            ocr_text = _ocr_page(page)
            if ocr_text:
                page_parts.append(ocr_text)

        table_text = _extract_pdf_tables(page)
        if table_text:
            page_parts.append(table_text)

        if len(page_parts) > 1:
            pages.append("\n".join(page_parts))

    return _cleanup_extracted_text("\n\n".join(pages))


def _extract_docx_text(file_path):
    doc = Document(file_path)
    text_parts = []

    for block in _iter_docx_blocks(doc):
        if isinstance(block, Paragraph):
            text = block.text.strip()
            if text:
                if _paragraph_is_heading(block):
                    text = text.upper()
                text_parts.append(text)
            continue

        for row in block.rows:
            cells = [_normalize_cell_text(cell.text) for cell in row.cells]
            cells = _dedupe_adjacent_cells(cells)
            if any(cells):
                text_parts.append(" | ".join(cells))

    return _cleanup_extracted_text("\n".join(text_parts))


def _iter_docx_blocks(doc):
    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, doc)
        elif isinstance(child, CT_Tbl):
            yield Table(child, doc)


def _normalize_cell_text(text):
    return re.sub(r"\s+", " ", text or "").strip()


def _dedupe_adjacent_cells(cells):
    deduped = []
    for cell in cells:
        if deduped and cell and cell == deduped[-1]:
            continue
        deduped.append(cell)
    return deduped


def _extract_doc_text(file_path):
    converted = _convert_office_to_docx(file_path)
    if converted:
        return _extract_docx_text(converted)

    try:
        result = subprocess.run(
            ["antiword", file_path],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0:
            return result.stdout
    except Exception:
        pass

    return ""


def _extract_plain_text(file_path):
    try:
        with open(file_path, "r", encoding="utf-8", errors="replace") as handle:
            return _cleanup_extracted_text(handle.read())
    except Exception:
        return ""


def _extract_excel_text(file_path):
    try:
        import pandas as pd
    except ImportError:
        return ""

    try:
        sheets = pd.read_excel(file_path, sheet_name=None, header=None, dtype=str)
    except Exception:
        return ""

    rows = []
    for sheet_name, df in sheets.items():
        rows.append(str(sheet_name).strip())
        for row in df.fillna("").values:
            cells = [str(value).strip() for value in row]
            if any(cells):
                rows.append(" | ".join(cells))

    return _cleanup_extracted_text("\n".join(rows))


def _extract_pptx_text(file_path):
    try:
        from pptx import Presentation
    except ImportError:
        return ""

    try:
        presentation = Presentation(file_path)
    except Exception:
        return ""

    text_parts = []
    for slide in presentation.slides:
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text:
                text_parts.append(shape.text)
            if shape.shape_type == 19 and getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    for cell in row.cells:
                        if cell.text:
                            text_parts.append(cell.text)

    return _cleanup_extracted_text("\n".join(text_parts))


def _extract_ppt_text(file_path):
    converted = _convert_office_to_pptx(file_path)
    if converted:
        return _extract_pptx_text(converted)
    return ""


def _convert_office_to_docx(file_path):
    return _convert_office_file(file_path, "docx")


def _convert_office_to_pptx(file_path):
    return _convert_office_file(file_path, "pptx")


def _convert_office_file(file_path, output_ext):
    try:
        with tempfile.TemporaryDirectory() as output_dir:
            subprocess.run(
                [
                    "soffice",
                    "--headless",
                    "--convert-to",
                    output_ext,
                    "--outdir",
                    output_dir,
                    file_path,
                ],
                capture_output=True,
                text=True,
                timeout=60,
                check=True,
            )
            output_file = os.path.join(
                output_dir,
                f"{os.path.splitext(os.path.basename(file_path))[0]}.{output_ext}",
            )
            if os.path.exists(output_file):
                return output_file
    except Exception:
        pass
    return ""


def _extract_image_text(file_path):
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        return ""

    try:
        image = Image.open(file_path)
        return _cleanup_extracted_text(pytesseract.image_to_string(image).strip())
    except Exception:
        return ""


def _ocr_page(page):
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        return ""

    try:
        pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2))
        image = Image.open(io.BytesIO(pixmap.tobytes("png")))
        return _cleanup_extracted_text(pytesseract.image_to_string(image).strip())
    except (FileNotFoundError, OSError, pytesseract.pytesseract.TesseractNotFoundError):
        return ""
    except Exception:
        return ""


def _looks_like_heading(line):
    if len(line) > 90:
        return False

    return bool(
        re.match(r"^(\d+(\.\d+)*\s+)?[A-Z][A-Z0-9 &/()-]{2,}$", line)
        or re.match(r"^\d+(\.\d+)*\.?\s+[A-Z]", line)
        or re.match(r"^[A-Z][A-Za-z0-9 &/()-]{2,}$", line)
    )


def _paragraph_is_heading(paragraph):
    style_name = getattr(getattr(paragraph, "style", None), "name", "") or ""
    if style_name.lower().startswith("heading"):
        return True
    return _looks_like_heading(paragraph.text.strip())


def _extract_pdf_page_text(page):
    blocks = page.get_text("blocks") or []
    lines = []
    for block in sorted(blocks, key=lambda item: (round(item[1]), round(item[0]))):
        text = _cleanup_line(block[4])
        if text:
            lines.append(text)
    return "\n".join(lines)


def _extract_pdf_tables(page):
    try:
        tables = page.find_tables()
    except Exception:
        return ""

    rows = []
    for table in getattr(tables, "tables", []) or []:
        try:
            extracted = table.extract()
        except Exception:
            continue
        for row in extracted or []:
            cells = [_normalize_cell_text(cell) for cell in row]
            if any(cells):
                rows.append(" | ".join(cells))
    return "\n".join(rows)


def _cleanup_extracted_text(text):
    lines = [_cleanup_line(line) for line in (text or "").splitlines()]
    lines = _remove_repeated_headers_footers(lines)
    merged = []

    for line in lines:
        if not line:
            if merged and merged[-1]:
                merged.append("")
            continue

        if (
            merged
            and merged[-1]
            and not _should_keep_line_break(merged[-1], line)
        ):
            merged[-1] = f"{merged[-1]} {line}"
        else:
            merged.append(line)

    return "\n".join(line for line in merged if line).strip()


def _cleanup_line(line):
    line = re.sub(r"[ \t]+", " ", line or "")
    line = re.sub(r"([A-Za-z])-\s+([a-z])", r"\1\2", line)
    line = re.sub(r"\b([A-Z])\s+(?=[A-Z]\b)", r"\1", line)
    line = line.replace("•", "-")
    return line.strip()


def _remove_repeated_headers_footers(lines):
    counts = {}
    normalized = []
    for line in lines:
        key = re.sub(r"\d+", "#", line.lower()).strip()
        normalized.append(key)
        if key and len(key) <= 90:
            counts[key] = counts.get(key, 0) + 1

    return [
        line
        for line, key in zip(lines, normalized)
        if not (counts.get(key, 0) >= 3 and not _looks_traceable_line(line))
    ]


def _should_keep_line_break(previous, current):
    if previous.startswith("[PAGE ") or current.startswith("[PAGE "):
        return True
    if "|" in previous or "|" in current:
        return True
    if _looks_like_heading(current) or _looks_like_heading(previous):
        return True
    if _starts_requirement_chunk(current):
        return True
    if re.search(r"[:.;!?)]$", previous):
        return True
    return False


def _starts_requirement_chunk(line):
    return bool(
        re.match(r"^(URS|FRS|DS|IQ|OQ|PQ)(?:-[A-Z0-9]+)*-\d+", line, re.IGNORECASE)
        or re.match(r"^\d+(?:\.\d+)*[.)]\s+\S+", line)
        or re.match(r"^[A-Z]?[.)]\s+\S+", line)
        or ("|" in line and _looks_traceable_line(line))
        or _looks_requirement_statement(line)
    )


def _looks_requirement_statement(line):
    lower_line = line.lower()
    return bool(
        re.search(r"\b(shall|must|should|required|requires|ensure|verify|validate|confirm)\b", lower_line)
        or re.search(r"\b(is|are) (available|configured|recorded|displayed|generated|maintained|stored)\b", lower_line)
        or re.search(r"\b(ability to|capable of|supports?|provides?|allows?|records?|captures?)\b", lower_line)
    )


def _looks_traceable_line(line):
    return bool(
        re.search(r"\b(URS|FRS|DS|IQ|OQ|PQ)(?:-[A-Z0-9]+)*-\d+", line, re.IGNORECASE)
        or _looks_requirement_statement(line)
    )


def _build_chunk(section, lines):
    text = "\n".join(lines)
    return {
        "heading": section["heading"],
        "section": section["heading"],
        "page_number": section.get("page_number"),
        "requirement_id": _first_requirement_id(text),
        "text": text,
    }


def _first_requirement_id(text):
    match = re.search(
        r"\b(URS|FRS|DS|IQ|OQ|PQ)(?:-[A-Z0-9]+)*-\d{1,4}[A-Z]?\b",
        text or "",
        re.IGNORECASE,
    )
    return match.group(0).upper() if match else None
def _is_noise_line(line):
    """
    Ignore non-traceable document content.
    """

    if not line:
        return True

    line = line.strip().lower()

    noise_patterns = [
        "prepared by",
        "reviewed by",
        "approved by",
        "signature",
        "draft for testing",
        "compliance and use note",
        "not intended for clinical",
        "role | name | signature",
        "approval section",
        "version |",
        "document id |",
        "status |",
        "date |",
    ]

    return any(pattern in line for pattern in noise_patterns)
