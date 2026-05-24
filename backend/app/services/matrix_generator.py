import os

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from app.services.traceability_engine import (
    MAPPINGS_PATH,
    build_traceability,
    load_or_build_traceability,
)

DOCUMENT_TYPES = ["URS", "FRS", "DS", "IQ", "OQ", "PQ"]
BASE_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))


def _trace_cell(trace, doc_type):
    requirement = trace.get(doc_type)
    if not requirement:
        return ""

    return f'{requirement["req_id"]}: {requirement["text"]}'


def _minimum_chain_similarity(trace, document_types):
    scores = [
        trace[doc_type]["similarity"]
        for doc_type in document_types
        if trace.get(doc_type)
    ]
    return round(min(scores), 4) if scores else ""


def _trace_status(trace, document_types):
    trace_nodes = [trace.get(doc_type) for doc_type in document_types]
    if any(not node for node in trace_nodes):
        return "Gap"

    if any(node.get("status") != "Mapped" for node in trace_nodes):
        return "Review"

    return "Mapped"


def _forward_trace_rows(forward_traces):
    rows = []

    for trace in forward_traces:
        downstream_types = ("FRS", "DS", "IQ", "OQ", "PQ")
        row = {
            "Category": trace.get("_category_label", ""),
            "Trace Root": trace["URS"]["req_id"],
            "Minimum Similarity": _minimum_chain_similarity(trace, downstream_types),
            "Status": _trace_status(trace, downstream_types),
        }
        for doc_type in DOCUMENT_TYPES:
            requirement = trace.get(doc_type)
            row[f"{doc_type} ID"] = requirement["req_id"] if requirement else ""
            row[f"{doc_type} Requirement Statement"] = requirement["text"] if requirement else ""

        rows.append(row)

    return rows


def _gap_analysis_rows(traceability):
    rows = []
    labels = {
        "missing_downstream_mappings": "Missing downstream mapping",
        "orphan_validation_artifacts": "Orphan downstream artifact",
        "low_confidence_mappings": "Low-confidence mapping",
        "incomplete_lifecycle_coverage": "Incomplete lifecycle coverage",
        "forward_trace_gaps": "Forward trace gap",
        "pq_backward_trace_gaps": "PQ backward trace gap",
    }

    for gap_name, gap_items in traceability["gaps"].items():
        if not isinstance(gap_items, list):
            continue
        for item in gap_items:
            row = {
                "Category": "",
                "Gap Type": labels.get(gap_name, gap_name),
                "Document Type": "",
                "Requirement ID": "",
                "Details": "",
                "Similarity": "",
                "Status": "Gap",
            }
            if isinstance(item, str):
                row["Document Type"] = item
                row["Details"] = f"{item} document is missing."
            elif "source_id" in item:
                row["Category"] = item.get("category_label", item.get("category", ""))
                row["Document Type"] = f'{item["source_type"]} -> {item["target_type"]}'
                row["Requirement ID"] = f'{item["source_id"]} -> {item["target_id"]}'
                row["Details"] = item["source_text"]
                row["Similarity"] = item["similarity"]
                row["Status"] = item["status"]
            else:
                row["Category"] = item.get("category_label", item.get("category", ""))
                row["Document Type"] = item.get("document_type", item.get("root_type", ""))
                row["Requirement ID"] = item.get("requirement_id", item.get("root_id", ""))
                row["Details"] = item.get("text", item.get("root_text", ""))
                if item.get("missing_types"):
                    row["Details"] = f'{row["Details"]} | Missing: {", ".join(item["missing_types"])}'

            rows.append(row)

    return rows


