import re

REQUIREMENT_KEYWORDS = (
    "shall",
    "must",
    "should",
    "required",
    "requires",
    "ensure",
    "verify",
    "validate",
    "confirm",
    "capture",
    "record",
    "display",
    "generate",
    "maintain",
    "support",
)
DOCUMENT_TYPES = ("URS", "FRS", "DS", "IQ", "OQ", "PQ")
ID_PATTERN = re.compile(
    r"\b(URS|FRS|DS|IQ|OQ|PQ)(?:-[A-Z0-9]+)*-\d{1,4}[A-Z]?\b",
    re.IGNORECASE,
)
DOCUMENT_PROFILES = {
    "URS": {
        "title_terms": ("user requirement specification", "user requirements specification"),
        "content_terms": ("user-level requirements", "business requirement", "user requirement"),
        "structure_terms": ("functional requirements", "non-functional requirements"),
    },
    "FRS": {
        "title_terms": ("functional requirement specification", "functional requirements specification"),
        "content_terms": ("functional modules", "functional requirement", "data flow requirements"),
        "structure_terms": ("system overview", "security requirements"),
    },
    "DS": {
        "title_terms": ("design specification",),
        "content_terms": ("system architecture", "design components", "technology stack"),
        "structure_terms": ("data processing flow", "security design"),
    },
    "IQ": {
        "title_terms": ("installation qualification",),
        "content_terms": ("installation requirements", "installed software", "dependency validation"),
        "structure_terms": ("verification activities", "acceptance criteria"),
    },
    "OQ": {
        "title_terms": ("operational qualification",),
        "content_terms": ("operational test", "operational correctness", "controlled testing"),
        "structure_terms": ("test execution procedure", "acceptance criteria"),
    },
    "PQ": {
        "title_terms": ("performance qualification",),
        "content_terms": ("performance qualification", "real-world operating conditions"),
        "structure_terms": ("test execution strategy", "performance consistency"),
    },
}

DOCUMENT_LABELS = {
    "URS": ("user requirement specification", "user requirements specification"),
    "FRS": ("functional requirement specification", "functional requirements specification"),
    "DS": ("design specification",),
    "IQ": ("installation qualification",),
    "OQ": ("operational qualification",),
    "PQ": ("performance qualification",),
}


def detect_document_type(filename, text="", sections=None):
    normalized_name = re.sub(r"[^A-Z0-9]+", " ", filename.upper())
    normalized_text = text.lower()
    heading_text = "\n".join(section["heading"] for section in sections or []).lower()
    title_window = "\n".join(text.splitlines()[:12]).lower()
    title_lines = [line.strip().lower() for line in text.splitlines()[:12] if line.strip()]
    title_name_window = f"{normalized_name.lower()}\n{title_window}"

    explicit_type, explicit_basis = _detect_explicit_document_type(
        normalized_name,
        title_window,
        title_lines,
    )
    if explicit_type:
        return explicit_type, explicit_basis

    scores = {doc_type: 0 for doc_type in DOCUMENT_TYPES}
    reasons = {doc_type: [] for doc_type in DOCUMENT_TYPES}

    for doc_type, labels in DOCUMENT_LABELS.items():
        if re.search(rf"\b{doc_type}\b", normalized_name):
            scores[doc_type] += 12
            reasons[doc_type].append("filename")

        for label in labels:
            if label in title_window:
                scores[doc_type] += 20
                reasons[doc_type].append("title")

            if re.search(rf"{re.escape(label)}\s*\(?\b{doc_type}\b\)?", title_name_window):
                scores[doc_type] += 8
                reasons[doc_type].append("title")

    for doc_type, profile in DOCUMENT_PROFILES.items():
        for term in profile["title_terms"]:
            if term in title_window:
                scores[doc_type] += 8
                reasons[doc_type].append("title")
        for term in profile["content_terms"]:
            if term in normalized_text:
                scores[doc_type] += 3
                reasons[doc_type].append("content")
        for term in profile["structure_terms"]:
            if term in normalized_text or term in heading_text:
                scores[doc_type] += 2
                reasons[doc_type].append("structure")

    detected_type, score = max(scores.items(), key=lambda item: item[1])
    if score == 0:
        return None, "not detected"

    priority = ["title", "structure", "content", "filename"]
    detection_basis = ", ".join(
        basis for basis in priority if basis in reasons[detected_type]
    )
    return detected_type, detection_basis


