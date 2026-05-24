from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.services.matrix_generator import generate_matrix
from app.services.traceability_engine import lifecycle_readiness, load_or_extract_uploaded_requirements

router = APIRouter()


@router.get("/generate-matrix")
def generate():
    readiness = lifecycle_readiness(load_or_extract_uploaded_requirements())
    if not readiness["ready_for_rtm"]:
        concept_message = readiness.get("concept_consistency", {}).get("message")
        raise HTTPException(
            status_code=409,
            detail={
                "message": concept_message
                or "Lifecycle documents missing. RTM generation is blocked until all required documents are uploaded.",
                **readiness,
            },
        )

    path, _mapping_results_path = generate_matrix()

    return FileResponse(
        path=path,
        filename="traceability_matrix.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