def _coverage_summary_rows(traceability):
    rows = []
    requirements = traceability["requirements"]
    mappings = traceability["mappings"]

    for source_type, target_type in zip(DOCUMENT_TYPES, DOCUMENT_TYPES[1:]):
        source_ids = {
            requirement["req_id"]
            for requirement in requirements.get(source_type, [])
        }
        mapped_source_ids = {
            mapping["source_id"]
            for mapping in mappings
            if mapping["source_type"] == source_type
            and mapping["target_type"] == target_type
            and mapping["status"] == "Mapped"
        }
        total = len(source_ids)
        covered = len(source_ids & mapped_source_ids)
        rows.append(
            {
                "Lifecycle Stage": f"{source_type} -> {target_type}",
                "Source Requirements": total,
                "Mapped Requirements": covered,
                "Coverage Percent": round((covered / total) * 100, 2) if total else 0,
                "Status": "Mapped" if total and covered == total else "Gap",
            },
        )

    return rows


def _backward_trace_rows(backward_traces, start_type="PQ"):
    rows = []

    for trace in backward_traces:
        start_index = DOCUMENT_TYPES.index(start_type)
        traced_types = list(reversed(DOCUMENT_TYPES[: start_index + 1]))
        upstream_types = DOCUMENT_TYPES[:start_index]
        row = {
            "Category": trace.get("_category_label", ""),
            "Trace Root": trace[start_type]["req_id"],
            "Minimum Similarity": _minimum_chain_similarity(trace, upstream_types),
            "Status": _trace_status(trace, upstream_types),
        }
        for doc_type in traced_types:
            row[doc_type] = _trace_cell(trace, doc_type)

        rows.append(row)

    return rows


def _all_requirements_rows(traceability):
    rows = []

    for doc_type in DOCUMENT_TYPES:
        for requirement in traceability["requirements"].get(doc_type, []):
            rows.append(
                {
                    "Category": requirement.get("category_label", requirement.get("category", "")),
                    "Document Type": doc_type,
                    "Requirement ID": requirement["req_id"],
                    "Source File": requirement.get("filename", ""),
                    "Section": requirement.get("section", ""),
                    "Requirement Statement": requirement["text"],
                },
            )

    return rows


def _mapping_rows(mappings):
    return [
        {
            "Mapping Stage": f'{mapping["source_type"]} -> {mapping["target_type"]}',
            "Category": mapping.get("category_label", mapping.get("category", "")),
            "Source Type": mapping["source_type"],
            "Source ID": mapping["source_id"],
            "Source File": mapping.get("source_filename", ""),
            "Source Section": mapping.get("source_section", ""),
            "Source Requirement Statement": mapping["source_text"],
            "Target Type": mapping["target_type"],
            "Target ID": mapping["target_id"],
            "Target File": mapping.get("target_filename", ""),
            "Target Section": mapping.get("target_section", ""),
            "Target Requirement Statement": mapping["target_text"],
            "Match Score": mapping["similarity"],
            "Semantic Score": mapping.get("semantic_score", ""),
            "Keyword Overlap": mapping.get("keyword_score", ""),
            "Phrase Similarity": mapping.get("phrase_score", ""),
            "Shared Tokens": mapping.get("shared_token_count", ""),
            "Candidate Margin": mapping.get("score_margin", ""),
            "Match Method": mapping.get("match_method", ""),
            "Confidence": mapping["confidence"],
            "Status": mapping["status"],
            "Mapping Basis": mapping.get("mapping_basis", ""),
        }
        for mapping in mappings
    ]


def _stage_mapping_rows(mappings, source_type, target_type):
    return _mapping_rows(
        [
            mapping
            for mapping in mappings
            if mapping["source_type"] == source_type
            and mapping["target_type"] == target_type
        ],
    )


