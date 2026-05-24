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
    "calculate",
    "transmit",
    "synchronize",
    "export",
    "authenticate",
    "notify",
    "alert",
    "display",
    "generate",
    "maintain",
    "support",
    "allow",
    "provide",
)
INDIRECT_REQUIREMENT_PATTERNS = (
    r"\b(is|are) (available|configured|recorded|displayed|generated|maintained|stored)\b",
    r"\b(ability to|capable of|supports?|provides?|allows?|records?|captures?|calculates?|transmits?)\b",
    r"\b(acceptance criteria|expected result|expected outcome)\b",
)
MAX_REQUIREMENT_TEXT_LENGTH = 420
DOCUMENT_TYPES = ("URS", "FRS", "DS", "IQ", "OQ", "PQ", "SOP")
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
    "SOP": {
        "title_terms": ("standard operating procedure",),
        "content_terms": ("standard operating procedure", "sop"),
        "structure_terms": ("standard operating procedure", "sop"),
    },
}

DOCUMENT_LABELS = {
    "URS": ("user requirement specification", "user requirements specification"),
    "FRS": ("functional requirement specification", "functional requirements specification"),
    "DS": ("design specification",),
    "IQ": ("installation qualification",),
    "OQ": ("operational qualification",),
    "PQ": ("performance qualification",),
    "SOP": ("standard operating procedure", "sop"),
}