def _detect_explicit_document_type(normalized_name, title_window, title_lines):
    for doc_type, labels in DOCUMENT_LABELS.items():
        for line in title_lines:
            if any(label in line for label in labels):
                return doc_type, "title"

            if re.search(rf"\b{doc_type}\b", line) and _line_looks_like_document_title(line):
                return doc_type, "title"

    for doc_type, labels in DOCUMENT_LABELS.items():
        if re.search(rf"\bdocument\s+type\s*[:\-]\s*(structured\s+|paragraph[- ]based\s+)?{doc_type}\b", title_window):
            return doc_type, "title"

        if re.search(rf"\b{doc_type}\b", normalized_name):
            return doc_type, "filename"

        for label in labels:
            if label in title_window:
                return doc_type, "title"

    return None, ""


def _line_looks_like_document_title(line):
    title_words = (
        "specification",
        "qualification",
        "procedure",
        "document type",
        "validation",
    )
    return any(word in line for word in title_words)


def extract_requirements(chunks, prefix="REQ", document_type=None, filename=None, session_id=None):
    """
    Extract requirements from chunks with optional session tracking.
    
    SESSION ISOLATION: If session_id provided, includes it in each requirement's metadata.
    
    Args:
        chunks (list): Document chunks to extract from
        prefix (str): Requirement ID prefix (e.g., 'URS', 'FRS')
        document_type (str): Detected document type
        filename (str): Source filename
        session_id (str, optional): Session ID for tracking
        
    Returns:
        list: Extracted requirements with session metadata if provided
    """
    requirements = []
    sentence_requirements = []
    table_header = None

    for chunk_index, chunk in enumerate(chunks, start=1):
        sentences = []
        for line in chunk["text"].splitlines():
            line = line.strip()
            if not line:
                continue
            if "|" in line:
                cells = _split_table_cells(line)
                if _looks_like_requirement_header(cells):
                    table_header = cells
                    continue
                table_requirement = _requirement_from_table_row(
                    table_header,
                    cells,
                    prefix,
                    document_type,
                    filename,
                    chunk["heading"],
                    chunk_index,
                    len(requirements) + 1,
                    session_id,
                )
                if table_requirement:
                    requirements.append(table_requirement)
                continue

            sentences.extend(re.split(r"(?<=[.!?])\s+", line))

        for sentence in sentences:
            normalized_sentence = sentence.strip()
            if not normalized_sentence:
                continue

            lower_sentence = normalized_sentence.lower()
            source_id = _first_requirement_id(normalized_sentence)
            if source_id or any(keyword in lower_sentence for keyword in REQUIREMENT_KEYWORDS):
                req_id = source_id or f"{prefix}-{len(sentence_requirements) + 1:03}"
                requirement = {
                    "id": req_id,
                    "req_id": req_id,
                    "source_id": source_id or req_id,
                    "document_type": document_type or prefix,
                    "doc_type": document_type or prefix,
                    "filename": filename,
                    "text": normalized_sentence.rstrip("."),
                    "section": chunk["heading"],
                    "source": _source_label(filename, chunk["heading"], source_id),
                    "related_ids": _related_requirement_ids(normalized_sentence, source_id),
                    "chunk_index": chunk_index,
                }
                
                # SESSION ISOLATION: Include session_id in requirement metadata for traceability
                if session_id:
                    requirement["session_id"] = session_id
                
                sentence_requirements.append(requirement)

    return requirements or sentence_requirements


