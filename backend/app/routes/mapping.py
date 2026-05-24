from fastapi import APIRouter, HTTPException

from app.services.mapper import perform_mapping
from app.services.traceability_engine import lifecycle_readiness, load_or_extract_uploaded_requirements

router = APIRouter()


@router.get("/map")
def map_documents():
    readiness = lifecycle_readiness(load_or_extract_uploaded_requirements())
    if not readiness["ready_for_mapping"]:
        concept_message = readiness.get("concept_consistency", {}).get("message")
        raise HTTPException(
            status_code=409,
            detail={
                "message": readiness.get("message")
                or concept_message
                or "Lifecycle documents missing. Mapping is blocked until all required documents are uploaded.",
                **readiness,
            },
        )

    return perform_mapping()
