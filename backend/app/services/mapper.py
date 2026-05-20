from app.services.traceability_engine import load_or_build_traceability


def perform_mapping():
    return load_or_build_traceability()