def _split_table_cells(line):
    return [cell.strip() for cell in line.split("|")]


def _looks_like_requirement_header(cells):
    if cells and _first_requirement_id(cells[0]):
        return False

    header = " ".join(cells).lower()
    has_id_column = any(re.search(r"\bid\b", cell.lower()) for cell in cells)
    return has_id_column and any(
        term in header
        for term in (
            "requirement",
            "procedure",
            "description",
            "scenario",
            "criteria",
            "verification",
            "statement",
        )
    )


def _requirement_from_table_row(
    header,
    cells,
    prefix,
    document_type,
    filename,
    section,
    chunk_index,
    ordinal,
    session_id,
):
    if not header or len(cells) < 2:
        return None

    columns = {
        header[index].strip().lower(): cells[index].strip()
        for index in range(min(len(header), len(cells)))
    }
    row_text = " ".join(value for value in cells if value).strip()
    if not row_text:
        return None

    source_id = _row_source_id(columns, cells, prefix)
    statement = _row_statement(columns)
    if not statement:
        return None

    if not (
        any(keyword in statement.lower() for keyword in REQUIREMENT_KEYWORDS)
        or _first_requirement_id(row_text)
        or any(_requirement_column_name(name) for name in columns)
    ):
        return None

    req_id = source_id or f"{prefix}-{ordinal:03}"
    requirement = {
        "id": req_id,
        "req_id": req_id,
        "source_id": req_id,
        "document_type": document_type or prefix,
        "doc_type": document_type or prefix,
        "filename": filename,
        "text": statement.rstrip("."),
        "section": section,
        "source": _source_label(filename, section, req_id),
        "related_ids": _related_requirement_ids(row_text, req_id),
        "chunk_index": chunk_index,
    }

    if session_id:
        requirement["session_id"] = session_id

    return requirement


def _row_source_id(columns, cells, prefix):
    for name, value in columns.items():
        if "id" in name and prefix.lower() in name:
            found = _first_requirement_id(value)
            if found:
                return found

    first_cell_id = _first_requirement_id(cells[0]) if cells else None
    if first_cell_id:
        return first_cell_id

    for value in columns.values():
        found = _first_requirement_id(value)
        if found and found.upper().startswith(prefix.upper()):
            return found

    return None


def _row_statement(columns):
    preferred_terms = (
        "user requirement",
        "functional requirement",
        "design / configuration description",
        "installation verification",
        "test procedure",
        "test objective",
        "test description",
        "test step",
        "verification step",
        "verification procedure",
        "business process scenario",
        "procedure / control statement",
        "control statement",
        "expected result",
        "expected outcome",
        "acceptance criteria",
        "acceptance criterion",
        "description",
        "requirement",
        "procedure",
        "scenario",
        "statement",
        "control",
    )
    for term in preferred_terms:
        for name, value in columns.items():
            if term in name and value:
                return value

    candidates = [
        value
        for name, value in columns.items()
        if value and "id" not in name and "related" not in name and "risk" not in name
    ]
    return max(candidates, key=len) if candidates else ""


def _requirement_column_name(name):
    return any(
        term in name
        for term in (
            "requirement",
            "procedure",
            "description",
            "scenario",
            "criteria",
            "verification",
            "statement",
        )
    )


def _first_requirement_id(text):
    match = ID_PATTERN.search(text or "")
    return match.group(0).upper() if match else None


def _related_requirement_ids(text, own_id=None):
    ids = []
    own_id = own_id.upper() if own_id else None
    for match in ID_PATTERN.finditer(text or ""):
        req_id = match.group(0).upper()
        if req_id != own_id and req_id not in ids:
            ids.append(req_id)
    return ids


def _source_label(filename, section, source_id=None):
    parts = [part for part in (filename, section, source_id) if part]
    return " / ".join(parts)