DOMAIN_PROFILES = {
    "heart_pulse": {
        "label": "Heart Pulse",
        "terms": (
            "heart pulse",
            "heartpulse",
            "pulse",
            "pulse alert",
            "pulse measurement",
        ),
    },
    "fermenter": {
        "label": "Fermenter",
        "terms": (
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
        ),
    },
    "heart_rate_monitor": {
        "label": "Heart Rate Monitor",
        "terms": (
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
        ),
    },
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


def detect_document_category(filename, text="", sections=None):
    explicit_category = _explicit_category_from_text(filename, text)
    if explicit_category:
        return explicit_category, DOMAIN_PROFILES[explicit_category]["label"]

    text_parts = [filename or ""]
    text_parts.extend(section.get("heading", "") for section in sections or [])
    text_parts.extend(section.get("text", "") for section in (sections or [])[:6])
    normalized_text = _normalize_category_text(" ".join(text_parts))
    scores = {}

    for category, profile in DOMAIN_PROFILES.items():
        scores[category] = sum(
            1 for term in profile["terms"] if _normalize_category_text(term) in normalized_text
        )

    category, score = max(scores.items(), key=lambda item: item[1])
    if score == 0:
        return "unknown", "Unknown category"

    return category, DOMAIN_PROFILES[category]["label"]


def _explicit_category_from_text(filename, text):
    filename_stem = re.sub(r"\.[^.]+$", "", str(filename or "").lower())
    filename_stem = re.sub(
        r"\b(urs|frs|ds|iq|oq|pq|sop|no|ids?|messy|draft|final|copy)\b",
        " ",
        re.sub(r"[_\-]+", " ", filename_stem),
    )
    filename_stem = re.sub(r"\b\d+\b", " ", filename_stem)
    filename_stem = re.sub(r"\s+", " ", filename_stem).strip()
    compact_stem = filename_stem.replace(" ", "")

    if "heartpulse" in compact_stem:
        return "heart_pulse"
    if "heartratemonitor" in compact_stem:
        return "heart_rate_monitor"

    title_window = "\n".join(str(text or "").splitlines()[:12])
    normalized = _normalize_category_text(f"{filename} {title_window}")
    compact_normalized = normalized.replace(" ", "")

    explicit_patterns = (
        ("heart_rate_monitor", ("heart rate monitor", "heartratemonitor")),
        ("heart_pulse", ("heart pulse", "heartpulse")),
        ("fermenter", ("fermenter", "fermentation", "bioreactor")),
    )

    for category, patterns in explicit_patterns:
        if any(pattern in compact_normalized or pattern in normalized for pattern in patterns):
            return category

    return None


def _normalize_category_text(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text or "").lower())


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
    table_header = None

    for chunk_index, chunk in enumerate(chunks, start=1):
        text_items = []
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
                    chunk.get("page_number"),
                )
                if table_requirement:
                    requirements.append(table_requirement)
                continue

            text_items.extend(_split_requirement_items(line))

        for sentence in text_items:
            normalized_sentence = sentence.strip()
            if not normalized_sentence:
                continue

            source_id = _first_requirement_id(normalized_sentence)
            if source_id and not source_id.upper().startswith(f"{prefix.upper()}-"):
                source_id = None
            if source_id or _looks_like_requirement_text(normalized_sentence):
                statement = _clean_requirement_statement(normalized_sentence, source_id)
                if (
                    not statement
                    or _is_non_requirement_statement(statement)
                    or not _should_extract_requirement(chunk["heading"], statement, source_id=source_id)
                ):
                    continue

                req_id = source_id or f"{prefix}-{len(requirements) + 1:03}"
                requirement = {
                    "id": req_id,
                    "req_id": req_id,
                    "source_id": source_id or req_id,
                    "document_type": document_type or prefix,
                    "doc_type": document_type or prefix,
                    "filename": filename,
                    "text": statement,
                    "section": chunk["heading"],
                    "source": _source_label(filename, chunk["heading"], source_id),
                    "related_ids": _related_requirement_ids(normalized_sentence, source_id),
                    "chunk_index": chunk_index,
                    "page_number": chunk.get("page_number"),
                }
                
                # SESSION ISOLATION: Include session_id in requirement metadata for traceability
                if session_id:
                    requirement["session_id"] = session_id
                
                requirements.append(requirement)

    return _assign_traceable_ids(_dedupe_requirements(requirements), prefix)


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
    page_number=None,
):
    if len(cells) < 2:
        return None

    has_structured_header = bool(header and _looks_like_requirement_header(header))
    if header:
        columns = {
            header[index].strip().lower(): cells[index].strip()
            for index in range(min(len(header), len(cells)))
        }
    else:
        columns = _infer_table_columns(cells)
    row_text = " ".join(value for value in cells if value).strip()
    if not row_text:
        return None

    source_id = _row_source_id(columns, cells, prefix)
    statement = _row_statement(columns)
    if not statement:
        return None
    statement = _clean_requirement_statement(statement, source_id)
    if (
        not statement
        or _is_non_requirement_statement(statement)
        or not _should_extract_requirement(
            section,
            statement,
            has_structured_header=has_structured_header,
            source_id=source_id,
        )
    ):
        return None

    if not (
        _looks_like_requirement_text(statement)
        or _first_requirement_id_for_prefix(row_text, prefix)
        or (has_structured_header and any(_requirement_column_name(name) for name in columns))
    ):
        return None

    if _is_metadata_table_row(columns, cells, statement):
        return None

    req_id = source_id or f"{prefix}-{ordinal:03}"
    requirement = {
        "id": req_id,
        "req_id": req_id,
        "source_id": req_id,
        "document_type": document_type or prefix,
        "doc_type": document_type or prefix,
        "filename": filename,
        "title": _row_title(columns),
        "text": statement,
        "section": section,
        "source": _source_label(filename, section, req_id),
        "related_ids": _related_requirement_ids(row_text, req_id),
        "chunk_index": chunk_index,
        "page_number": page_number,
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


def _infer_table_columns(cells):
    columns = {}
    for index, cell in enumerate(cells):
        if index == 0 and _first_requirement_id(cell):
            columns["id"] = cell
        else:
            columns[f"column_{index + 1}"] = cell
    return columns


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
        "description",
        "requirement",
        "expected result",
        "expected outcome",
        "acceptance criteria",
        "acceptance criterion",
        "procedure",
        "scenario",
        "statement",
        "control",
        "function",
        "capability",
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


def _row_title(columns):
    title_terms = (
        "requirement title",
        "title",
        "test objective",
        "test scenario",
        "scenario title",
        "feature",
        "function",
        "module",
    )
    for term in title_terms:
        for name, value in columns.items():
            if term in name and value and not _first_requirement_id(value):
                return value
    return ""


def _is_metadata_table_row(columns, cells, statement):
    first_cell = (cells[0] if cells else "").strip().lower()
    lower_statement = (statement or "").strip().lower()
    metadata_labels = {
        "application name",
        "app name",
        "system name",
        "project name",
        "document title",
        "document type",
        "document id",
        "version",
        "revision",
        "date",
        "author",
        "prepared by",
        "reviewed by",
        "approved by",
        "scope",
        "purpose",
        "status",
        "value",
    }
    metadata_headers = {"field", "attribute", "item", "label", "value"}

    if first_cell in metadata_labels or lower_statement in metadata_labels:
        return True

    if any(name in metadata_headers for name in columns):
        return not _first_requirement_id(" ".join(cells)) and not _looks_like_requirement_text(statement)

    if len(statement.split()) <= 3 and not _first_requirement_id(statement):
        return True

    return False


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


def _first_requirement_id_for_prefix(text, prefix):
    prefix = str(prefix or "").upper()
    for match in ID_PATTERN.finditer(text or ""):
        req_id = match.group(0).upper()
        if req_id.startswith(f"{prefix}-"):
            return req_id
    return None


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


def _clean_requirement_statement(text, source_id=None):
    statement = re.sub(r"\s+", " ", text or "").strip()
    if source_id:
        statement = re.sub(rf"^\s*{re.escape(source_id)}\s*[:\-–|.]?\s*", "", statement, flags=re.IGNORECASE)
    statement = re.sub(r"^[\-•\d.)\s]+", "", statement).strip()
    statement = statement.rstrip(".")

    if len(statement) <= MAX_REQUIREMENT_TEXT_LENGTH:
        return statement

    split_candidates = re.split(r"\s+(?:and|;|whereas|provided that)\s+", statement)
    useful_parts = [
        part.strip(" ,;")
        for part in split_candidates
        if any(keyword in part.lower() for keyword in REQUIREMENT_KEYWORDS)
        or len(part.split()) >= 6
    ]
    shortened = useful_parts[0] if useful_parts else statement
    if len(shortened) <= MAX_REQUIREMENT_TEXT_LENGTH:
        return shortened.rstrip(".")

    boundary = shortened.rfind(",", 0, MAX_REQUIREMENT_TEXT_LENGTH)
    if boundary < 180:
        boundary = shortened.rfind(" ", 0, MAX_REQUIREMENT_TEXT_LENGTH)
    return shortened[:boundary].strip(" ,;.") if boundary > 120 else shortened[:MAX_REQUIREMENT_TEXT_LENGTH].strip(" ,;.")


def _is_non_requirement_statement(statement):
    lower_statement = statement.lower()
    non_requirement_phrases = (
        "confidential",
        "unauthorised reproduction",
        "unauthorized reproduction",
        "document contains",
        "purpose of this document",
        "defines functional behavior required to satisfy",
        "defines user requirements",
        "defines the user requirements",
        "functional scope includes",
        "scope includes",
        "scope of this document",
        "references are",
        "reference documents",
        "prepared by",
        "reviewed by",
        "approved by",
        "revision history",
    )
    return any(phrase in lower_statement for phrase in non_requirement_phrases)


def _is_non_requirement_context(section, statement):
    normalized_section = re.sub(r"[^a-z0-9]+", " ", str(section or "").lower()).strip()
    normalized_statement = re.sub(r"[^a-z0-9]+", " ", str(statement or "").lower()).strip()
    blocked_sections = (
        "purpose",
        "scope",
        "functional scope",
        "reference",
        "references",
        "reference documents",
        "applicable documents",
        "introduction",
        "overview",
        "intended users",
        "users",
        "stakeholders",
        "roles",
        "actors",
        "audience",
        "approach",
        "strategy",
        "methodology",
        "method",
        "plan",
        "protocol approach",
        "qualification approach",
        "test approach",
        "testing approach",
        "document control",
        "revision history",
        "approval",
        "approvals",
    )
    requirement_sections = (
        "requirement",
        "requirements",
        "test case",
        "test cases",
        "verification",
        "acceptance criteria",
        "design detail",
        "configuration",
    )

    if any(term in normalized_section for term in requirement_sections):
        return False

    if any(
        normalized_section == term
        or normalized_section.endswith(f" {term}")
        or normalized_section.startswith(f"{term} ")
        for term in blocked_sections
    ):
        return True

    if re.match(r"^(this|the) (urs|frs|ds|iq|oq|pq|document)\b", normalized_statement):
        return True

    return False


def _should_extract_requirement(section, statement, has_structured_header=False, source_id=None):
    if _is_non_requirement_context(section, statement):
        return False
    if _is_descriptive_statement(statement):
        return False
    if has_structured_header and source_id:
        return True

    requirement_context = _is_requirement_context(section)
    mandatory_statement = _is_mandatory_requirement_statement(statement)
    capability_statement = _is_capability_requirement_statement(statement)
    requirement_like_statement = _looks_like_requirement_text(statement)

    if requirement_context:
        return bool(
            mandatory_statement
            or capability_statement
            or source_id
            or has_structured_header
            or requirement_like_statement
        )

    return bool(mandatory_statement or capability_statement)


def _is_requirement_context(section):
    normalized_section = re.sub(r"[^a-z0-9]+", " ", str(section or "").lower()).strip()
    context_terms = (
        "requirement",
        "requirements",
        "requirement specification",
        "functional requirement",
        "non functional",
        "user requirement",
        "system requirement",
        "design requirement",
        "test case",
        "test cases",
        "verification",
        "acceptance criteria",
        "acceptance criterion",
        "installation check",
        "operational check",
        "performance check",
        "configuration requirement",
        "functionality",
        "functional capability",
        "functional capabilities",
        "capability",
        "capabilities",
        "feature",
        "features",
        "business rule",
        "business rules",
    )
    return any(term in normalized_section for term in context_terms)


def _is_mandatory_requirement_statement(statement):
    lower_statement = statement.lower()
    return bool(
        re.search(r"\b(shall|must)\b", lower_statement)
        or re.search(r"\b(is|are) required to\b", lower_statement)
        or re.search(r"\b(is|are) configurable to\b", lower_statement)
        or re.search(r"\b(is|are) capable of\b", lower_statement)
        or re.search(r"\b(verify|validate|confirm|ensure)\b", lower_statement)
    )


def _is_capability_requirement_statement(statement):
    normalized_statement = re.sub(r"[^a-z0-9]+", " ", str(statement or "").lower()).strip()
    action_terms = (
        "allow",
        "allows",
        "provide",
        "provides",
        "support",
        "supports",
        "capture",
        "captures",
        "record",
        "records",
        "display",
        "displays",
        "generate",
        "generates",
        "calculate",
        "calculates",
        "transmit",
        "transmits",
        "synchronize",
        "synchronizes",
        "export",
        "exports",
        "authenticate",
        "authenticates",
        "notify",
        "notifies",
        "alert",
        "alerts",
        "store",
        "stores",
        "maintain",
        "maintains",
        "log",
        "logs",
        "track",
        "tracks",
        "verify",
        "verifies",
        "validate",
        "validates",
    )
    subjects = (
        "system",
        "application",
        "app",
        "software",
        "module",
        "interface",
        "api",
        "database",
        "user",
        "admin",
        "operator",
        "tester",
        "device",
        "sensor",
    )

    if not any(re.search(rf"\b{term}\b", normalized_statement) for term in action_terms):
        return False

    if any(re.search(rf"\b{subject}\b", normalized_statement) for subject in subjects):
        return True

    return len(normalized_statement.split()) >= 6


def _is_descriptive_statement(statement):
    normalized_statement = re.sub(r"[^a-z0-9]+", " ", str(statement or "").lower()).strip()
    descriptive_patterns = (
        r"^(intended\s+)?users?\s+(include|includes|are|consist|consists)\b",
        r"^(roles?|actors?|stakeholders?|reviewers?)\s+(include|includes|are|consist|consists)\b",
        r"^(administrators?|operators?|testers?|reviewers?)\s+(include|includes|are|consist|consists)\b",
        r"^(this|the)\s+(document|urs|frs|ds|iq|oq|pq)\s+(defines|describes|covers|contains|provides|summarizes)\b",
        r"^(the\s+)?scope\s+(include|includes|covers|is)\b",
        r"^(the\s+)?approach\s+(is|includes|covers|describes)\b",
        r"^(the\s+)?objective\s+(is|of)\b",
        r"\b(include|includes|consist|consists) of\b.*\b(users?|reviewers?|testers?|stakeholders?|roles?)\b",
    )
    return any(re.search(pattern, normalized_statement) for pattern in descriptive_patterns)


def _split_requirement_items(line):
    first_id_match = ID_PATTERN.search(line or "")
    if first_id_match and first_id_match.start() > 0:
        return [line]

    explicit_parts = re.split(
        r"\s+(?=(?:URS|FRS|DS|IQ|OQ|PQ)(?:-[A-Z0-9]+)*-\d{1,4}[A-Z]?\b)",
        line,
        flags=re.IGNORECASE,
    )
    if len(explicit_parts) > 1:
        return explicit_parts
    if _first_requirement_id(line):
        return [line]

    numbered_parts = re.split(r"\s+(?=\d+(?:\.\d+)*[.)]\s+\S)", line)
    if len(numbered_parts) > 1:
        return numbered_parts

    return [part for part in re.split(r"(?<=[.!?])\s+", line) if part.strip()]


def _looks_like_requirement_text(text):
    lower_text = text.lower()
    if any(keyword in lower_text for keyword in REQUIREMENT_KEYWORDS):
        return True
    return any(re.search(pattern, lower_text) for pattern in INDIRECT_REQUIREMENT_PATTERNS)


def _dedupe_requirements(requirements):
    deduped = []
    seen = set()

    for requirement in requirements:
        key = (
            requirement.get("source_id") or "",
            re.sub(r"\W+", " ", requirement.get("text", "").lower()).strip(),
            requirement.get("filename") or "",
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append(requirement)

    return deduped


def _assign_traceable_ids(requirements, prefix):
    used_ids = set()
    next_number = 1

    for requirement in requirements:
        source_id = _first_requirement_id(requirement.get("source_id"))
        candidate_id = source_id if source_id and source_id not in used_ids else None

        if candidate_id:
            next_number = max(next_number, _requirement_number(candidate_id) + 1)
        else:
            candidate_id, next_number = _next_requirement_id(prefix, used_ids, next_number)

        used_ids.add(candidate_id)
        original_source_id = source_id or None
        requirement["id"] = candidate_id
        requirement["req_id"] = candidate_id
        requirement["source_id"] = original_source_id or candidate_id
        requirement["source"] = _source_label(
            requirement.get("filename"),
            requirement.get("section"),
            candidate_id,
        )

    return requirements


def _next_requirement_id(prefix, used_ids, start_number):
    number = start_number
    while True:
        req_id = f"{prefix}-{number:03}"
        number += 1
        if req_id not in used_ids:
            return req_id, number


def _requirement_number(req_id):
    match = re.search(r"-(\d{1,4})[A-Z]?$", req_id or "")
    return int(match.group(1)) if match else 0
