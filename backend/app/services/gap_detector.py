def detect_gaps(
    requirements_by_type,
    stage_mappings,
    lifecycle_types,
    mapped_threshold,
    low_confidence_threshold,
):
    mapped_target_ids = {
        (mapping["target_type"], mapping["target_id"])
        for mapping in stage_mappings
        if mapping["similarity"] >= mapped_threshold
    }
    mapped_source_ids = {
        (mapping["source_type"], mapping["source_id"])
        for mapping in stage_mappings
        if mapping["similarity"] >= mapped_threshold
    }

    missing_downstream_mappings = [
        _gap_row(requirement)
        for doc_type in lifecycle_types[:-1]
        for requirement in requirements_by_type.get(doc_type, [])
        if (doc_type, requirement["req_id"]) not in mapped_source_ids
    ]
    orphan_validation_artifacts = [
        _gap_row(requirement)
        for doc_type in lifecycle_types[1:]
        for requirement in requirements_by_type.get(doc_type, [])
        if (doc_type, requirement["req_id"]) not in mapped_target_ids
    ]
    low_confidence_mappings = [
        mapping
        for mapping in stage_mappings
        if mapping["similarity"] < low_confidence_threshold
    ]
    incomplete_lifecycle_coverage = [
        doc_type for doc_type in lifecycle_types if not requirements_by_type.get(doc_type)
    ]

    return {
        "unmapped_requirements": missing_downstream_mappings,
        "missing_downstream_mappings": missing_downstream_mappings,
        "orphan_validation_artifacts": orphan_validation_artifacts,
        "low_confidence_mappings": low_confidence_mappings,
        "incomplete_lifecycle_coverage": incomplete_lifecycle_coverage,
    }


def _gap_row(requirement):
    return {
        "category": requirement.get("category", ""),
        "category_label": requirement.get("category_label", ""),
        "document_type": requirement["document_type"],
        "requirement_id": requirement["req_id"],
        "text": requirement["text"],
    }
