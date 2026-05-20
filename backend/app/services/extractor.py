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

    for raw_line in text.splitlines():
        # Remove useless document noise
        if _is_noise_line(raw_line):
            continue
        line = raw_line.strip()
        if not line:
            continue

        if _looks_like_heading(line):
            if current_lines:
                sections.append(
                    {
                        "heading": current_heading,
                        "text": "\n".join(current_lines),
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

    requirement_pattern = re.compile(
        r"^(URS|FRS|DS|IQ|OQ|PQ)(?:-[A-Z0-9]+)*-\d+",
        re.IGNORECASE,
    )

    for section in sections:

        current_chunk = []

        for line in section["text"].splitlines():

            line = line.strip()

            if not line:
                continue

            # Start new requirement chunk
            if requirement_pattern.match(line):

                if current_chunk:
                    chunks.append(
                        {
                            "heading": section["heading"],
                            "text": "\n".join(current_chunk),
                        }
                    )

                current_chunk = [line]

            else:
                current_chunk.append(line)

        # Final chunk
        if current_chunk:
            chunks.append(
                {
                    "heading": section["heading"],
                    "text": "\n".join(current_chunk),
                }
            )

    return chunks


def _extract_pdf_text(file_path):
    text_parts = []
    pdf = fitz.open(file_path)

    for page in pdf:
        page_text = page.get_text().strip()
        if page_text:
            text_parts.append(page_text)
        else:
            ocr_text = _ocr_page(page)
            if ocr_text:
                text_parts.append(ocr_text)

    return "\n".join(text_parts)


def _extract_docx_text(file_path):
    doc = Document(file_path)
    text_parts = []

    for block in _iter_docx_blocks(doc):
        if isinstance(block, Paragraph):
            text = block.text.strip()
            if text:
                text_parts.append(text)
            continue

        for row in block.rows:
            cells = [_normalize_cell_text(cell.text) for cell in row.cells]
            if any(cells):
                text_parts.append(" | ".join(cells))

    return "\n".join(text_parts)


def _iter_docx_blocks(doc):
    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            yield Paragraph(child, doc)
        elif isinstance(child, CT_Tbl):
            yield Table(child, doc)


def _normalize_cell_text(text):
    return re.sub(r"\s+", " ", text or "").strip()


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
            return handle.read()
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

    return "\n".join(rows)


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

    return "\n".join(text_parts)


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
        return pytesseract.image_to_string(image).strip()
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
        return pytesseract.image_to_string(image).strip()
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