def _validation_summary_rows(traceability):
    gaps = traceability["gaps"]
    return [
        {
            "Review Area": "Lifecycle readiness",
            "Count": len(traceability["readiness"]["missing_documents"]),
            "Status": "Mapped"
            if not traceability["readiness"]["missing_documents"]
            else "Gap",
            "Review Action": "Upload missing lifecycle documents before approval.",
        },
        {
            "Review Area": "Unmapped upstream requirements",
            "Count": len(gaps["missing_downstream_mappings"]),
            "Status": "Mapped" if not gaps["missing_downstream_mappings"] else "Gap",
            "Review Action": "Blank downstream RTM cells require missing FRS/DS/IQ/OQ/PQ coverage.",
        },
        {
            "Review Area": "Orphan downstream artifacts",
            "Count": len(gaps["orphan_validation_artifacts"]),
            "Status": "Mapped" if not gaps["orphan_validation_artifacts"] else "Gap",
            "Review Action": "Downstream items without upstream basis need requirement justification.",
        },
        {
            "Review Area": "Low-confidence semantic links",
            "Count": len(gaps["low_confidence_mappings"]),
            "Status": "Mapped" if not gaps["low_confidence_mappings"] else "Review",
            "Review Action": "Review weak semantic links before RTM approval.",
        },
        {
            "Review Area": "Forward trace chains",
            "Count": len(gaps.get("forward_trace_gaps", [])),
            "Status": "Mapped" if not gaps.get("forward_trace_gaps") else "Gap",
            "Review Action": "Each URS should trace forward through PQ without blank cells.",
        },
        {
            "Review Area": "PQ backward trace chains",
            "Count": len(gaps.get("pq_backward_trace_gaps", [])),
            "Status": "Mapped" if not gaps.get("pq_backward_trace_gaps") else "Gap",
            "Review Action": "Each PQ item should trace backward to its requirement and design basis.",
        },
    ]


def _autosize_and_wrap_workbook(writer):
    workbook = writer.book
    header_fill = PatternFill("solid", fgColor="D9EAF7")
    header_font = Font(bold=True)
    gap_fill = PatternFill("solid", fgColor="FCE4D6")
    review_fill = PatternFill("solid", fgColor="FFF2CC")

    for worksheet in workbook.worksheets:
        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions

        for cell in worksheet[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(wrap_text=True, vertical="top")

        for row in worksheet.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
                if cell.value in ("Gap", ""):
                    cell.fill = gap_fill
                elif cell.value == "Review":
                    cell.fill = review_fill

        for column_cells in worksheet.columns:
            column_letter = get_column_letter(column_cells[0].column)
            header = str(column_cells[0].value or "")
            max_length = max(
                len(str(cell.value or "")) for cell in column_cells[:100]
            )
            if "Requirement Statement" in header:
                width = 70
            elif "File" in header or "Section" in header:
                width = 28
            else:
                width = min(max(max_length + 2, 12), 24)

            worksheet.column_dimensions[column_letter].width = width

        for row_number in range(2, worksheet.max_row + 1):
            worksheet.row_dimensions[row_number].height = 60


def generate_matrix(force_rebuild=False):
    traceability = build_traceability() if force_rebuild else load_or_build_traceability()
    output_path = os.path.join(BASE_DIR, "storage", "matrices", "traceability_matrix.xlsx")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        pd.DataFrame(_forward_trace_rows(traceability["forward_traces"])).to_excel(
            writer,
            sheet_name="RTM",
            index=False,
        )
        pd.DataFrame(_backward_trace_rows(traceability["backward_traces"])).to_excel(
            writer,
            sheet_name="Backward RTM",
            index=False,
        )
        pd.DataFrame(_gap_analysis_rows(traceability)).to_excel(
            writer,
            sheet_name="Gap Analysis",
            index=False,
        )
        pd.DataFrame(_coverage_summary_rows(traceability)).to_excel(
            writer,
            sheet_name="Coverage Summary",
            index=False,
        )
        pd.DataFrame(_validation_summary_rows(traceability)).to_excel(
            writer,
            sheet_name="Validation Summary",
            index=False,
        )
        pd.DataFrame(_all_requirements_rows(traceability)).to_excel(
            writer,
            sheet_name="All Requirements",
            index=False,
        )
        pd.DataFrame(_mapping_rows(traceability["mappings"])).to_excel(
            writer,
            sheet_name="All Mappings",
            index=False,
        )
        for source_type, target_type in zip(DOCUMENT_TYPES, DOCUMENT_TYPES[1:]):
            pd.DataFrame(
                _stage_mapping_rows(traceability["mappings"], source_type, target_type)
            ).to_excel(
                writer,
                sheet_name=f"{source_type}-{target_type}",
                index=False,
            )

        _autosize_and_wrap_workbook(writer)

    return output_path, MAPPINGS_PATH
